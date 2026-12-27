"""Strict parser for the HRSA BCD_HPSA_FCT_DET_{PC,DH,MH}.csv extracts.

Source facts (verified on the 2026-12-26 files and frozen in plan.json):

* encoding ``utf-8-sig`` (BOM on the first header cell);
* the header line carries one TRAILING EMPTY column name beyond the data
  width (66 names for PC, 65 for DH/MH, the last one ``''``);
* every data row carries exactly the data width — 65 fields (PC) or 64
  fields (DH/MH) — i.e. one field FEWER than the header has names.

The trailing empty header name is the one narrowly tested exception this
parser allows. Everything else fails loudly: a trailing header name that is
non-empty, a second empty header name, a data row of any other width, or a
duplicate header name. HRSA regenerates the files daily, so a width change is
a real format change and must stop the build, never be padded or truncated.
"""
from __future__ import annotations

import csv
import hashlib
from pathlib import Path

# Discipline key -> (HPSA Discipline Class value in the data, data-row width).
DISCIPLINES = {
    "PC": ("Primary Care", 65),
    "DH": ("Dental Health", 64),
    "MH": ("Mental Health", 64),
}

# A change in these two columns ALONE is not a data change: HRSA stamps every
# row with the warehouse load date on each daily regeneration. The semantic
# fingerprint excludes exactly these; the raw file sha256 is kept separately.
WAREHOUSE_COLUMNS = (
    "Data Warehouse Record Create Date",
    "Data Warehouse Record Create Date Text",
)


class HpsaFormatError(ValueError):
    """The file does not match the frozen HPSA extract shape."""


def parse_header(raw_header: list[str], path: str = "") -> list[str]:
    """Validate the raw header and return it WITHOUT the trailing empty name."""
    if not raw_header or raw_header[-1] != "":
        raise HpsaFormatError(
            f"{path}: expected a trailing EMPTY header name (the tested exception), "
            f"got {raw_header[-1]!r} as the last of {len(raw_header)} names")
    header = raw_header[:-1]
    if any(c == "" for c in header):
        raise HpsaFormatError(f"{path}: empty header name before the trailing one")
    if len(set(header)) != len(header):
        dupes = sorted({c for c in header if header.count(c) > 1})
        raise HpsaFormatError(f"{path}: duplicate header names {dupes}")
    if any(c.startswith("\ufeff") for c in header):
        raise HpsaFormatError(f"{path}: BOM leaked into a header name (wrong encoding?)")
    return header


def iter_rows(path: Path | str, expected_width: int | None = None):
    """Yield (header, row_number, row) with strict width enforcement.

    ``row_number`` is 1-based over data rows (header excluded) and is the
    stable source-row key for this snapshot. Fails on any data row whose
    width differs from the header's data width.
    """
    path = Path(path)
    with open(path, encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        header = parse_header(next(reader), str(path))
        width = len(header)
        if expected_width is not None and width != expected_width:
            raise HpsaFormatError(
                f"{path}: header declares {width} data columns, expected {expected_width}")
        for n, row in enumerate(reader, start=1):
            if len(row) != width:
                raise HpsaFormatError(
                    f"{path}: data row {n} has {len(row)} fields, header has {width} names "
                    f"(no padding, no truncation — a width change is a format change)")
            yield header, n, row


def parse_file(path: Path | str, expected_width: int | None = None):
    """Strictly parse a whole file; return (header, rows)."""
    header: list[str] = []
    rows: list[list[str]] = []
    for header, _n, row in iter_rows(path, expected_width):
        rows.append(row)
    return header, rows


def semantic_row_key(header: list[str], row: list[str]) -> str:
    """Per-row digest over every column EXCEPT the warehouse load-date pair."""
    drop = {header.index(c) for c in WAREHOUSE_COLUMNS if c in header}
    if len(drop) != len(WAREHOUSE_COLUMNS):
        missing = [c for c in WAREHOUSE_COLUMNS if c not in header]
        raise HpsaFormatError(f"warehouse columns missing from header: {missing}")
    payload = "\x1f".join(v for i, v in enumerate(row) if i not in drop)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def semantic_fingerprint(path: Path | str, expected_width: int | None = None) -> str:
    """Order-free fingerprint of a file's rows, excluding the warehouse dates."""
    keys = [semantic_row_key(h, row) for h, _n, row in iter_rows(path, expected_width)]
    return hashlib.sha256(("\n".join(sorted(keys)) + "\n").encode()).hexdigest()
