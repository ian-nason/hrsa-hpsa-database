#!/usr/bin/env python3
"""Build the hrsa-hpsa DuckDB database.

One dated snapshot of HRSA's three Health Professional Shortage Area (HPSA)
detail extracts — primary care, dental health, mental health — kept at three
grains:

* ``components_pc`` / ``components_dh`` / ``components_mh`` — exact VARCHAR
  copies of every source row under the source column names (65/64/64 columns),
  plus ``discipline``, ``source_file`` and ``source_row`` (1-based data-row
  number: the source-row key — HRSA publishes no unique component key; the
  natural candidate (HPSA ID, component type, component source id) is NOT
  unique). One row per source row = one designation-component observation.
  View ``components`` UNIONs the three BY NAME (``PC MCTA Score`` is NULL
  outside primary care).
* ``designation`` — one row per discipline x HPSA ID x distinct
  designation-level attribute tuple. Attribute invariance across each ID's
  component rows was checked first: every designation-level column is
  invariant per ID except for exactly TWO withdrawn IDs (PC ``12099920F8``,
  DH ``620153``), each of which carries two conflicting attribute tuples.
  Those keep two rows each, ``attribute_conflict = true``, and are listed
  long-form in ``attribute_conflicts``. Facility street address, city, postal
  code and coordinates stay in the component tables only (they are facility
  attributes of the source rows, not designation attributes).
* ``county_presence`` — one row per discipline x 5-digit county code
  (``Common State County FIPS Code``) over DESIGNATED rows only:
  component counts by designation category, a verified full-county flag
  (a Designated geographic single-county ``SCTY`` component), a multi-county
  flag (county appears in a Designated geographic HPSA spanning >1 county)
  and the county's membership in the live census-acs5 county universe.
  Rows with blank, sentinel (``XXXXX``) or non-5-digit codes are excluded
  and counted in ``sources``/evidence. Presence means SOME component of a
  current designation touches the county — never that every resident is
  covered, and never a historical statement.

Reference tables: ``designation_types`` (type -> facility/geographic/
population taxonomy with per-discipline row counts), ``attribute_conflicts``,
``source_dictionary`` (HRSA's HPSA data-mart metadata workbook, verbatim),
``sources`` (per-file pins: URL, sha256, bytes, Last-Modified, retrieval
instant, warehouse date, semantic fingerprint excluding the warehouse date
pair, plus the pinned census-acs5 linkage reference).

Gates (fail the build, never publish): strict parser contract (trailing empty
header name only; exact data widths); pinned sha256/bytes; dual-reader row
and cell-multiset equality (python csv vs DuckDB read_csv with explicit
schema); every frozen control from plan.json re-asserted; designation
uniqueness except the two documented conflicts; county counts; zero NULLs in
exact-copy tables; semantic fingerprints unchanged.

Usage:
  python build_database.py --workdir WORK [--downloads DIR] [--acs-db PATH]
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import duckdb
import pyarrow as pa
from datapond_build import (Checker, build_columns_table, connect,
                            ensure_metadata, export_dictionary)
from datapond_build.publish import detect_build_provenance

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))

from hpsa_parser import (DISCIPLINES, WAREHOUSE_COLUMNS, iter_rows,
                         semantic_row_key)  # noqa: E402

PLAN = json.loads((REPO / "plan.json").read_text())
DB_NAME = "hrsa_hpsa.duckdb"
DEFAULT_DOWNLOADS = REPO / "downloads"
DEFAULT_ACS = REPO / "downloads" / "census_acs5.duckdb"

ACS_PIN = {
    "dataset_id": "census-acs5",
    "attach_url": ("https://huggingface.co/datasets/Nason/census-acs5-database/resolve/"
                   "51ada103fd8ea080c18f02868df1f1b33d3f9f7c/census_acs5.duckdb"),
    "revision": "51ada103fd8ea080c18f02868df1f1b33d3f9f7c",
    "sha256": "1921b46165a774cdd642b03eec445819a350fcf52b4babaf0b1b989cfd31ade6",
    "bytes": 256126976,
}

# HPSA designation-type taxonomy (HRSA Manual for Policies and Procedures;
# names as published in the extracts). Three mutually exclusive categories:
# geographic (everyone in the area), population (a defined population group in
# the area), facility (a specific facility). Every type name in the data MUST
# be mapped here — an unmapped name fails the build.
TYPE_CATEGORY = {
    "HPSA Geographic": "geographic",
    "HPSA Geographic High Needs": "geographic",
    "Geographic HPSA": "geographic",
    "High Needs Geographic HPSA": "geographic",
    "HPSA Population": "population",
    "Alaskan Native Tribal Population": "population",
    "Federally Qualified Health Center": "facility",
    "Federally Qualified Health Center Look A Like": "facility",
    "Rural Health Clinic": "facility",
    "Correctional Facility": "facility",
    "Indian Health Service, Tribal Health, and Urban Indian Health Organizations": "facility",
    "Indian Health Service Facility": "facility",
    "State Mental Hospital": "facility",
    "Other Facility": "facility",
}

# Known designation-level attribute-invariance violations (discipline key,
# HPSA ID). Checked, not assumed: the build re-derives the violating set and
# fails if it differs from this frozen list.
KNOWN_CONFLICT_IDS = {("pc", "12099920F8"), ("dh", "620153")}

# Designation-level columns (invariant per HPSA ID except the two documented
# conflicts). Facility address/city/postal/coordinates/BHCMIS id stay in the
# component tables: they are attributes of the facility source rows.
DESIGNATION_COLUMNS = [
    "HPSA Name", "Designation Type", "HPSA Type Code", "HPSA Discipline Class",
    "Discipline Class Number", "HPSA Score", "PC MCTA Score", "HPSA Status",
    "HPSA Status Code", "HPSA Designation Date", "HPSA Designation Last Update Date",
    "Withdrawn Date", "HPSA Withdrawn Date String", "Break in Designation",
    "HPSA Degree of Shortage", "HPSA FTE", "HPSA Shortage",
    "HPSA Designation Population", "HPSA Designation Population Type Description",
    "HPSA Population Type", "HPSA Population Type Code",
    "% of Population Below 100% Poverty", "HPSA Formal Ratio",
    "HPSA Provider Ratio Goal", "HPSA Estimated Served Population",
    "HPSA Estimated Underserved Population", "HPSA Resident Civilian Population",
    "Metropolitan Indicator", "HPSA Metropolitan Indicator Code", "Provider Type",
    "Primary State Abbreviation", "Primary State FIPS Code", "Primary State Name",
]

JOIN_HINTS = {
    "hpsa_id": "HPSA designation identifier; joins components_*.\"HPSA ID\", designation, attribute_conflicts; one ID can span many component places",
    "HPSA ID": "HPSA designation identifier; joins designation.hpsa_id; NOT unique per row (component grain)",
    "county_geoid": "5-digit state+county FIPS (TEXT, leading zeros) from 'Common State County FIPS Code'; joins census-acs5 geographies.county_geoid (sumlevel 50), CDC PLACES county FIPS, cms-medicare-geography county codes",
    "Common State County FIPS Code": "5-digit state+county FIPS where valid; 'XXXXX' is an HRSA sentinel and blanks occur on some facility rows; county_presence keeps only valid 5-digit codes",
    "source_row": "1-based data-row number in the pinned source file: the stable source-row key for THIS snapshot only (HRSA regenerates files daily; do not join source_row across snapshots)",
    "source_file": "pinned source file name; joins sources.file",
    "discipline": "primary care / dental health / mental health; joins across all tables",
    "designation_category": "geographic / population / facility per the HRSA designation-type taxonomy (designation_types)",
    "warehouse_date": "warehouse load date stamped by HRSA's daily regeneration; a change here ALONE is not a data change (see sources.semantic_fingerprint)",
}

TABLE_DESCRIPTIONS = {
    "components_pc": None,  # filled per discipline below
    "components_dh": None,
    "components_mh": None,
    "designation": (
        "One row per discipline x HPSA ID x distinct designation-level attribute tuple "
        "(snapshot grain: one dated warehouse extract). All designation-level source columns "
        "verbatim (VARCHAR), plus designation_category (geographic/population/facility), "
        "n_component_rows, attribute_variant and attribute_conflict. Exactly two withdrawn IDs "
        "(PC 12099920F8, DH 620153) carry two conflicting tuples each — attribute_conflict=true, "
        "detailed in attribute_conflicts; every other (discipline, hpsa_id) has exactly one row. "
        "Statuses Designated, Proposed For Withdrawal and Withdrawn are ALL kept: filter on "
        "\"HPSA Status\" for current designations. A current snapshot cannot establish historical "
        "shortage status. Facility street addresses and coordinates are kept out of this table "
        "(see the component tables)."),
    "county_presence": (
        "One row per discipline x 5-digit county code over DESIGNATED rows only: component and "
        "HPSA-ID counts by designation category, any_covered_component (true by construction), "
        "full_county_single_geo (county verified fully covered by a Designated geographic "
        "single-county SCTY component), in_multi_county_geo (county appears in a Designated "
        "geographic HPSA spanning more than one county — never count its population more than "
        "once across counties), and in_acs_county_universe (membership in the pinned live "
        "census-acs5 county universe; false for the island areas AS, FM, GU, MH, MP, PW and "
        "VI, which have no ACS 5-year county rows; Connecticut's designated components use the "
        "planning-region codes 09110-09190 and match). "
        "Presence means a component of a current designation touches the county; it never means "
        "every county resident is covered. Blank, 'XXXXX'-sentinel and non-5-digit county codes "
        "are excluded (counts in the build evidence)."),
    "designation_types": (
        "HPSA designation-type taxonomy: every Designation Type name observed in the extracts "
        "with its HPSA Type Code(s), its category (geographic / population / facility — kept "
        "distinct per the HRSA Manual for Policies and Procedures) and per-discipline row "
        "counts in this snapshot."),
    "attribute_conflicts": (
        "Long-form record of every designation-level attribute-invariance violation in this "
        "snapshot: discipline, hpsa_id, column_name and each distinct value. Exactly two "
        "withdrawn IDs violate invariance (PC 12099920F8, DH 620153)."),
    "source_dictionary": (
        "HRSA HPSA Data Mart metadata workbook (HPSA_DATAMART_METADATA.XLSX), main sheet "
        "verbatim: attribute name, physical column, user-friendly names, definition, data "
        "restriction, organization, update frequency, data type, business rule, transformation, "
        "valid values, definition update date. Covers the data-mart attribute inventory; match "
        "to extract headers by name where applicable."),
    "sources": (
        "One row per pinned input: the three HPSA detail extracts (URL, sha256, bytes, HTTP "
        "Last-Modified, retrieval instant, rows, data columns, warehouse date, semantic "
        "fingerprint excluding the two warehouse load-date columns, excluded-county-code "
        "counts), the metadata workbook, and the pinned census-acs5 linkage reference used for "
        "in_acs_county_universe. HRSA regenerates the extracts daily: compare snapshots by "
        "semantic fingerprint, keep the raw sha256 as the byte identity."),
}

COMPONENT_DESC = (
    "HRSA HPSA detail extract, {disc} ({file}, warehouse date {wh}), exact VARCHAR copy: one row "
    "per designation-component observation ({rows:,} rows, {cols} source columns), all statuses "
    "kept (Designated / Proposed For Withdrawal / Withdrawn). A designation (HPSA ID) can span "
    "many component places (county, county subdivision, tract, facility); the component key is "
    "source_row (this snapshot only). Blanks '' are source blanks, never zero. Facility rows "
    "carry street address and coordinates — facility attributes shipped as published; keep them "
    "out of aggregate examples. Geography columns are native HRSA fields; 'Common State County "
    "FIPS Code' is the county join key where it is a valid 5-digit code."
)


def utcnow() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


def q(ident: str) -> str:
    return '"' + ident.replace('"', '""') + '"'


def multiset_digest(row_digests: list[str]) -> str:
    return hashlib.sha256(("\n".join(sorted(row_digests)) + "\n").encode()).hexdigest()


def cell_digest(fields: list[str]) -> str:
    return hashlib.sha256("\x1f".join(fields).encode("utf-8")).hexdigest()


def insert_columnwise(con: duckdb.DuckDBPyConnection, table: str, batch: list[list]) -> None:
    """Bulk-insert equal-width rows through an Arrow table (one array per column)."""
    arrow = pa.table({f"c{i}": list(c) for i, c in enumerate(zip(*batch, strict=True))})
    con.register("batch_arrow", arrow)
    con.execute(f"INSERT INTO {q(table)} SELECT * FROM batch_arrow")
    con.unregister("batch_arrow")


def load_component_table(con: duckdb.DuckDBPyConnection, spec: dict, downloads: Path,
                         ck: Checker) -> dict:
    """Strict-parse one extract into its exact-copy table; return per-file facts."""
    path = downloads / spec["file"]
    disc_name, width = DISCIPLINES[spec["key"].upper()]
    discipline = disc_name.lower()

    ck.check(f"{spec['key']}: pinned byte identity",
             path.stat().st_size == spec["bytes"] and sha256_file(path) == spec["sha256"],
             f"{path.name} vs plan.json (HRSA regenerates daily — refreeze on a new edition, "
             f"never force old counts)")

    header: list[str] = []
    rows_py = 0
    py_digests: list[str] = []
    sem_keys: list[str] = []
    batch: list[list] = []
    table = spec["table"]
    inserted = False
    for hdr, n, row in iter_rows(path, width):
        if not inserted:
            header = hdr
            cols = ", ".join(f"{q(c)} VARCHAR" for c in header)
            con.execute(f"CREATE OR REPLACE TABLE {q(table)} ({cols}, "
                        f"discipline VARCHAR, source_file VARCHAR, source_row BIGINT)")
            inserted = True
        rows_py += 1
        py_digests.append(cell_digest(row))
        sem_keys.append(semantic_row_key(hdr, row))
        batch.append(row + [discipline, spec["file"], n])
        if len(batch) >= 20000:
            insert_columnwise(con, table, batch)
            batch = []
    if batch:
        insert_columnwise(con, table, batch)

    ck.check(f"{spec['key']}: header matches plan", header == spec["header"])
    ck.check(f"{spec['key']}: python row count", rows_py == spec["rows"],
             f"{rows_py:,} vs frozen {spec['rows']:,}")

    # Written-value round trip: the stored rows carry exactly the parsed cells, in order.
    stored = con.execute(f"SELECT {', '.join(q(c) for c in header)} FROM {q(table)} ORDER BY source_row")
    stored_digests = []
    while chunk := stored.fetchmany(20000):
        stored_digests.extend(cell_digest(["\0NULL" if v is None else v for v in r]) for r in chunk)
    ck.check(f"{spec['key']}: stored rows equal parsed rows", stored_digests == py_digests)

    # Independent DuckDB reader: explicit schema, no auto-detection, strict.
    columns_arg = "{" + ", ".join(f"'{c.replace(chr(39), chr(39)*2)}': 'VARCHAR'"
                                  for c in header) + "}"
    rel = con.execute(
        f"SELECT * FROM read_csv(?, delim=',', quote='\"', escape='\"', header=false, skip=1, "
        f"null_padding=false, strict_mode=true, auto_detect=false, columns={columns_arg})",
        [str(path)])
    db_digests = []
    while True:
        chunk = rel.fetchmany(20000)
        if not chunk:
            break
        for r in chunk:
            db_digests.append(cell_digest(["" if v is None else v for v in r]))
    ck.check(f"{spec['key']}: dual-reader row count", len(db_digests) == rows_py,
             f"duckdb {len(db_digests):,} vs python {rows_py:,}")
    ck.check(f"{spec['key']}: dual-reader cell multiset equality",
             multiset_digest(db_digests) == multiset_digest(py_digests),
             "order-free sha256 over per-row cell digests, both readers")

    fingerprint = multiset_digest(sem_keys)
    ck.check(f"{spec['key']}: semantic fingerprint matches plan",
             fingerprint == spec["semantic_fingerprint"], fingerprint[:16])
    n_nulls = con.execute(
        f"SELECT COUNT(*) FROM {q(table)} WHERE "
        + " OR ".join(f"{q(c)} IS NULL" for c in header)).fetchone()[0]
    ck.check(f"{spec['key']}: zero NULLs in the exact copy", n_nulls == 0)
    ck.query(con, f"{spec['key']}: source_row unique",
             f"SELECT COUNT(*) - COUNT(DISTINCT source_row) FROM {q(table)}", lambda v: v == 0)
    return {"header": header, "fingerprint": fingerprint, "rows": rows_py,
            "discipline": discipline, "table": table}


def assert_controls(con: duckdb.DuckDBPyConnection, spec: dict, ck: Checker) -> None:
    """Re-assert every frozen dated control against the loaded table."""
    t, k = q(spec["table"]), spec["key"]
    c = spec["controls"]
    checks = [
        ("ids", "SELECT COUNT(DISTINCT \"HPSA ID\") FROM " + t, c["ids"]),
        ("active ids", "SELECT COUNT(DISTINCT \"HPSA ID\") FROM " + t +
         " WHERE \"HPSA Status\" = 'Designated'", c["active_ids"]),
        ("id/type/component key", "SELECT COUNT(DISTINCT (\"HPSA ID\", \"HPSA Component Type Code\", "
         "\"HPSA Component Source Identification Number\")) FROM " + t,
         c["distinct_id_type_component"]),
        ("designated geo counties", "SELECT COUNT(DISTINCT \"Common State County FIPS Code\") FROM " + t +
         " WHERE \"HPSA Status\"='Designated' AND \"Designation Type\" LIKE '%Geographic%' "
         " AND regexp_full_match(\"Common State County FIPS Code\", '[0-9]{5}')",
         c["designated_geo_counties"]),
        ("single-county (SCTY) geo counties", "SELECT COUNT(DISTINCT \"Common State County FIPS Code\") FROM " + t +
         " WHERE \"HPSA Status\"='Designated' AND \"Designation Type\" LIKE '%Geographic%' "
         " AND \"HPSA Component Type Code\"='SCTY' "
         " AND regexp_full_match(\"Common State County FIPS Code\", '[0-9]{5}')",
         c["single_county_geo_counties"]),
        ("geo id-county pairs", "SELECT COUNT(DISTINCT (\"HPSA ID\", \"Common State County FIPS Code\")) FROM " + t +
         " WHERE \"HPSA Status\"='Designated' AND \"Designation Type\" LIKE '%Geographic%' "
         " AND regexp_full_match(\"Common State County FIPS Code\", '[0-9]{5}')",
         c["designated_geo_id_county_pairs"]),
        ("multi-county active ids", "SELECT COUNT(*) FROM (SELECT \"HPSA ID\" FROM " + t +
         " WHERE \"HPSA Status\"='Designated' "
         " AND regexp_full_match(\"Common State County FIPS Code\", '[0-9]{5}') "
         " GROUP BY 1 HAVING COUNT(DISTINCT \"Common State County FIPS Code\") > 1)",
         c["multi_county_active_ids"]),
    ]
    for name, sql, expect in checks:
        ck.query(con, f"{k}: {name} == {expect:,}", sql,
                 (lambda e: (lambda v: v == e))(expect))
    for col, frozen in [("HPSA Status", c["status_counts"]),
                        ("Designation Type", c["designation_type_counts"]),
                        ("HPSA Component Type Code", c["component_type_counts"]),
                        ("Data Warehouse Record Create Date Text", c["warehouse_dates"])]:
        got = dict(con.execute(f"SELECT {q(col)}, COUNT(*) FROM {t} GROUP BY 1").fetchall())
        ck.check(f"{k}: {col} distribution frozen", got == frozen,
                 f"{len(got)} distinct values")


def build_designation(con: duckdb.DuckDBPyConnection, specs: list[dict], ck: Checker) -> None:
    sel_parts = []
    for spec in specs:
        t = q(spec["table"])
        have = set(spec["header"])
        cols = []
        for c in DESIGNATION_COLUMNS:
            cols.append(f"{q(c)}" if c in have else f"CAST(NULL AS VARCHAR) AS {q(c)}")
        sel_parts.append(
            f"SELECT discipline, \"HPSA ID\" AS hpsa_id, {', '.join(cols)}, "
            f"COUNT(*) AS n_component_rows FROM {t} "
            f"GROUP BY ALL")
    union = " UNION ALL ".join(sel_parts)
    con.execute(f"""
        CREATE OR REPLACE TABLE designation AS
        WITH g AS ({union}),
        v AS (SELECT *, COUNT(*) OVER (PARTITION BY discipline, hpsa_id) AS n_variants,
                     ROW_NUMBER() OVER (PARTITION BY discipline, hpsa_id
                                        ORDER BY {q('HPSA Designation Date')}, {q('HPSA Score')}) AS attribute_variant
              FROM g)
        SELECT discipline, hpsa_id,
               CASE {q('Designation Type')}
                   {' '.join(f"WHEN '{t}' THEN '{c}'" for t, c in TYPE_CATEGORY.items())}
               END AS designation_category,
               * EXCLUDE (discipline, hpsa_id, n_variants),
               n_variants > 1 AS attribute_conflict
        FROM v""")
    ck.query(con, "designation: no unmapped designation type",
             "SELECT COUNT(*) FROM designation WHERE designation_category IS NULL", lambda v: v == 0)
    got = {(d, h) for d, h in con.execute(
        "SELECT CASE discipline WHEN 'primary care' THEN 'pc' WHEN 'dental health' THEN 'dh' "
        "ELSE 'mh' END, hpsa_id FROM designation WHERE attribute_conflict").fetchall()}
    ck.check("designation: conflicts are exactly the two documented IDs",
             got == KNOWN_CONFLICT_IDS, repr(sorted(got)))
    for spec in specs:
        want = spec["controls"]["ids"] + sum(1 for d, _ in KNOWN_CONFLICT_IDS if d == spec["key"])
        ck.query(con, f"designation: {spec['key']} rows == ids + documented variants ({want:,})",
                 f"SELECT COUNT(*) FROM designation WHERE discipline = '{DISCIPLINES[spec['key'].upper()][0].lower()}'",
                 (lambda e: (lambda v: v == e))(want))
    ck.query(con, "designation: (discipline, hpsa_id, variant) unique",
             "SELECT COUNT(*) - COUNT(DISTINCT (discipline, hpsa_id, attribute_variant)) FROM designation",
             lambda v: v == 0)

    # Long-form conflict records, derived from the component tables themselves.
    rows = []
    for spec in specs:
        key = spec["key"]
        bad_ids = [h for d, h in KNOWN_CONFLICT_IDS if d == key]
        if not bad_ids:
            continue
        t = q(spec["table"])
        have = set(spec["header"])
        for hid in bad_ids:
            for col in DESIGNATION_COLUMNS:
                if col not in have:
                    continue
                vals = [r[0] for r in con.execute(
                    f"SELECT DISTINCT {q(col)} FROM {t} WHERE \"HPSA ID\" = ? ORDER BY 1",
                    [hid]).fetchall()]
                if len(vals) > 1:
                    for v in vals:
                        rows.append((DISCIPLINES[key.upper()][0].lower(), hid, col, v))
    con.execute("CREATE OR REPLACE TABLE attribute_conflicts (discipline VARCHAR, hpsa_id VARCHAR, "
                "column_name VARCHAR, value VARCHAR)")
    con.executemany("INSERT INTO attribute_conflicts VALUES (?, ?, ?, ?)", rows)
    ck.query(con, "attribute_conflicts: both documented IDs present, nothing else",
             "SELECT COUNT(DISTINCT (discipline, hpsa_id)) FROM attribute_conflicts",
             lambda v: v == len(KNOWN_CONFLICT_IDS))


def build_county_presence(con: duckdb.DuckDBPyConnection, specs: list[dict], acs_db: Path,
                          ck: Checker) -> dict:
    con.execute(f"ATTACH '{acs_db}' AS acs (READ_ONLY)")
    acs_counties = con.execute(
        "SELECT COUNT(DISTINCT county_geoid) FROM acs.geographies WHERE sumlevel::int = 50"
    ).fetchone()[0]
    union = " UNION ALL ".join(f"SELECT * FROM (SELECT discipline, "
                               f"\"Common State County FIPS Code\" AS county_geoid, "
                               f"\"Common County Name\" AS county_name, "
                               f"\"Common State Abbreviation\" AS state_abbr, "
                               f"\"HPSA ID\" AS hpsa_id, \"Designation Type\" AS dtype, "
                               f"\"HPSA Component Type Code\" AS ctype, \"HPSA Status\" AS status "
                               f"FROM {q(s['table'])})" for s in specs)
    con.execute(f"""
        CREATE OR REPLACE TABLE county_presence AS
        WITH rows_ AS ({union}),
        des AS (SELECT *,
                   CASE {' '.join(f"WHEN dtype = '{t}' THEN '{c}'" for t, c in TYPE_CATEGORY.items())}
                   END AS category
                FROM rows_ WHERE status = 'Designated'
                  AND regexp_full_match(county_geoid, '[0-9]{{5}}')),
        multi AS (SELECT discipline, hpsa_id
                  FROM des WHERE category = 'geographic'
                  GROUP BY 1, 2 HAVING COUNT(DISTINCT county_geoid) > 1),
        acs_universe AS (SELECT DISTINCT county_geoid FROM acs.geographies WHERE sumlevel::int = 50)
        SELECT d.discipline,
               d.county_geoid,
               min(d.county_name) AS county_name,
               min(d.state_abbr) AS state_abbr,
               true AS any_covered_component,
               COUNT(*) AS n_designated_components,
               COUNT(DISTINCT d.hpsa_id) AS n_designated_ids,
               COUNT(DISTINCT d.hpsa_id) FILTER (WHERE d.category = 'geographic') AS n_geographic_ids,
               COUNT(DISTINCT d.hpsa_id) FILTER (WHERE d.category = 'population') AS n_population_ids,
               COUNT(DISTINCT d.hpsa_id) FILTER (WHERE d.category = 'facility') AS n_facility_ids,
               bool_or(d.category = 'geographic' AND d.ctype = 'SCTY') AS full_county_single_geo,
               bool_or(m.hpsa_id IS NOT NULL) AS in_multi_county_geo,
               bool_or(u.county_geoid IS NOT NULL) AS in_acs_county_universe
        FROM des d
        LEFT JOIN multi m ON m.discipline = d.discipline AND m.hpsa_id = d.hpsa_id
        LEFT JOIN acs_universe u ON u.county_geoid = d.county_geoid
        GROUP BY 1, 2""")

    facts = {"acs_counties": acs_counties, "per_discipline": {}}
    for spec in specs:
        disc = DISCIPLINES[spec["key"].upper()][0].lower()
        c = spec["controls"]
        ck.query(con, f"county_presence: {spec['key']} rows == designated 5-digit counties "
                 f"({c['designated_county_codes_5digit']:,})",
                 f"SELECT COUNT(*) FROM county_presence WHERE discipline = '{disc}'",
                 (lambda e: (lambda v: v == e))(c["designated_county_codes_5digit"]))
        ck.query(con, f"county_presence: {spec['key']} geographic counties == {c['designated_geo_counties']:,}",
                 f"SELECT COUNT(*) FROM county_presence WHERE discipline = '{disc}' AND n_geographic_ids > 0",
                 (lambda e: (lambda v: v == e))(c["designated_geo_counties"]))
        ck.query(con, f"county_presence: {spec['key']} full-county SCTY == {c['single_county_geo_counties']:,}",
                 f"SELECT COUNT(*) FROM county_presence WHERE discipline = '{disc}' AND full_county_single_geo",
                 (lambda e: (lambda v: v == e))(c["single_county_geo_counties"]))
        geo_match, geo_total = con.execute(
            f"SELECT COUNT(*) FILTER (WHERE in_acs_county_universe), COUNT(*) "
            f"FROM county_presence WHERE discipline = '{disc}' AND n_geographic_ids > 0").fetchone()
        facts["per_discipline"][spec["key"]] = {
            "geo_counties": geo_total, "geo_counties_in_acs": geo_match}
        unmatched = con.execute(
            f"SELECT left(county_geoid, 2) AS st, COUNT(*) FROM county_presence "
            f"WHERE discipline = '{disc}' AND NOT in_acs_county_universe GROUP BY 1 ORDER BY 1"
        ).fetchall()
        facts["per_discipline"][spec["key"]]["unmatched_by_state_prefix"] = dict(unmatched)
    con.execute("DETACH acs")
    return facts


def build_reference_tables(con: duckdb.DuckDBPyConnection, specs: list[dict],
                           downloads: Path, ck: Checker) -> None:
    # designation_types
    rows_by_type: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for spec in specs:
        t = q(spec["table"])
        for dtype, code, n in con.execute(
                f"SELECT \"Designation Type\", \"HPSA Type Code\", COUNT(*) FROM {t} GROUP BY 1, 2"
        ).fetchall():
            rows_by_type[(dtype, code)][spec["key"]] += n
    con.execute("CREATE OR REPLACE TABLE designation_types (designation_type VARCHAR, "
                "hpsa_type_code VARCHAR, category VARCHAR, pc_rows BIGINT, dh_rows BIGINT, mh_rows BIGINT)")
    recs = []
    for (dtype, code), counts in sorted(rows_by_type.items()):
        if dtype not in TYPE_CATEGORY:
            raise SystemExit(f"unmapped designation type: {dtype!r} — extend TYPE_CATEGORY deliberately")
        recs.append((dtype, code, TYPE_CATEGORY[dtype],
                     counts.get("pc", 0), counts.get("dh", 0), counts.get("mh", 0)))
    con.executemany("INSERT INTO designation_types VALUES (?, ?, ?, ?, ?, ?)", recs)
    ck.query(con, "designation_types: three distinct categories",
             "SELECT COUNT(DISTINCT category) FROM designation_types", lambda v: v == 3)
    ck.query(con, "designation_types: row counts reconcile to the component total",
             "SELECT (SELECT SUM(pc_rows + dh_rows + mh_rows) FROM designation_types) = "
             f"{PLAN['total_rows']}", lambda v: v is True or v == 1)

    # source_dictionary (HRSA metadata workbook, main sheet verbatim)
    import openpyxl
    wb = openpyxl.load_workbook(downloads / PLAN["dictionary"]["file"], read_only=True)
    ws = wb["DD_HPSA_METADATA_VX"]
    rows = [[("" if v is None else str(v)) for v in r] for r in ws.iter_rows(values_only=True)]
    hdr, data = rows[0], rows[1:]
    cols = ", ".join(f"{q(c)} VARCHAR" for c in hdr)
    con.execute(f"CREATE OR REPLACE TABLE source_dictionary ({cols})")
    con.executemany(f"INSERT INTO source_dictionary VALUES ({', '.join(['?'] * len(hdr))})", data)
    ck.query(con, "source_dictionary: non-empty",
             "SELECT COUNT(*) FROM source_dictionary", lambda v: v > 50)


def build_sources_table(con: duckdb.DuckDBPyConnection, specs: list[dict], facts: dict,
                        acs_db: Path, ck: Checker) -> None:
    con.execute("""CREATE OR REPLACE TABLE sources (
        role VARCHAR, discipline VARCHAR, file VARCHAR, url VARCHAR, landing VARCHAR,
        sha256 VARCHAR, bytes BIGINT, last_modified VARCHAR, retrieved_utc VARCHAR,
        rows BIGINT, data_columns INTEGER, warehouse_date VARCHAR,
        semantic_fingerprint VARCHAR, semantic_fingerprint_excludes VARCHAR, note VARCHAR)""")
    for spec in specs:
        wh = list(spec["controls"]["warehouse_dates"])[0]
        sent = spec["controls"]["sentinel_county_codes_designated"]
        excluded = (spec["controls"]["designated_county_codes_incl_sentinel"]
                    - spec["controls"]["designated_county_codes_5digit"])
        con.execute("INSERT INTO sources VALUES ('hpsa_extract', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [
            DISCIPLINES[spec["key"].upper()][0].lower(), spec["file"], spec["url"], PLAN["landing"],
            spec["sha256"], spec["bytes"], spec["last_modified"], spec["retrieved_utc"],
            spec["rows"], spec["columns"], wh,
            spec["semantic_fingerprint"], "; ".join(WAREHOUSE_COLUMNS),
            f"trailing empty header name (tested exception); daily regeneration; "
            f"{excluded} non-5-digit designated county code(s) excluded from county_presence "
            f"(sentinel rows: {json.dumps(sent)})"])
    d = PLAN["dictionary"]
    con.execute("INSERT INTO sources VALUES ('metadata_workbook', NULL, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, NULL, NULL, NULL, ?)", [
        d["file"], d["url"], PLAN["landing"], d["sha256"], d["bytes"],
        d.get("last_modified"), d.get("retrieved_utc"),
        "HPSA Data Mart metadata; loaded verbatim as source_dictionary"])
    con.execute("INSERT INTO sources VALUES ('linkage_reference', NULL, ?, ?, NULL, ?, ?, NULL, NULL, NULL, NULL, NULL, NULL, NULL, ?)", [
        "census_acs5.duckdb", ACS_PIN["attach_url"], ACS_PIN["sha256"], ACS_PIN["bytes"],
        f"pinned census-acs5 revision {ACS_PIN['revision']}; county universe "
        f"({facts['acs_counties']} counties, sumlevel 50) used for in_acs_county_universe"])
    ck.check("sources: local ACS artifact matches the pin",
             sha256_file(acs_db) == ACS_PIN["sha256"] and acs_db.stat().st_size == ACS_PIN["bytes"])
    ck.query(con, "sources: 5 rows", "SELECT COUNT(*) FROM sources", lambda v: v == 5)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workdir", required=True, type=Path)
    ap.add_argument("--downloads", type=Path, default=DEFAULT_DOWNLOADS)
    ap.add_argument("--acs-db", type=Path, default=DEFAULT_ACS)
    args = ap.parse_args()
    args.workdir.mkdir(parents=True, exist_ok=True)
    db_path = args.workdir / DB_NAME

    con = connect(db_path, fresh=True, memory_limit="4GB", threads=4,
                  temp_dir=str(args.workdir / "duckdb_tmp"))
    ck = Checker("hrsa-hpsa build gates")

    specs = PLAN["files"]
    file_facts = []
    for spec in specs:
        file_facts.append(load_component_table(con, spec, args.downloads, ck))
        assert_controls(con, spec, ck)
    ck.report()
    ck.exit_if_failed()

    build_designation(con, specs, ck)
    facts = build_county_presence(con, specs, args.acs_db, ck)
    build_reference_tables(con, specs, args.downloads, ck)
    build_sources_table(con, specs, facts, args.acs_db, ck)

    con.execute("""CREATE OR REPLACE VIEW components AS
        SELECT * FROM components_pc
        UNION ALL BY NAME SELECT * FROM components_dh
        UNION ALL BY NAME SELECT * FROM components_mh""")
    ck.query(con, "components view: union of the three extracts",
             "SELECT COUNT(*) FROM components", lambda v: v == PLAN["total_rows"])

    descriptions = dict(TABLE_DESCRIPTIONS)
    for spec, ff in zip(specs, file_facts):
        descriptions[spec["table"]] = COMPONENT_DESC.format(
            disc=DISCIPLINES[spec["key"].upper()][0], file=spec["file"],
            wh=list(spec["controls"]["warehouse_dates"])[0],
            rows=spec["rows"], cols=spec["columns"])
    descriptions = {k: v for k, v in descriptions.items() if v}
    ensure_metadata(con, descriptions=descriptions,
                    source_url=PLAN["landing"],
                    license="Public domain (U.S. government work; HRSA Bureau of Health Workforce)")
    build_columns_table(con, join_hints=JOIN_HINTS)
    export_dictionary(con, REPO / "DICTIONARY.md", intro=[
        "Source: [HRSA Data Downloads](https://data.hrsa.gov/data/download) — Health Professional "
        "Shortage Areas detail extracts (primary care, dental health, mental health) plus the HPSA "
        "Data Mart metadata workbook. U.S. government work (public domain).",
        f"Snapshot: warehouse date {list(specs[0]['controls']['warehouse_dates'])[0]} "
        f"(HRSA regenerates these files DAILY; compare snapshots with the semantic fingerprint in "
        f"`sources`, which excludes only the warehouse load-date pair).",
        "Designation taxonomy (geographic / population / facility) per the HRSA Manual for "
        "Policies and Procedures: see `designation_types`. A designation can span many places; "
        "county presence NEVER means every county resident is covered, and a current snapshot "
        "cannot establish historical shortage status.",
    ], style="registry")

    ck.report()
    ck.exit_if_failed()
    con.close()

    receipt = detect_build_provenance(command=" ".join(["python"] + sys.argv))
    (args.workdir / "build-receipt.json").write_text(json.dumps(receipt, indent=1) + "\n")
    evidence = {
        "built_at": utcnow(),
        "db": str(db_path), "db_sha256": sha256_file(db_path), "db_bytes": db_path.stat().st_size,
        "acs_linkage": {**ACS_PIN, "facts": facts},
        "files": [{"key": s["key"], "rows": s["rows"],
                   "semantic_fingerprint": s["semantic_fingerprint"]} for s in specs],
    }
    (args.workdir / "build-evidence.json").write_text(json.dumps(evidence, indent=1) + "\n")
    print(f"\nBuilt {db_path} ({db_path.stat().st_size:,} bytes)")
    print(json.dumps(facts, indent=1))


if __name__ == "__main__":
    main()
