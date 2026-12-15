# Autonomous historical housing and residential development

`municipal-framework housing` analyses historical residential construction, Census 2021
housing and building stock, households, building age and construction characteristics,
technical infrastructure and heating, integrated official 2011 census housing data,
official 2025 BVZ completed-dwelling data, historical census observations, and municipal
peer comparisons. It keeps buildings, dwellings, households and residents distinct and
reports coverage and limitations explicitly.

## Execution

Run from a separate municipality workspace. The workflow first invokes the autonomous
demography workflow for population, migration and MOS completed-dwelling indicators,
then acquires official Census 2021 open-data CSV datasets, the official SLDB 2011
houses/dwellings and households archives, the official RSO06 historical census series
from `data.csu.gov.cz`, and the official ČSÚ BVZ table 14 municipal completed-dwelling
workbook for 1997–2025 (with 2010–2025 verified against the catalogue). Sources are
pinned in a content-addressed cache; use `--offline` for verified replay, `--refresh`
for new vintages, `--peers auto|none|list` with optional `--peer-min/--peer-max`, and
repeatable `--period START-END`. No manually prepared files are required.
`--from`/`--through` define complete calendar years.

## Method and safeguards

- Population and migration data are reused from the validated autonomous demography
  workflow; the dependency checkpoint state, validation status, municipality identity and
  source hashes are checked and the rebuilt focus panel is reconciled with demographic
  annual output. Conflicting validated demographic fields are isolated by dependency
  chain: population mismatch rejects population/change/growth/exposure/intensity, exposure
  mismatch rejects exposure/intensity/migration-per-1,000, completion mismatch rejects
  completion/intensity, and migration mismatch rejects migration fields. Affected fields
  are cleared in rows, periods, associations, peers and evidence, never mixed across
  panels and never restored from a quarantined rebuilt value; independent valid fields
  remain available with explicit per-metric statuses. MOS completed dwellings are split
  into family houses, apartment buildings and residual other when components reconcile;
  rejected observations clear affected numeric fields and keep unaffected independent
  fields. Intensity per 1,000 uses the published mid-year population exposure (positive
  denominators only).
- Annual rows carry separate statuses for completion, intensity, population and
  migration. Rejected observations are excluded from benchmarks, period sums,
  associations, evidence values and report values. Period summaries use the validated
  opening year, propagate rejected/unavailable/territorial-break/method-break states and
  never produce a cross-break cumulative total. Construction-migration associations are
  parameterized to the requested range, include observed zeros, exclude method/territory
  breaks, record exact paired years and remain descriptive, not causal.
- The 2025 BVZ/RÚIAN-based series is kept separately with a methodology break and is
  never merged into pre-2025 MOS totals. Historical overlap against MOS is checked and
  discrepancies are disclosed as limitations.
- Census 2021 parsers use official indicator, category, hierarchy, building-type, period
  and age-band codes; validate finite nonnegative values, integral counts, duplicates and
  conflicting duplicates, occupancy relations, building-type and household hierarchy
  totals, age-period completeness and denominators; and reconcile characteristics
  against independent occupied-building/occupied-dwelling totals. Explicit unknown,
  suppressed/unavailable and observed zero states remain distinct. Officially
  non-exhaustive wall-material and dwelling-count categories are marked limited, not
  rejected. All census rows use a canonical schema with source record, date, geography,
  unit, category, denominator, status and rejection reason so mixed mean/count exports
  preserve every column.
- The existing `housing_quality.census_houses_2011` parser is retained and strengthened
  for the official `SLDB_DOMYBYTY.CSV` archive: required headers, documented 2011 row
  codes, count parsing, duplicate-municipality quarantine, supported house/dwelling type
  additive identities, nonnegative category <= occupied-dwelling denominator and
  exclusive-category sums <= denominator (non-exhaustive categories need not equal the
  total), age-band/occupied-stock validation and row-level rejection isolation. Official
  `SLDB_DOMACNOSTI.CSV` household counts are parsed with duplicate-municipality
  quarantine and documented hierarchy validation; hierarchy rejection remains rejected
  (never downgraded to unavailable) and rejected observations cannot yield calculated
  historical changes. The 2011 territorial structure is original census territory and
  is not silently harmonized; detailed original-territory 2011↔2021 comparisons are
  explicitly labelled `limited_interpretation_original_2011_territory_not_harmonized`,
  not like-for-like, and missing/rejected components are not treated as zero.
