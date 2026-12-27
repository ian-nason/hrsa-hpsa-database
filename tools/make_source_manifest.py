#!/usr/bin/env python3
"""Render evidence/sources-manifest.json (for --source-manifest) from plan.json."""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
import build_database as bd  # noqa: E402

plan = json.loads((REPO / "plan.json").read_text())

out = {
    "landing": plan["landing"],
    "designation_manual": plan["designation_manual"],
    "frozen_utc": plan["frozen_utc"],
    "parser_contract": plan["parser_contract"],
    "semantic_comparison": plan["semantic_comparison"],
    "files": {f["table"]: {
        "discipline": f["discipline"], "url": f["url"], "bytes": f["bytes"],
        "sha256": f["sha256"], "last_modified": f["last_modified"],
        "retrieved_utc": f["retrieved_utc"], "rows": f["rows"],
        "data_columns": f["columns"],
        "warehouse_date": list(f["controls"]["warehouse_dates"])[0],
        "semantic_fingerprint": f["semantic_fingerprint"],
        "semantic_fingerprint_excludes": f["semantic_fingerprint_excludes"],
    } for f in plan["files"]},
    "dictionary": plan["dictionary"],
    "linkage_reference_census_acs5": {
        **bd.ACS_PIN,
        "note": "pinned census-acs5 revision used for county_presence.in_acs_county_universe",
    },
    "raw_retained": ("gzipped under sources/ in this repo (gzip -n, roundtrip-verified to the "
                     "pinned sha256); HRSA regenerates the live files daily"),
}
(REPO / "evidence").mkdir(exist_ok=True)
(REPO / "evidence" / "sources-manifest.json").write_text(json.dumps(out, indent=1) + "\n")
print("wrote evidence/sources-manifest.json:", len(out["files"]), "files")
