# hrsa-hpsa-database

Builder for the [`Nason/hrsa-hpsa-database`](https://huggingface.co/datasets/Nason/hrsa-hpsa-database)
DuckDB release: one dated snapshot of HRSA's three **Health Professional
Shortage Area (HPSA)** detail extracts — primary care, dental health, mental
health — from the official [HRSA data downloads](https://data.hrsa.gov/data/download).
U.S. government work (public domain).

## What is in the database

| Table | Grain | Notes |
|---|---|---|
| `components_pc` / `components_dh` / `components_mh` | source row | exact VARCHAR copies (65/64/64 source columns) + `discipline`, `source_file`, `source_row`; all statuses kept; `components` view UNIONs BY NAME |
| `designation` | discipline × HPSA ID × attribute tuple | designation-level columns verbatim + `designation_category` (geographic / population / facility per the [HRSA manual](https://programportal.hrsa.gov/docs/pco/Manual-for-Policies-and-Procedures.pdf)); invariance checked — exactly two withdrawn IDs conflict (PC `12099920F8`, DH `620153`) |
| `county_presence` | discipline × 5-digit county | Designated rows only; verified `full_county_single_geo` (SCTY), `in_multi_county_geo`, `in_acs_county_universe` (pinned live census-acs5) |
| `designation_types`, `attribute_conflicts`, `source_dictionary`, `sources` | reference | taxonomy, documented invariance violations, HRSA metadata workbook verbatim, per-file pins + semantic fingerprints |

## Source facts the build enforces

- encoding `utf-8-sig`; each header carries **one trailing empty column
  name**; data rows carry exactly 65 (PC) / 64 (DH) / 64 (MH) fields. The
  trailing header name is the one narrowly tested parser exception
  (`hpsa_parser.py`); any other shape fails the build.
- HRSA regenerates these files **daily** and stamps every row with the
  warehouse load date. Refreshes compare the **semantic fingerprint** — the
  order-free digest over every column except the two warehouse load-date
  columns — so a warehouse-date change alone is never a data change. The raw
  file SHA-256 is pinned separately (`plan.json`, `sources`).
- Dual readers (python `csv` and DuckDB `read_csv` with an explicit schema,
  no auto-detection) must agree on row counts and the order-free cell
  multiset before anything else runs.
- Every dated control in `plan.json` (rows, IDs, designated IDs, status /
  type / component distributions, county universes, SCTY full-county
  counts, multi-county IDs, ID-county pairs) is re-asserted at build time.
  Controls are dated: a new edition is refrozen with
  `tools/freeze_plan.py`, never forced to old counts.

## Build

```bash
uv sync
uv run python tools/freeze_plan.py --downloads DIR --headers DIR   # only for a NEW edition
uv run python build_database.py --workdir WORK [--downloads DIR] [--acs-db PATH]
uv run pytest           # parser contract + plan + built-database gates
```

Publication uses `datapond_build.publish` (0.1.9 fail-closed provenance: the
tree must be clean and the build receipt must name the publishing commit).
The pinned raw extracts are retained gzipped under `sources/` (gzip `-n`,
roundtrip-verified) because HRSA's live files are regenerated daily and this
exact edition is otherwise unrecoverable.

## Read the data honestly

- County **presence** means some component of a current designation touches
  the county. Only `full_county_single_geo` verifies whole-county geographic
  coverage; population HPSAs cover defined population groups and facility
  HPSAs cover a facility.
- A multi-county geographic HPSA's designation population is shared across
  its counties — never count it once per county (`in_multi_county_geo`).
- A current snapshot cannot establish historical shortage status.
- Facility street addresses and coordinates are shipped verbatim as facility
  attributes of the source rows and are not featured in any example.
