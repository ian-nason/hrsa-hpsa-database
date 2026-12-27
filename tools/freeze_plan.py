#!/usr/bin/env python3
"""Freeze plan.json for the hrsa-hpsa build from already-downloaded source files.

Reads the three BCD_HPSA_FCT_DET_{PC,DH,MH}.csv extracts plus the
HPSA_DATAMART_METADATA.XLSX dictionary from --downloads, profiles them with the
strict parser (the same one the build uses), computes every dated control and
the semantic fingerprint (everything EXCEPT the two warehouse load-date
columns), and writes plan.json next to this repo's build script.

The controls frozen here are DATED: HRSA regenerates these files daily and
every row carries the warehouse date. A later fetch is a different edition —
refreeze, never force the old counts.

Usage: python tools/freeze_plan.py --downloads DIR [--headers DIR]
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

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from hpsa_parser import (DISCIPLINES, WAREHOUSE_COLUMNS, parse_file,
                         semantic_row_key)  # noqa: E402

LANDING = "https://data.hrsa.gov/data/download"
BASE = "https://data.hrsa.gov/DataDownload/DD_Files/"
MANUAL = "https://programportal.hrsa.gov/docs/pco/Manual-for-Policies-and-Procedures.pdf"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def profile(path: Path, expected_width: int) -> dict:
    """Strict parse + every dated control + semantic fingerprint."""
    header, rows = parse_file(path, expected_width)
    idx = {c: i for i, c in enumerate(header)}

    def g(row, col):
        return row[idx[col]]

    ids, active = set(), set()
    types, comps, statuses, dates = Counter(), Counter(), Counter(), Counter()
    id_type_comp = set()
    desig_counties, desig_counties_5d, geo_counties, scty_counties = set(), set(), set(), set()
    geo_pairs = set()
    sentinel_counties = Counter()
    active_id_counties: dict[str, set] = defaultdict(set)
    row_keys = []
    for row in rows:
        row_keys.append(semantic_row_key(header, row))
        hid = g(row, "HPSA ID")
        st = g(row, "HPSA Status")
        dty = g(row, "Designation Type")
        fips = g(row, "Common State County FIPS Code")
        ids.add(hid)
        statuses[st] += 1
        types[dty] += 1
        comps[g(row, "HPSA Component Type Code")] += 1
        dates[g(row, "Data Warehouse Record Create Date Text")] += 1
        id_type_comp.add((hid, g(row, "HPSA Component Type Code"),
                          g(row, "HPSA Component Source Identification Number")))
        if st == "Designated":
            active.add(hid)
            if fips:
                desig_counties.add(fips)
            if re.fullmatch(r"\d{5}", fips):
                desig_counties_5d.add(fips)
                active_id_counties[hid].add(fips)
            elif fips:
                sentinel_counties[fips] += 1
            if "Geographic" in dty and re.fullmatch(r"\d{5}", fips):
                geo_counties.add(fips)
                geo_pairs.add((hid, fips))
                if g(row, "HPSA Component Type Code") == "SCTY":
                    scty_counties.add(fips)
    multi_county_active = sum(1 for cs in active_id_counties.values() if len(cs) > 1)
    fingerprint = hashlib.sha256(("\n".join(sorted(row_keys)) + "\n").encode()).hexdigest()
    return {
        "rows": len(rows),
        "columns": len(header),
        "header": header,
        "controls": {
            "ids": len(ids),
            "active_ids": len(active),
            "distinct_id_type_component": len(id_type_comp),
            "status_counts": dict(statuses),
            "designation_type_counts": dict(types),
            "component_type_counts": dict(comps),
            "warehouse_dates": dict(dates),
            "designated_county_codes_incl_sentinel": len(desig_counties),
            "designated_county_codes_5digit": len(desig_counties_5d),
            "sentinel_county_codes_designated": dict(sentinel_counties),
            "designated_geo_counties": len(geo_counties),
            "designated_geo_id_county_pairs": len(geo_pairs),
            "single_county_geo_counties": len(scty_counties),
            "multi_county_active_ids": multi_county_active,
        },
        "semantic_fingerprint": fingerprint,
        "semantic_fingerprint_excludes": list(WAREHOUSE_COLUMNS),
    }


def read_header_meta(headers_dir: Path | None, tag: str) -> dict:
    out = {"last_modified": None, "retrieved_utc": None}
    if headers_dir is None:
        return out
    p = headers_dir / f"hdr_{tag}.txt"
    if not p.exists():
        return out
    for line in p.read_text().splitlines():
        low = line.lower()
        if low.startswith("last-modified:"):
            out["last_modified"] = line.split(":", 1)[1].strip()
        elif low.startswith("date:"):
            out["retrieved_utc"] = line.split(":", 1)[1].strip()
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--downloads", required=True, type=Path)
    ap.add_argument("--headers", type=Path, help="dir with curl -D header dumps (hdr_PC.txt ...)")
    args = ap.parse_args()

    files = []
    for key, (disc, width) in DISCIPLINES.items():
        name = f"BCD_HPSA_FCT_DET_{key}.csv"
        path = args.downloads / name
        prof = profile(path, width)
        meta = read_header_meta(args.headers, key)
        files.append({
            "key": key.lower(),
            "discipline": disc,
            "table": f"components_{key.lower()}",
            "file": name,
            "url": BASE + name,
            "bytes": path.stat().st_size,
            "sha256": sha256_file(path),
            **meta,
            **prof,
        })
        print(f"{key}: {prof['rows']} rows, fingerprint {prof['semantic_fingerprint'][:16]}…")

    dict_path = args.downloads / "HPSA_DATAMART_METADATA.XLSX"
    plan = {
        "dataset_id": "hrsa-hpsa",
        "frozen_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "landing": LANDING,
        "designation_manual": MANUAL,
        "encoding": "utf-8-sig",
        "parser_contract": (
            "each header line carries one TRAILING EMPTY column name beyond the data width; "
            "data rows carry exactly the data width (PC 65, DH 64, MH 64 fields); any other "
            "shape fails the build"),
        "semantic_comparison": (
            "a change in the two warehouse load-date columns ALONE is not a data change; the "
            "semantic fingerprint is the sha256 of the sorted per-row digests over every other "
            "column; the raw file sha256 is preserved separately"),
        "files": files,
        "dictionary": {
            "file": dict_path.name,
            "url": BASE + dict_path.name,
            "bytes": dict_path.stat().st_size,
            "sha256": sha256_file(dict_path),
            **read_header_meta(args.headers, "DICT"),
        },
        "total_rows": sum(f["rows"] for f in files),
    }
    out = REPO / "plan.json"
    out.write_text(json.dumps(plan, indent=1) + "\n")
    print(f"wrote {out}: {plan['total_rows']} source rows across {len(files)} files")


if __name__ == "__main__":
    main()
