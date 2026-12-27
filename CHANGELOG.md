# Changelog

## 1.0.0 (2026-12-26)

- First release. One dated snapshot (warehouse date 2026-12-26) of HRSA's
  three HPSA detail extracts (primary care, dental health, mental health;
  171,957 source rows) as exact-copy component tables plus derived
  `designation` (snapshot x discipline x HPSA ID; attribute invariance
  checked, two withdrawn conflicting IDs documented), `county_presence`
  (Designated rows, 5-digit county codes, verified full-county and
  multi-county flags, pinned census-acs5 universe membership) and the
  `designation_types` / `attribute_conflicts` / `source_dictionary` /
  `sources` reference tables.
- Strict parser contract: utf-8-sig, one trailing empty header name (the
  single tested exception), exact data widths 65/64/64; any other shape
  fails the build. Dual-reader (python csv vs DuckDB `read_csv` with an
  explicit schema) row and cell-multiset equality gates.
- Semantic refresh convention: fingerprint over everything except the two
  warehouse load-date columns; raw file SHA-256 preserved separately.
