-- County shortage-designation presence x ACS county population & poverty
--
-- Joins this snapshot's county_presence (Designated HPSA components only) to
-- the pinned census-acs5 county profile (ACS 2020-2024 5-year) on the 5-digit
-- county FIPS. Both artifacts are attached at immutable revisions.
--
-- Read the numbers for what they are:
--   * presence = SOME component of a current designation touches the county.
--     Only full_county_single_geo (a Designated geographic single-county SCTY
--     component) verifies whole-county coverage; population HPSAs cover
--     defined groups and facility HPSAs cover one facility.
--   * a county inside a multi-county geographic HPSA shares that
--     designation's population with its sibling counties - never count a
--     designation's population once per county (in_multi_county_geo).
--   * "population of counties with presence" is the ACS population of those
--     counties, NOT a covered or underserved population.
--   * a current snapshot cannot establish historical shortage status.
--   * exclusions: county codes that are blank, 'XXXXX' or non-5-digit never
--     enter county_presence (see sources.note); counties outside the ACS
--     5-year county universe (island areas AS, FM, GU, MH, MP, PW, VI) are
--     kept in county_presence with in_acs_county_universe = false and are
--     excluded, with counts shown, from the profile comparison below.

INSTALL httpfs;
LOAD httpfs;
ATTACH 'https://huggingface.co/datasets/Nason/hrsa-hpsa-database/resolve/924a12d469889bf4d7853e421f2d1591e49824e2/hrsa_hpsa.duckdb' AS hpsa (READ_ONLY);
ATTACH 'https://huggingface.co/datasets/Nason/census-acs5-database/resolve/51ada103fd8ea080c18f02868df1f1b33d3f9f7c/census_acs5.duckdb' AS acs (READ_ONLY);

-- 1. Reconciliation: designated county presence vs the ACS county universe.
WITH acs_counties AS (
  SELECT DISTINCT county_geoid FROM acs.geographies WHERE sumlevel::int = 50
)
SELECT cp.discipline,
       COUNT(*)                                                   AS counties_with_presence,
       COUNT(*) FILTER (WHERE cp.n_geographic_ids > 0)            AS counties_geographic,
       COUNT(*) FILTER (WHERE cp.full_county_single_geo)          AS counties_full_county_verified,
       COUNT(*) FILTER (WHERE cp.in_multi_county_geo)             AS counties_in_multi_county_geo,
       COUNT(*) FILTER (WHERE cp.in_acs_county_universe)          AS in_acs_universe,
       COUNT(*) FILTER (WHERE NOT cp.in_acs_county_universe)      AS excluded_not_in_acs,
       COUNT(*) FILTER (WHERE a.county_geoid IS NOT NULL
                        AND NOT cp.in_acs_county_universe)        AS flag_vs_join_disagreements  -- must be 0
FROM hpsa.county_presence cp
LEFT JOIN acs_counties a USING (county_geoid)
GROUP BY 1
ORDER BY 1;

-- 2. Excluded (non-ACS) counties, by state/territory prefix: the reconciled
--    exclusions of query 3.
SELECT cp.discipline, left(cp.county_geoid, 2) AS state_fips_prefix,
       min(cp.state_abbr) AS state_abbr, COUNT(*) AS excluded_counties
FROM hpsa.county_presence cp
WHERE NOT cp.in_acs_county_universe
GROUP BY 1, 2
ORDER BY 1, 2;

-- 3. ACS county poverty and population by primary-care presence class.
--    Unweighted county means AND population-weighted means, shown together;
--    the three classes partition the ACS county universe.
WITH profile AS (
  SELECT state_fips || county_fips AS county_geoid, population, poverty_rate_pct, uninsured_pct
  FROM acs.v_county_profile
),
pc AS (
  SELECT * FROM hpsa.county_presence WHERE discipline = 'primary care' AND in_acs_county_universe
),
classed AS (
  SELECT p.*,
         CASE WHEN pc.full_county_single_geo THEN '1. full-county geographic (verified)'
              WHEN pc.n_geographic_ids > 0   THEN '2. partial/multi-county geographic'
              WHEN pc.county_geoid IS NOT NULL THEN '3. population/facility components only'
              ELSE '4. no designated component' END AS presence_class
  FROM profile p
  LEFT JOIN pc ON pc.county_geoid = p.county_geoid
)
SELECT presence_class,
       COUNT(*)                                        AS counties,
       SUM(population)::BIGINT                         AS population_of_counties,  -- NOT a covered population
       ROUND(AVG(poverty_rate_pct), 2)                 AS mean_county_poverty_pct,
       ROUND(SUM(poverty_rate_pct * population) / SUM(population), 2)
                                                       AS popweighted_poverty_pct,
       ROUND(AVG(uninsured_pct), 2)                    AS mean_county_uninsured_pct,
       COUNT(*) FILTER (WHERE poverty_rate_pct IS NULL) AS counties_missing_poverty
FROM classed
GROUP BY 1
ORDER BY 1;
