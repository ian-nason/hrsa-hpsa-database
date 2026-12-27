# Examples

`county-shortage-acs.sql` — county shortage-designation presence joined to the
ACS county population and poverty profile (pinned live `census-acs5`
revision). Three statements:

1. **Reconciliation** of every `county_presence` row per discipline against
   the ACS county universe (the `in_acs_county_universe` flag must agree with
   a fresh join — the disagreement column must be 0).
2. **Exclusions**, reconciled: the counties kept out of the profile
   comparison because the ACS 5-year county universe does not carry them —
   the island areas AS, FM, GU, MH, MP, PW and VI. Connecticut's designated
   components use the planning-region codes that ACS 2020-2024 also uses, so
   they match.
3. **Poverty/population by presence class** for primary care: verified
   full-county geographic vs partial/multi-county geographic vs
   population/facility-only vs no designated component, with unweighted and
   population-weighted county poverty side by side.

Replayed outputs are under `expected-results/` with the exact ATTACH
revisions inside the SQL.

**Never** read these joins as covered populations: county presence means some
component of a current designation touches the county; only the
`full_county_single_geo` flag verifies whole-county geographic coverage; a
multi-county designation's population is shared across its counties; and a
current snapshot says nothing about historical shortage status. Facility
street addresses and coordinates are facility attributes in the component
tables and are not used in any example.
