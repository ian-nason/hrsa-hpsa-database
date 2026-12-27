# Data Dictionary

Source: [HRSA Data Downloads](https://data.hrsa.gov/data/download) — Health Professional Shortage Areas detail extracts (primary care, dental health, mental health) plus the HPSA Data Mart metadata workbook. U.S. government work (public domain).
Snapshot: warehouse date 2026/12/26 (HRSA regenerates these files DAILY; compare snapshots with the semantic fingerprint in `sources`, which excludes only the warehouse load-date pair).
Designation taxonomy (geographic / population / facility) per the HRSA Manual for Policies and Procedures: see `designation_types`. A designation can span many places; county presence NEVER means every county resident is covered, and a current snapshot cannot establish historical shortage status.

## attribute_conflicts

Long-form record of every designation-level attribute-invariance violation in this snapshot: discipline, hpsa_id, column_name and each distinct value. Exactly two withdrawn IDs violate invariance (PC 12099920F8, DH 620153).

Rows: 58

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| discipline | VARCHAR | 0.0% | dental health | primary care / dental health / mental health; joins across all tables |
| hpsa_id | VARCHAR | 0.0% | 12099920F8 | HPSA designation identifier; joins components_*."HPSA ID", designation, attribute_conflicts; one ID can span many component places |
| column_name | VARCHAR | 0.0% | % of Population Below 100% Poverty |  |
| value | VARCHAR | 0.0% |  |  |

## components_dh

HRSA HPSA detail extract, Dental Health (BCD_HPSA_FCT_DET_DH.csv, warehouse date 2026/12/26), exact VARCHAR copy: one row per designation-component observation (47,979 rows, 64 source columns), all statuses kept (Designated / Proposed For Withdrawal / Withdrawn). A designation (HPSA ID) can span many component places (county, county subdivision, tract, facility); the component key is source_row (this snapshot only). Blanks '' are source blanks, never zero. Facility rows carry street address and coordinates — facility attributes shipped as published; keep them out of aggregate examples. Geography columns are native HRSA fields; 'Common State County FIPS Code' is the county join key where it is a valid 5-digit code.

Rows: 47,979

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| HPSA Name | VARCHAR | 0.0% | 1ST CHOICE HEALTHCARE, INC. |  |
| HPSA ID | VARCHAR | 0.0% | 106999060T | HPSA designation identifier; joins designation.hpsa_id; NOT unique per row (component grain) |
| Designation Type | VARCHAR | 0.0% | Alaskan Native Tribal Population |  |
| HPSA Discipline Class | VARCHAR | 0.0% | Dental Health |  |
| HPSA Score | VARCHAR | 0.0% | 0 |  |
| Primary State Abbreviation | VARCHAR | 0.0% | AK |  |
| HPSA Status | VARCHAR | 0.0% | Designated |  |
| HPSA Designation Date | VARCHAR | 0.0% | 01/01/1984 |  |
| HPSA Designation Last Update Date | VARCHAR | 0.0% | 01/02/2008 |  |
| Metropolitan Indicator | VARCHAR | 0.0% | Frontier |  |
| HPSA Geography Identification Number | VARCHAR | 0.0% | 01001 |  |
| HPSA Degree of Shortage | VARCHAR | 0.0% |  |  |
| Withdrawn Date | VARCHAR | 0.0% |  |  |
| HPSA FTE | VARCHAR | 0.0% |  |  |
| HPSA Designation Population | VARCHAR | 0.0% |  |  |
| % of Population Below 100% Poverty | VARCHAR | 0.0% |  |  |
| HPSA Formal Ratio | VARCHAR | 0.0% |  |  |
| HPSA Population Type | VARCHAR | 0.0% |  |  |
| Rural Status | VARCHAR | 0.0% |  |  |
| Longitude | VARCHAR | 0.0% |  |  |
| Latitude | VARCHAR | 0.0% |  |  |
| BHCMIS Organization Identification Number | VARCHAR | 0.0% |  |  |
| Break in Designation | VARCHAR | 0.0% | N |  |
| Common County Name | VARCHAR | 0.0% |  |  |
| Common Postal Code | VARCHAR | 0.0% |  |  |
| Common Region Name | VARCHAR | 0.0% | Not Determined |  |
| Common State Abbreviation | VARCHAR | 0.0% | AK |  |
| Common State County FIPS Code | VARCHAR | 0.0% | 01001 | 5-digit state+county FIPS where valid; 'XXXXX' is an HRSA sentinel and blanks occur on some facility rows; county_presence keeps only valid 5-digit codes |
| Common State FIPS Code | VARCHAR | 0.0% | 01 |  |
| Common State Name | VARCHAR | 0.0% | Alabama |  |
| County Equivalent Name | VARCHAR | 0.0% |  |  |
| County or County Equivalent Federal Information Processing Standard Code | VARCHAR | 0.0% |  |  |
| Discipline Class Number | VARCHAR | 0.0% | 6 |  |
| HPSA Address | VARCHAR | 0.0% |  |  |
| HPSA City | VARCHAR | 0.0% |  |  |
| HPSA Component Name | VARCHAR | 0.0% | 1 |  |
| HPSA Component Source Identification Number | VARCHAR | 0.0% |  |  |
| HPSA Component State Abbreviation | VARCHAR | 0.0% |  |  |
| HPSA Component Type Code | VARCHAR | 0.0% | CSD |  |
| HPSA Component Type Description | VARCHAR | 0.0% | Census Tract |  |
| HPSA Designation Population Type Description | VARCHAR | 0.0% | Correctional Facility |  |
| HPSA Estimated Served Population | VARCHAR | 0.0% |  |  |
| HPSA Estimated Underserved Population | VARCHAR | 0.0% |  |  |
| HPSA Metropolitan Indicator Code | VARCHAR | 0.0% | 0 |  |
| HPSA Population Type Code | VARCHAR | 0.0% |  |  |
| HPSA Postal Code | VARCHAR | 0.0% |  |  |
| HPSA Provider Ratio Goal | VARCHAR | 0.0% |  |  |
| HPSA Resident Civilian Population | VARCHAR | 0.0% |  |  |
| HPSA Shortage | VARCHAR | 0.0% |  |  |
| HPSA Status Code | VARCHAR | 0.0% | D |  |
| HPSA Type Code | VARCHAR | 0.0% | AK NA |  |
| HPSA Withdrawn Date String | VARCHAR | 0.0% |  |  |
| Primary State FIPS Code | VARCHAR | 0.0% | 01 |  |
| Primary State Name | VARCHAR | 0.0% | Alabama |  |
| Provider Type | VARCHAR | 0.0% |  |  |
| Rural Status Code | VARCHAR | 0.0% |  |  |
| State Abbreviation | VARCHAR | 0.0% | AK |  |
| State and County Federal Information Processing Standard Code | VARCHAR | 0.0% | 01001 |  |
| State FIPS Code | VARCHAR | 0.0% | 01 |  |
| State Name | VARCHAR | 0.0% | Alabama |  |
| U.S. - Mexico Border 100 Kilometer Indicator | VARCHAR | 0.0% |  |  |
| U.S. - Mexico Border County Indicator | VARCHAR | 0.0% | N |  |
| Data Warehouse Record Create Date | VARCHAR | 0.0% | 12/26/2026 |  |
| Data Warehouse Record Create Date Text | VARCHAR | 0.0% | 2026/12/26 |  |
| discipline | VARCHAR | 0.0% | dental health | primary care / dental health / mental health; joins across all tables |
| source_file | VARCHAR | 0.0% | BCD_HPSA_FCT_DET_DH.csv | pinned source file name; joins sources.file |
| source_row | BIGINT | 0.0% | 1 | 1-based data-row number in the pinned source file: the stable source-row key for THIS snapshot only (HRSA regenerates files daily; do not join source_row across snapshots) |

## components_mh

HRSA HPSA detail extract, Mental Health (BCD_HPSA_FCT_DET_MH.csv, warehouse date 2026/12/26), exact VARCHAR copy: one row per designation-component observation (42,689 rows, 64 source columns), all statuses kept (Designated / Proposed For Withdrawal / Withdrawn). A designation (HPSA ID) can span many component places (county, county subdivision, tract, facility); the component key is source_row (this snapshot only). Blanks '' are source blanks, never zero. Facility rows carry street address and coordinates — facility attributes shipped as published; keep them out of aggregate examples. Geography columns are native HRSA fields; 'Common State County FIPS Code' is the county join key where it is a valid 5-digit code.

Rows: 42,689

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| HPSA Name | VARCHAR | 0.0% | 189537 LI - MHCA 83 (Clinton Warren) |  |
| HPSA ID | VARCHAR | 0.0% | 7011030412 | HPSA designation identifier; joins designation.hpsa_id; NOT unique per row (component grain) |
| Designation Type | VARCHAR | 0.0% | Alaskan Native Tribal Population |  |
| HPSA Discipline Class | VARCHAR | 0.0% | Mental Health |  |
| HPSA Score | VARCHAR | 0.0% | 0 |  |
| Primary State Abbreviation | VARCHAR | 0.0% | AK |  |
| HPSA Status | VARCHAR | 0.0% | Designated |  |
| HPSA Designation Date | VARCHAR | 0.0% | 01/01/1970 |  |
| HPSA Designation Last Update Date | VARCHAR | 0.0% | 01/02/2024 |  |
| Metropolitan Indicator | VARCHAR | 0.0% | Frontier |  |
| HPSA Geography Identification Number | VARCHAR | 0.0% | 01001 |  |
| HPSA Degree of Shortage | VARCHAR | 0.0% |  |  |
| Withdrawn Date | VARCHAR | 0.0% |  |  |
| HPSA FTE | VARCHAR | 0.0% |  |  |
| HPSA Designation Population | VARCHAR | 0.0% |  |  |
| % of Population Below 100% Poverty | VARCHAR | 0.0% |  |  |
| HPSA Formal Ratio | VARCHAR | 0.0% |  |  |
| HPSA Population Type | VARCHAR | 0.0% |  |  |
| Rural Status | VARCHAR | 0.0% |  |  |
| Longitude | VARCHAR | 0.0% |  |  |
| Latitude | VARCHAR | 0.0% |  |  |
| BHCMIS Organization Identification Number | VARCHAR | 0.0% |  |  |
| Break in Designation | VARCHAR | 0.0% | N |  |
| Common County Name | VARCHAR | 0.0% |  |  |
| Common Postal Code | VARCHAR | 0.0% |  |  |
| Common Region Name | VARCHAR | 0.0% | Not Determined |  |
| Common State Abbreviation | VARCHAR | 0.0% | AK |  |
| Common State County FIPS Code | VARCHAR | 0.0% | 01001 | 5-digit state+county FIPS where valid; 'XXXXX' is an HRSA sentinel and blanks occur on some facility rows; county_presence keeps only valid 5-digit codes |
| Common State FIPS Code | VARCHAR | 0.0% | 01 |  |
| Common State Name | VARCHAR | 0.0% | Alabama |  |
| County Equivalent Name | VARCHAR | 0.0% |  |  |
| County or County Equivalent Federal Information Processing Standard Code | VARCHAR | 0.0% |  |  |
| Discipline Class Number | VARCHAR | 0.0% | 7 |  |
| HPSA Address | VARCHAR | 0.0% |  |  |
| HPSA City | VARCHAR | 0.0% |  |  |
| HPSA Component Name | VARCHAR | 0.0% | 1 |  |
| HPSA Component Source Identification Number | VARCHAR | 0.0% |  |  |
| HPSA Component State Abbreviation | VARCHAR | 0.0% |  |  |
| HPSA Component Type Code | VARCHAR | 0.0% | CSD |  |
| HPSA Component Type Description | VARCHAR | 0.0% | Census Tract |  |
| HPSA Designation Population Type Description | VARCHAR | 0.0% | Correctional Facility |  |
| HPSA Estimated Served Population | VARCHAR | 0.0% |  |  |
| HPSA Estimated Underserved Population | VARCHAR | 0.0% |  |  |
| HPSA Metropolitan Indicator Code | VARCHAR | 0.0% | 0 |  |
| HPSA Population Type Code | VARCHAR | 0.0% |  |  |
| HPSA Postal Code | VARCHAR | 0.0% |  |  |
| HPSA Provider Ratio Goal | VARCHAR | 0.0% |  |  |
| HPSA Resident Civilian Population | VARCHAR | 0.0% |  |  |
| HPSA Shortage | VARCHAR | 0.0% |  |  |
| HPSA Status Code | VARCHAR | 0.0% | D |  |
| HPSA Type Code | VARCHAR | 0.0% | AK NA |  |
| HPSA Withdrawn Date String | VARCHAR | 0.0% |  |  |
| Primary State FIPS Code | VARCHAR | 0.0% | 01 |  |
| Primary State Name | VARCHAR | 0.0% | Alabama |  |
| Provider Type | VARCHAR | 0.0% |  |  |
| Rural Status Code | VARCHAR | 0.0% |  |  |
| State Abbreviation | VARCHAR | 0.0% | AK |  |
| State and County Federal Information Processing Standard Code | VARCHAR | 0.0% | 01001 |  |
| State FIPS Code | VARCHAR | 0.0% | 01 |  |
| State Name | VARCHAR | 0.0% | Alabama |  |
| U.S. - Mexico Border 100 Kilometer Indicator | VARCHAR | 0.0% |  |  |
| U.S. - Mexico Border County Indicator | VARCHAR | 0.0% | N |  |
| Data Warehouse Record Create Date | VARCHAR | 0.0% | 12/26/2026 |  |
| Data Warehouse Record Create Date Text | VARCHAR | 0.0% | 2026/12/26 |  |
| discipline | VARCHAR | 0.0% | mental health | primary care / dental health / mental health; joins across all tables |
| source_file | VARCHAR | 0.0% | BCD_HPSA_FCT_DET_MH.csv | pinned source file name; joins sources.file |
| source_row | BIGINT | 0.0% | 1 | 1-based data-row number in the pinned source file: the stable source-row key for THIS snapshot only (HRSA regenerates files daily; do not join source_row across snapshots) |

## components_pc

HRSA HPSA detail extract, Primary Care (BCD_HPSA_FCT_DET_PC.csv, warehouse date 2026/12/26), exact VARCHAR copy: one row per designation-component observation (81,289 rows, 65 source columns), all statuses kept (Designated / Proposed For Withdrawal / Withdrawn). A designation (HPSA ID) can span many component places (county, county subdivision, tract, facility); the component key is source_row (this snapshot only). Blanks '' are source blanks, never zero. Facility rows carry street address and coordinates — facility attributes shipped as published; keep them out of aggregate examples. Geography columns are native HRSA fields; 'Common State County FIPS Code' is the county join key where it is a valid 5-digit code.

Rows: 81,289

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| HPSA Name | VARCHAR | 0.0% | 1ST CHOICE HEALTHCARE, INC. |  |
| HPSA ID | VARCHAR | 0.0% | 101001 | HPSA designation identifier; joins designation.hpsa_id; NOT unique per row (component grain) |
| Designation Type | VARCHAR | 0.0% | Alaskan Native Tribal Population |  |
| HPSA Discipline Class | VARCHAR | 0.0% | Primary Care |  |
| HPSA Score | VARCHAR | 0.0% | 0 |  |
| PC MCTA Score | VARCHAR | 0.0% |  0 |  |
| Primary State Abbreviation | VARCHAR | 0.0% | AK |  |
| HPSA Status | VARCHAR | 0.0% | Designated |  |
| HPSA Designation Date | VARCHAR | 0.0% | 01/01/1970 |  |
| HPSA Designation Last Update Date | VARCHAR | 0.0% | 01/01/1984 |  |
| Metropolitan Indicator | VARCHAR | 0.0% | Frontier |  |
| HPSA Geography Identification Number | VARCHAR | 0.0% | 01001 |  |
| HPSA Degree of Shortage | VARCHAR | 0.0% |  |  |
| Withdrawn Date | VARCHAR | 0.0% |  |  |
| HPSA FTE | VARCHAR | 0.0% |  |  |
| HPSA Designation Population | VARCHAR | 0.0% |  |  |
| % of Population Below 100% Poverty | VARCHAR | 0.0% |  |  |
| HPSA Formal Ratio | VARCHAR | 0.0% |  |  |
| HPSA Population Type | VARCHAR | 0.0% |  |  |
| Rural Status | VARCHAR | 0.0% |  |  |
| Longitude | VARCHAR | 0.0% |  |  |
| Latitude | VARCHAR | 0.0% |  |  |
| BHCMIS Organization Identification Number | VARCHAR | 0.0% |  |  |
| Break in Designation | VARCHAR | 0.0% | N |  |
| Common County Name | VARCHAR | 0.0% |  |  |
| Common Postal Code | VARCHAR | 0.0% |  |  |
| Common Region Name | VARCHAR | 0.0% | Not Determined |  |
| Common State Abbreviation | VARCHAR | 0.0% | AK |  |
| Common State County FIPS Code | VARCHAR | 0.0% | 01001 | 5-digit state+county FIPS where valid; 'XXXXX' is an HRSA sentinel and blanks occur on some facility rows; county_presence keeps only valid 5-digit codes |
| Common State FIPS Code | VARCHAR | 0.0% | 01 |  |
| Common State Name | VARCHAR | 0.0% | Alabama |  |
| County Equivalent Name | VARCHAR | 0.0% |  |  |
| County or County Equivalent Federal Information Processing Standard Code | VARCHAR | 0.0% |  |  |
| Discipline Class Number | VARCHAR | 0.0% | 1 |  |
| HPSA Address | VARCHAR | 0.0% |  |  |
| HPSA City | VARCHAR | 0.0% |  |  |
| HPSA Component Name | VARCHAR | 0.0% | 07 |  |
| HPSA Component Source Identification Number | VARCHAR | 0.0% |  |  |
| HPSA Component State Abbreviation | VARCHAR | 0.0% |  |  |
| HPSA Component Type Code | VARCHAR | 0.0% | CSD |  |
| HPSA Component Type Description | VARCHAR | 0.0% | Census Tract |  |
| HPSA Designation Population Type Description | VARCHAR | 0.0% | Correctional Facility |  |
| HPSA Estimated Served Population | VARCHAR | 0.0% |  |  |
| HPSA Estimated Underserved Population | VARCHAR | 0.0% |  |  |
| HPSA Metropolitan Indicator Code | VARCHAR | 0.0% | 0 |  |
| HPSA Population Type Code | VARCHAR | 0.0% |  |  |
| HPSA Postal Code | VARCHAR | 0.0% |  |  |
| HPSA Provider Ratio Goal | VARCHAR | 0.0% |  |  |
| HPSA Resident Civilian Population | VARCHAR | 0.0% |  |  |
| HPSA Shortage | VARCHAR | 0.0% |  |  |
| HPSA Status Code | VARCHAR | 0.0% | D |  |
| HPSA Type Code | VARCHAR | 0.0% | AK NA |  |
| HPSA Withdrawn Date String | VARCHAR | 0.0% |  |  |
| Primary State FIPS Code | VARCHAR | 0.0% | 01 |  |
| Primary State Name | VARCHAR | 0.0% | Alabama |  |
| Provider Type | VARCHAR | 0.0% |  |  |
| Rural Status Code | VARCHAR | 0.0% |  |  |
| State Abbreviation | VARCHAR | 0.0% | AK |  |
| State and County Federal Information Processing Standard Code | VARCHAR | 0.0% | 01001 |  |
| State FIPS Code | VARCHAR | 0.0% | 01 |  |
| State Name | VARCHAR | 0.0% | Alabama |  |
| U.S. - Mexico Border 100 Kilometer Indicator | VARCHAR | 0.0% |  |  |
| U.S. - Mexico Border County Indicator | VARCHAR | 0.0% | N |  |
| Data Warehouse Record Create Date | VARCHAR | 0.0% | 12/26/2026 |  |
| Data Warehouse Record Create Date Text | VARCHAR | 0.0% | 2026/12/26 |  |
| discipline | VARCHAR | 0.0% | primary care | primary care / dental health / mental health; joins across all tables |
| source_file | VARCHAR | 0.0% | BCD_HPSA_FCT_DET_PC.csv | pinned source file name; joins sources.file |
| source_row | BIGINT | 0.0% | 1 | 1-based data-row number in the pinned source file: the stable source-row key for THIS snapshot only (HRSA regenerates files daily; do not join source_row across snapshots) |

## county_presence

One row per discipline x 5-digit county code over DESIGNATED rows only: component and HPSA-ID counts by designation category, any_covered_component (true by construction), full_county_single_geo (county verified fully covered by a Designated geographic single-county SCTY component), in_multi_county_geo (county appears in a Designated geographic HPSA spanning more than one county — never count its population more than once across counties), and in_acs_county_universe (membership in the pinned live census-acs5 county universe; false for the island areas AS, FM, GU, MH, MP, PW and VI, which have no ACS 5-year county rows; Connecticut's designated components use the planning-region codes 09110-09190 and match). Presence means a component of a current designation touches the county; it never means every county resident is covered. Blank, 'XXXXX'-sentinel and non-5-digit county codes are excluded (counts in the build evidence).

Rows: 8,861

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| discipline | VARCHAR | 0.0% | dental health | primary care / dental health / mental health; joins across all tables |
| county_geoid | VARCHAR | 0.0% | 01001 | 5-digit state+county FIPS (TEXT, leading zeros) from 'Common State County FIPS Code'; joins census-acs5 geographies.county_geoid (sumlevel 50), CDC PLACES county FIPS, cms-medicare-geography county codes |
| county_name | VARCHAR | 0.0% | Abbeville County, SC |  |
| state_abbr | VARCHAR | 0.0% | AK |  |
| any_covered_component | BOOLEAN | 0.0% | true |  |
| n_designated_components | BIGINT | 0.0% | 1 |  |
| n_designated_ids | BIGINT | 0.0% | 1 |  |
| n_geographic_ids | BIGINT | 0.0% | 0 |  |
| n_population_ids | BIGINT | 0.0% | 0 |  |
| n_facility_ids | BIGINT | 0.0% | 0 |  |
| full_county_single_geo | BOOLEAN | 0.0% | false |  |
| in_multi_county_geo | BOOLEAN | 0.0% | false |  |
| in_acs_county_universe | BOOLEAN | 0.0% | false |  |

## designation

One row per discipline x HPSA ID x distinct designation-level attribute tuple (snapshot grain: one dated warehouse extract). All designation-level source columns verbatim (VARCHAR), plus designation_category (geographic/population/facility), n_component_rows, attribute_variant and attribute_conflict. Exactly two withdrawn IDs (PC 12099920F8, DH 620153) carry two conflicting tuples each — attribute_conflict=true, detailed in attribute_conflicts; every other (discipline, hpsa_id) has exactly one row. Statuses Designated, Proposed For Withdrawal and Withdrawn are ALL kept: filter on "HPSA Status" for current designations. A current snapshot cannot establish historical shortage status. Facility street addresses and coordinates are kept out of this table (see the component tables).

Rows: 43,259

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| discipline | VARCHAR | 0.0% | dental health | primary care / dental health / mental health; joins across all tables |
| hpsa_id | VARCHAR | 0.0% | 101001 | HPSA designation identifier; joins components_*."HPSA ID", designation, attribute_conflicts; one ID can span many component places |
| designation_category | VARCHAR | 0.0% | facility | geographic / population / facility per the HRSA designation-type taxonomy (designation_types) |
| HPSA Name | VARCHAR | 0.0% | 189537 LI - MHCA 83 (Clinton Warren) |  |
| Designation Type | VARCHAR | 0.0% | Alaskan Native Tribal Population |  |
| HPSA Type Code | VARCHAR | 0.0% | AK NA |  |
| HPSA Discipline Class | VARCHAR | 0.0% | Dental Health |  |
| Discipline Class Number | VARCHAR | 0.0% | 1 |  |
| HPSA Score | VARCHAR | 0.0% | 0 |  |
| PC MCTA Score | VARCHAR | 58.3% |  0 |  |
| HPSA Status | VARCHAR | 0.0% | Designated |  |
| HPSA Status Code | VARCHAR | 0.0% | D |  |
| HPSA Designation Date | VARCHAR | 0.0% | 01/01/1970 |  |
| HPSA Designation Last Update Date | VARCHAR | 0.0% | 01/01/1984 |  |
| Withdrawn Date | VARCHAR | 0.0% |  |  |
| HPSA Withdrawn Date String | VARCHAR | 0.0% |  |  |
| Break in Designation | VARCHAR | 0.0% | N |  |
| HPSA Degree of Shortage | VARCHAR | 0.0% |  |  |
| HPSA FTE | VARCHAR | 0.0% |  |  |
| HPSA Shortage | VARCHAR | 0.0% |  |  |
| HPSA Designation Population | VARCHAR | 0.0% |  |  |
| HPSA Designation Population Type Description | VARCHAR | 0.0% | Correctional Facility |  |
| HPSA Population Type | VARCHAR | 0.0% |  |  |
| HPSA Population Type Code | VARCHAR | 0.0% |  |  |
| % of Population Below 100% Poverty | VARCHAR | 0.0% |  |  |
| HPSA Formal Ratio | VARCHAR | 0.0% |  |  |
| HPSA Provider Ratio Goal | VARCHAR | 0.0% |  |  |
| HPSA Estimated Served Population | VARCHAR | 0.0% |  |  |
| HPSA Estimated Underserved Population | VARCHAR | 0.0% |  |  |
| HPSA Resident Civilian Population | VARCHAR | 0.0% |  |  |
| Metropolitan Indicator | VARCHAR | 0.0% | Frontier |  |
| HPSA Metropolitan Indicator Code | VARCHAR | 0.0% | 0 |  |
| Provider Type | VARCHAR | 0.0% |  |  |
| Primary State Abbreviation | VARCHAR | 0.0% | AK |  |
| Primary State FIPS Code | VARCHAR | 0.0% | 01 |  |
| Primary State Name | VARCHAR | 0.0% | Alabama |  |
| n_component_rows | BIGINT | 0.0% | 1 |  |
| attribute_variant | BIGINT | 0.0% | 1 |  |
| attribute_conflict | BOOLEAN | 0.0% | false |  |

## designation_types

HPSA designation-type taxonomy: every Designation Type name observed in the extracts with its HPSA Type Code(s), its category (geographic / population / facility — kept distinct per the HRSA Manual for Policies and Procedures) and per-discipline row counts in this snapshot.

Rows: 15

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| designation_type | VARCHAR | 0.0% | Alaskan Native Tribal Population |  |
| hpsa_type_code | VARCHAR | 0.0% | AK NA |  |
| category | VARCHAR | 0.0% | facility |  |
| pc_rows | BIGINT | 0.0% | 0 |  |
| dh_rows | BIGINT | 0.0% | 0 |  |
| mh_rows | BIGINT | 0.0% | 1026 |  |

## source_dictionary

HRSA HPSA Data Mart metadata workbook (HPSA_DATAMART_METADATA.XLSX), main sheet verbatim: attribute name, physical column, user-friendly names, definition, data restriction, organization, update frequency, data type, business rule, transformation, valid values, definition update date. Covers the data-mart attribute inventory; match to extract headers by name where applicable.

Rows: 100

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| Attribute Name | VARCHAR | 0.0% | Alternate Contact Email |  |
| Physical Column Name | VARCHAR | 0.0% | ALT_CONTACT_EMAIL |  |
| User Friendly Names | VARCHAR | 0.0% | Alternate Contact Email |  |
| Definition | VARCHAR | 0.0% | This attribute represents the 10 digit telephone number of the primary contac... |  |
| Data Restriction | VARCHAR | 0.0% | Public |  |
| Organization | VARCHAR | 0.0% | HRSA Data Warehouse |  |
| Update Frequency | VARCHAR | 0.0% | As Required |  |
| Data Type | VARCHAR | 0.0% | char(1) |  |
| Business Rule / Format | VARCHAR | 0.0% | (1) For further information about Health Professional Shortage Areas (HPSA) r... |  |
| HDW Transformation | VARCHAR | 0.0% | (1) Add 1 to the Dental Care Health Professional Shortage Area (HPSA) with Na... |  |
| Valid Values | VARCHAR | 0.0% | Expected values are 2, 4, 5, 10, 11, or 12 character numeric text strings wit... |  |
| Definition Update Date | VARCHAR | 0.0% | 2016/01/04 |  |

## sources

One row per pinned input: the three HPSA detail extracts (URL, sha256, bytes, HTTP Last-Modified, retrieval instant, rows, data columns, warehouse date, semantic fingerprint excluding the two warehouse load-date columns, excluded-county-code counts), the metadata workbook, and the pinned census-acs5 linkage reference used for in_acs_county_universe. HRSA regenerates the extracts daily: compare snapshots by semantic fingerprint, keep the raw sha256 as the byte identity.

Rows: 5

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| role | VARCHAR | 0.0% | hpsa_extract |  |
| discipline | VARCHAR | 40.0% | dental health | primary care / dental health / mental health; joins across all tables |
| file | VARCHAR | 0.0% | BCD_HPSA_FCT_DET_DH.csv |  |
| url | VARCHAR | 0.0% | https://data.hrsa.gov/DataDownload/DD_Files/BCD_HPSA_FCT_DET_DH.csv |  |
| landing | VARCHAR | 20.0% | https://data.hrsa.gov/data/download |  |
| sha256 | VARCHAR | 0.0% | 0a47827e0a46d16dea40bd9dd2a9a0354d853db3273c76d3df99c456f35e3b21 |  |
| bytes | BIGINT | 0.0% | 256126976 |  |
| last_modified | VARCHAR | 20.0% | Sat, 26 Dec 2026 12:09:47 GMT |  |
| retrieved_utc | VARCHAR | 20.0% | Sat, 26 Dec 2026 19:44:38 GMT |  |
| rows | BIGINT | 40.0% | 42689 |  |
| data_columns | INTEGER | 40.0% | 64 |  |
| warehouse_date | VARCHAR | 40.0% | 2026/12/26 | warehouse load date stamped by HRSA's daily regeneration; a change here ALONE is not a data change (see sources.semantic_fingerprint) |
| semantic_fingerprint | VARCHAR | 40.0% | 6c5af55dab96f86bb62970eed122f88af7f4c17313cbb2ceaef0dd051ce7ee08 |  |
| semantic_fingerprint_excludes | VARCHAR | 40.0% | Data Warehouse Record Create Date; Data Warehouse Record Create Date Text |  |
| note | VARCHAR | 0.0% | HPSA Data Mart metadata; loaded verbatim as source_dictionary |  |
