import hashlib
import json
import os
import re
import sys
from pathlib import Path

import duckdb
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import build_database as bd  # noqa: E402
from hpsa_parser import (DISCIPLINES, WAREHOUSE_COLUMNS, HpsaFormatError,
                         parse_file, semantic_fingerprint)  # noqa: E402

PLAN = json.loads((REPO / "plan.json").read_text())
DB = Path(os.environ.get(
    "HRSA_DB", str(REPO / "work" / "hrsa_hpsa.duckdb")))

# Dated controls for the 2026-12-26 extracts. A NEW edition
# must be refrozen, never forced to these numbers.
CONTROLS = {
    "pc": {"rows": 81289, "ids": 18021, "active": 7967, "geo_counties": 1057,
           "geo_in_acs": 994, "scty": 875, "multi": 160, "pairs": 1226},
    "dh": {"rows": 47979, "ids": 13544, "active": 7339, "geo_counties": 550,
           "geo_in_acs": 486, "scty": 491, "multi": 108, "pairs": 565},
    "mh": {"rows": 42689, "ids": 11692, "active": 6651, "geo_counties": 1803,
           "geo_in_acs": 1739, "scty": 1728, "multi": 337, "pairs": 1900},
}
DISC_NAME = {"pc": "primary care", "dh": "dental health", "mh": "mental health"}


# ---------------------------------------------------------------- plan frozen

def test_plan_integrity():
    files = PLAN["files"]
    assert [f["key"] for f in files] == ["pc", "dh", "mh"]
    assert PLAN["total_rows"] == sum(f["rows"] for f in files) == 171957
    for f in files:
        a = CONTROLS[f["key"]]
        assert f["rows"] == a["rows"]
        assert f["controls"]["ids"] == a["ids"]
        assert f["controls"]["active_ids"] == a["active"]
        assert f["controls"]["designated_geo_counties"] == a["geo_counties"]
        assert f["controls"]["single_county_geo_counties"] == a["scty"]
        assert f["controls"]["multi_county_active_ids"] == a["multi"]
        assert f["controls"]["designated_geo_id_county_pairs"] == a["pairs"]
        assert re.fullmatch(r"[0-9a-f]{64}", f["sha256"])
        assert re.fullmatch(r"[0-9a-f]{64}", f["semantic_fingerprint"])
        assert f["columns"] == DISCIPLINES[f["key"].upper()][1]
        for c in WAREHOUSE_COLUMNS:
            assert c in f["header"]
        # exactly one warehouse date per file, and it names the snapshot
        assert len(f["controls"]["warehouse_dates"]) == 1


def test_plan_type_taxonomy_complete():
    for f in PLAN["files"]:
        for t in f["controls"]["designation_type_counts"]:
            assert t in bd.TYPE_CATEGORY, f"unmapped designation type {t!r}"
    assert set(bd.TYPE_CATEGORY.values()) == {"geographic", "population", "facility"}


def test_designation_columns_exclude_facility_location():
    for col in ("HPSA Address", "HPSA City", "HPSA Postal Code", "Longitude", "Latitude",
                "BHCMIS Organization Identification Number"):
        assert col not in bd.DESIGNATION_COLUMNS


# ------------------------------------------------------------- parser contract

def write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8-sig")
    return p


HDR = ("A,B,Data Warehouse Record Create Date,Data Warehouse Record Create Date Text,\r\n")


def test_parser_accepts_trailing_empty_header_only(tmp_path):
    p = write(tmp_path, "ok.csv", HDR + "1,2,d,dt\r\n3,4,d,dt\r\n")
    header, rows = parse_file(p, 4)
    assert header == ["A", "B", "Data Warehouse Record Create Date",
                      "Data Warehouse Record Create Date Text"]
    assert rows == [["1", "2", "d", "dt"], ["3", "4", "d", "dt"]]


def test_parser_rejects_header_without_trailing_empty(tmp_path):
    p = write(tmp_path, "bad.csv", HDR.rstrip("\r\n").rstrip(",") + "\r\n1,2,d,dt\r\n")
    with pytest.raises(HpsaFormatError, match="trailing EMPTY header"):
        parse_file(p, 4)


def test_parser_rejects_second_empty_header_name(tmp_path):
    p = write(tmp_path, "bad.csv", "A,,C,\r\n1,2,3\r\n")
    with pytest.raises(HpsaFormatError, match="empty header name before"):
        parse_file(p, 3)


def test_parser_rejects_duplicate_header_names(tmp_path):
    p = write(tmp_path, "bad.csv", "A,A,C,\r\n1,2,3\r\n")
    with pytest.raises(HpsaFormatError, match="duplicate header names"):
        parse_file(p, 3)


def test_parser_rejects_wrong_width_rows(tmp_path):
    for row in ("1,2,d", "1,2,d,dt,extra"):
        p = write(tmp_path, "bad.csv", HDR + row + "\r\n")
        with pytest.raises(HpsaFormatError, match="fields, header has"):
            parse_file(p, 4)


def test_parser_rejects_unexpected_header_width(tmp_path):
    p = write(tmp_path, "bad.csv", HDR + "1,2,d,dt\r\n")
    with pytest.raises(HpsaFormatError, match="expected 65"):
        parse_file(p, 65)


# ------------------------------------------------- semantic comparison rule