- Official RSO06 historical counts validate integral values, reference-date codes and
  territorial validity. Census 2001 registered residence is not silently compared with
  2011/2021 usual residence; 2011→2021 population and house counts and detailed
  age-band/tenure/household-composition comparisons are calculated only with explicit
  compatibility and limited-interpretation notices. Missing or rejected age-category
  components make a harmonized band unavailable/rejected (never zero) after checking
  presence, accepted status, values and compatible positive denominators per component;
  other bands, municipalities and families remain available. RSO06 is a current-territory
  harmonized series.
- Peer selection honors explicit `--peer-min/--peer-max` or uses the adaptive 50–150 %
  band around the Census 2021 population for census metrics (and the demographic baseline
  band for annual metrics), excluding the focus municipality. Normalized census metrics
  include absolute stock counts plus occupancy, per-1,000 stock, household size and
  composition, age-period shares, ownership, tenure, water, gas, sewerage, heating,
  energy, wall material and elevator shares. Each comparison reports eligible, observed,
  missing, invalid and limited counts, zero-cohort status and reference dates.
- Evidence findings cite only concrete contributing manifest source IDs (Census 2021
  occupancy/age/tenure/household/characteristic sources, SLDB 2011 archives, RSO06,
  MOS year objects, BVZ 2025) or resolvable dependency references such as
  `demography:<fingerprint>`. Census peer findings include the selection source
  (`csu_census_history_rso06` for automatic dated 2021 cohorts) separately from metric
  sources; historical comparisons record opening, closing and denominator source IDs
  (including `csu_sldb_2011_domacnosti` and `sldb21_domacnosti_clenu_typ` for household
  composition). No obsolete `sldb21_naren` or generic `mos` dependency is emitted; missing
  source coverage is not presented as a verified peer comparison.
- Analytical parameters and provenance are normalized separately from invocation and
  acquisition metadata in `execution.json`, including deterministic source availability
  and hashes. Census sources are failure-isolated: a malformed RSO06 or 2011 source does
  not abort other usable census families, and failed peer/municipality records are
  quarantined without discarding valid independent records. The analytical fingerprint
  and exact analytical output inventory are verified before checkpoint reuse; tampered
  or extra files invalidate reuse and stale failed runs are recomputed. If no core focus
  observation is usable, validation fails and all evidence findings are rejected.
- Buildings, dwellings, households and residents remain distinct. Statistically
  unoccupied dwellings are not immediately available housing. Construction or
  reconstruction periods are not exact original construction dates; building age does
  not determine technical condition, energy efficiency or remaining lifetime. Census
  infrastructure observations are not current capacity.

## Outputs

`annual_construction.csv`, `construction_periods.csv`,
`construction_migration_associations.csv`, `census_dwellings.csv`,
`census_buildings.csv`, `census_households.csv`, `census_building_age.csv`,
`census_housing_characteristics.csv`, `historical_census.csv`,
`historical_comparisons.csv`, `peer_membership.csv`, `census_peer_membership.csv`,
`peer_comparison.csv`, `peer_validation.csv`, `evidence.json`, `validation.json`,
`parameters.json`, `sources.json`, `run_identity.json`, `execution.json`,
`checkpoint.json` and Czech `report.md`. The report presents annual construction,
periods, descriptive associations, verified census stock/occupancy/households/age/
technical/tenure metrics with definitions and units, age distribution, historical
comparisons, normalized peer comparisons with coverage and diagnostics/limitations.
Rejected values are not quoted as findings. Analytical outputs are normalized separately
from execution metadata; checkpoint reuse verifies analytical hashes and exact inventory.

## Validation case