def test_warehouse_date_change_alone_is_not_a_data_change(tmp_path):
    a = write(tmp_path, "a.csv", HDR + "1,2,2026/12/26,12/26/2026\r\n")
    b = write(tmp_path, "b.csv", HDR + "1,2,2026/12/27,12/27/2026\r\n")
    c = write(tmp_path, "c.csv", HDR + "1,CHANGED,2026/12/27,12/27/2026\r\n")
    fa, fb, fc = (semantic_fingerprint(p, 4) for p in (a, b, c))
    assert fa == fb, "warehouse-date-only change must not alter the semantic fingerprint"
    assert fa != fc, "a real cell change must alter the semantic fingerprint"
    # raw byte identity still distinguishes the files
    assert (hashlib.sha256(a.read_bytes()).hexdigest()
            != hashlib.sha256(b.read_bytes()).hexdigest())


def test_fingerprint_is_order_free(tmp_path):
    a = write(tmp_path, "a.csv", HDR + "1,2,d,dt\r\n3,4,d,dt\r\n")
    b = write(tmp_path, "b.csv", HDR + "3,4,d,dt\r\n1,2,d,dt\r\n")
    assert semantic_fingerprint(a, 4) == semantic_fingerprint(b, 4)


# ------------------------------------------------------------- built database

needs_db = pytest.mark.skipif(not DB.exists(), reason=f"built database not present at {DB}")


@pytest.fixture(scope="module")
def con():
    if not DB.exists():
        pytest.skip("no built database")
    c = duckdb.connect(str(DB), read_only=True)
    yield c
    c.close()


@needs_db
def test_db_component_tables_exact(con):
    for f in PLAN["files"]:
        n = con.execute(f'SELECT COUNT(*) FROM "{f["table"]}"').fetchone()[0]
        assert n == f["rows"]
        nn = con.execute(f'SELECT COUNT(*) - COUNT(DISTINCT source_row) FROM "{f["table"]}"').fetchone()[0]
        assert nn == 0


@needs_db
def test_db_designation_grain(con):
    for key, a in CONTROLS.items():
        ids, rows = con.execute(
            "SELECT COUNT(DISTINCT hpsa_id), COUNT(*) FROM designation WHERE discipline = ?",
            [DISC_NAME[key]]).fetchone()
        assert ids == a["ids"]
        extra = 1 if key in ("pc", "dh") else 0
        assert rows == ids + extra
    bad = {tuple(r) for r in con.execute(
        "SELECT discipline, hpsa_id FROM designation WHERE attribute_conflict").fetchall()}
    assert bad == {("primary care", "12099920F8"), ("dental health", "620153")}
    cat = dict(con.execute(
        "SELECT designation_category, COUNT(*) FROM designation GROUP BY 1").fetchall())
    assert set(cat) == {"geographic", "population", "facility"}


@needs_db
def test_db_county_presence_controls(con):
    for key, a in CONTROLS.items():
        row = con.execute(
            "SELECT COUNT(*) FILTER (WHERE n_geographic_ids > 0), "
            "       COUNT(*) FILTER (WHERE n_geographic_ids > 0 AND in_acs_county_universe), "
            "       COUNT(*) FILTER (WHERE full_county_single_geo) "
            "FROM county_presence WHERE discipline = ?", [DISC_NAME[key]]).fetchone()
        assert row[0] == a["geo_counties"]
        assert row[1] == a["geo_in_acs"]
        assert row[2] == a["scty"]
    # full-county flag implies geographic presence, never a bare facility
    assert con.execute(
        "SELECT COUNT(*) FROM county_presence WHERE full_county_single_geo AND n_geographic_ids = 0"
    ).fetchone()[0] == 0
    # every county key is a 5-digit code (sentinels excluded by construction)
    assert con.execute(
        "SELECT COUNT(*) FROM county_presence WHERE NOT regexp_full_match(county_geoid, '[0-9]{5}')"
    ).fetchone()[0] == 0


@needs_db
def test_db_multi_county_ids(con):
    for key, a in CONTROLS.items():
        n = con.execute("""
            SELECT COUNT(*) FROM (
              SELECT "HPSA ID" FROM components
              WHERE discipline = ? AND "HPSA Status" = 'Designated'
                AND regexp_full_match("Common State County FIPS Code", '[0-9]{5}')
              GROUP BY 1 HAVING COUNT(DISTINCT "Common State County FIPS Code") > 1)""",
            [DISC_NAME[key]]).fetchone()[0]
        assert n == a["multi"]


@needs_db
def test_db_sources_and_metadata(con):
    rows = con.execute("SELECT role, COUNT(*) FROM sources GROUP BY 1").fetchall()
    assert dict(rows) == {"hpsa_extract": 3, "metadata_workbook": 1, "linkage_reference": 1}
    fp = dict(con.execute(
        "SELECT file, semantic_fingerprint FROM sources WHERE role = 'hpsa_extract'").fetchall())
    for f in PLAN["files"]:
        assert fp[f["file"]] == f["semantic_fingerprint"]
    meta = {r[0] for r in con.execute("SELECT table_name FROM _metadata").fetchall()}
    assert "components" not in meta  # the view is never counted as a table
    for t in ("components_pc", "components_dh", "components_mh", "designation",
              "county_presence", "designation_types", "attribute_conflicts",
              "source_dictionary", "sources"):
        assert t in meta


@needs_db
def test_non_acs_counties_are_island_areas_only():
    """Every county outside the ACS universe is an island area; CT matches."""
    con = duckdb.connect(str(DB), read_only=True)
    got = {r[0] for r in con.execute(
        "SELECT DISTINCT left(county_geoid, 2) FROM county_presence "
        "WHERE NOT in_acs_county_universe").fetchall()}
    assert got == {"60", "64", "66", "68", "69", "70", "78"}
    ct = con.execute("SELECT bool_and(in_acs_county_universe), COUNT(DISTINCT county_geoid) "
                     "FROM county_presence WHERE county_geoid LIKE '09%'").fetchone()
    assert ct == (True, 9)