Mohelnice (540471, 2011–2025, automatic peers) and Telč (588024, 2011–2025) were
validated offline from pinned cache objects and compared with official raw published
values. Mohelnice analytical fingerprint
`f3bf195235cb0a913dced829b476fb37997c18e9fa42a1d8e57c3e3d0525413f` reproduced identical
analytical hashes across editable-source and freshly installed-wheel offline runs in
separate workspaces; the online/offline analytical identity contract is covered by
automated tests and was verified on the prior build, while artifact hashes differ only
through `execution.json` invocation/path metadata. Mohelnice had 901 evidence findings (including
explicit population/exposure dependency findings) and 971 validation issue entries
consisting only of 969 limited official non-exhaustive characteristic-category
disclosures and 2 limited historical BVZ/MOS overlap disclosures (peer municipalities
553131 and 572926). 2011–2024 focus completed dwellings were 458
(225 family houses, 119 apartment buildings), 2025 BVZ was 35 held separately as
limited; annual mean intensity was 3.50 dwellings per 1,000. Census 2021 official values
matched: 4,597 total / 4,070 usually occupied / 527 usually unoccupied dwellings
(occupancy 88.54 %), 1,752 total / 1,577 occupied / 175 unoccupied houses, mean house age
50.56 years, 4,307 households, mean household size 2.10, mean residents per occupied
dwelling 2.19, 85.03 % of occupied houses privately owned by natural persons, 89.39 %
of occupied dwellings with public-network-only water, 76.12 % with public-network gas,
63.56 % central heating, 27.05 % natural-gas primary energy, 3.49 % occupied apartment
buildings with elevator, 62.52 % occupied buildings connected to sewer network, and
81.80 % brick/block walls (limited non-exhaustive source). 2011–2021 comparisons:
population −498, houses +98, pre-1919 share −1.28 pp, 1920–1970 share −3.00 pp,
1991–2000 share −3.95 pp, owner-of-building share +0.33 pp, rental share −6.86 pp,
cooperative share −18.96 pp, household complete-family-without-dependent-children share
−0.02 pp. Telč analytical fingerprint
`0115cfe2ae49fe20b592ef87a0c0b9ad386ceac1920bfb1f79d11fa8ee542512`; its official 2021
values (2,709 total / 2,086 occupied / 623 unoccupied dwellings, 1,471 houses, mean age
56.88 years, 2,237 households, mean size 2.23, occupancy 77.00 %) and 2011–2021
comparisons (population −458, houses −6, age/tenure/household shares) are in the local
result. Explicit-peer validation fingerprints are
`a48ea23d10ef302dd887e9c36f97515f4a33cf33bfb9b90d6cb9c1f9c9b05208` (Mohelnice
peers 503444,505188) and `198d2b42e038873ed2394f227c8b65871118cddd73cf6cad50600044229f8b46`
(Telč peers 500291,501646). After T1–T4 fixes, all numerical census, construction and
comparison values are unchanged against the previous validated baseline; changes are
limited to explicit limited-comparability compatibility statuses for detailed original-
territory 2011↔2021 comparisons, direct evidence source provenance, two added annual
population/exposure evidence findings per focus year, and unchanged source-limit
issue counts. Earlier reported zero-issue Mohelnice output was superseded by explicit
source-limitation disclosures; new 2011/2025 data, normalized metrics and corrected
tenure comparison statuses remain as previously reported.

## Limitations and items not implemented from unverified sources

Statistical unoccupied status is not availability; building age is not technical
condition; infrastructure is not capacity; historical census definitions and territorial
structures differ. Reasons for dwelling/building non-occupancy are not available in the
verified municipal open data. Detailed 2001/2011 municipal housing characteristics are
limited to the documented official 2011 tables integrated here; the 2011 archive does
not provide non-occupancy reasons or detailed technical qualities beyond its published
fields. Registered-building VFR geometry/attributes were not integrated. Future demand,
household projections, replacement forecasts, affordability, prices, spatial capacity,
land availability and web publication are out of scope.

Conditional demand and residential development scenarios built on this evidence are
provided by `municipal-framework housing-demand`; see
[conditional housing demand](autonomous-housing-demand.md).
