# Verification procedures for municipal finance, peers, RUD and fiscal scenarios

Use these procedures with the canonical municipal-evidence-review skill. Review the
consuming municipality workspace outputs and pinned sources, not only summary prose.
Record whether each check was executed, what it found and any limitation that changes a
claim or decision.

## Autonomous municipal finance runs

- Confirm the resolved municipality, official code, district context and accounting
  entity/ICO. Check that approved, amended and actual budgets are distinct and incomplete
  current years are excluded from final comparisons.
- Verify run validation and rejected years; preserve missing versus observed-zero values
  and inspect reconciliation discrepancies and classification coverage. Confirm that
  financing operations are excluded from revenue and expenditure, and that functional
  expenditure reconciliation was checked.
- Name the CPI price index and base year for real values; confirm deflation uses that
  base and dated official population exposure rather than UCJED `pocob`. Treat
  selected-account debt as non-statutory and check debt completeness before debt claims.
- Reproduce at least one sensitive indicator from `annual.csv` and its source lines.
  Do not accept a finance run as a fiscal projection, RUD calculation or housing analysis.

## Municipal finance peer comparisons

- Confirm the focus municipality is excluded from peers and that automatic selection uses
  the documented adaptive band around the focus baseline population (or explicit official
  municipalities); no undocumented fallback band is allowed when baseline population is
  unavailable.
- Audit every eligible peer-year and verify excluded invalid peer-years are distinguished
  from absent years and metric-missing data. Report year coverage, gaps and any peer that
  was excluded.
- Check comparisons use identical years, indicator definitions, population exposure and
  CPI base year. Describe peers as descriptive context, not causal controls, and verify
  aggregate values include only commensurable peer-years.
- Recompute one comparative table or median from the peer rows and confirm it matches the
  reported output and source inventory.

## Czech municipal tax-sharing (RUD) runs

- Confirm exact decree validity periods, termination/repeal evidence and pinned Act
  versions; check decree metadata, allocation year, reference dates, weights, statutory
  rates, cap and transitional dates against the pinned legal texts. Unverified periods
  must remain unverified and never be extrapolated.
- Verify every annex input was validated: finite nonnegative values, integral population
  and employees, unique codes, required fields and the 10 ha per resident counted-area
  cap. Reconcile all published official shares and the focus share; check ČSÚ opening
  population and raw cadastral-area baselines and note source-vintage discrepancies.
- Keep three quantities separate: statutory allocation shares, tax-category-resolved
  modelled revenue and validated observed MONITOR revenue. Confirm the national tax base
  uses the official statutory gross-revenue dataset by category and the Act rate for each
  calendar year (plus the separate employment rate); reject the legacy aggregate transfer
  proxy. Check `tax_base_comparison.csv` and accept the statutory gross dataset as
  authoritative only where documented scope differences are resolved; an unresolved
  mismatch is a material validation failure.
- Confirm 2026 statutory shares may be calculated as-of-date, but incomplete-year national
  collections or MONITOR observations are unavailable/not final. Check bounded raw-area
  counterfactuals are marked uncertain, not exact, and observed revenue statuses and
  reasons are visible. Verify evidence source dependencies and rejected findings.

## Conditional fiscal implications of demographic scenarios

- Verify automatic dependency resolution or explicit runs: selected demographic, finance
  and RUD runs must have complete hashed inventories, accepted and mutually consistent
  checkpoint/validation statuses, consistent run-identity municipality and supported
  contracts. Reject failed/conflicting validation, tampered files, identity mismatches,
  unusable finance actual-year data and incompatible periods. Check selection policy:
  latest compatible demographic opening year, requested `--to` horizon honored and
  clipping recorded, conservative finance vintage contract ranking rather than
  fingerprint order, RUD period population reference matching the first fiscal year,
  stale-opening-year flags, and explicit rejection/decision reasons in `execution.json`
  or dependency decisions. Do not reuse wrong-municipality or stale runs silently.
- Confirm tax-base comparison coverage explicitly: `resolved_documented_scope_differences`
  requires all complete statutory years compared; empty or partial overlap must be
  labelled unavailable/partial, never resolved, and the selected tax-base year must be
  covered or validation must fail. Preserve independently verified share-only RUD
  evidence when monetary findings are rejected.
- Confirm every projected year and scenario recalculates the RUD share from full annex
  records and national denominators with coefficients, caps and raw-area bounds; a
  one-resident marginal extrapolation presented as a scenario result is invalid.
- Check the constant-population baseline exists and that annual and cumulative differences
  are relative to it under identical legislation, tax base and other municipalities.
  Check arithmetic of at least one annual and cumulative row and of one sensitivity
  difference.
- Audit stated assumptions for national population and other municipalities, school
  criteria scaling, employment, cadastral area and future tax bases. Verify constant-real
  tax base uses the latest complete statutory year and that real-growth, legislative,
  school and employment sensitivities are separate from demographic effects. Future
  legislation must be labelled hypothetical and not a guaranteed future legal regime.
- Export review: sensitivity actual inputs must match the values used (compare against
  core inputs and recompute at least one school and employment sensitivity from exported
  inputs/rates/bases). Check every evidence ID is distinctive and unique, including
  signed and fractional growth rates, and traces to an exact scenario/effect/assumption
  row in `effects_summary.csv`.
- Uncertainty review: requested, available, unavailable and bounded years must be
  distinct. Full-horizon cumulative bounds must be blank when any year is unavailable;
  `partial_cumulative_*` values are subtotals, never full-horizon bounds or zero. Annual
  and cumulative statuses must be separate so a bounded middle year cannot be labelled
  exact by an exact final year. Verify report, CSV, horizon and evidence agree, and
  terminal validation failure marks all emitted findings rejected with an unusable
  consumption contract.
- Identity review: execution-specific invocation/discovery provenance belongs in
  `execution.json`, not normalized analytical artifacts. The analytical fingerprint may
  stay equal across offline/online mode, auto/explicit selection or equivalent workspace
  paths while the artifact fingerprint changes with execution metadata; same-mode fresh
  replay should remain byte-identical. Confirm reuse refreshes execution metadata rather
  than preserving an obsolete request record. Do not accept publication approval or web
  publication claims from a fiscal run; approval remains pending.

## Historical housing runs

Verify municipality and demography dependency state/validation-status/identity and focus
panel reconciliation; verify per-metric statuses and that rejected observations do not
enter benchmarks, period totals, associations, evidence values or report values, and that
periods use validated opening-year population and propagate rejected/unavailable/method/
territory breaks. Check official source pins and reference dates (Census 2011-03-26 and
2021-03-26), canonical census row schema and units, official category/building-type/period
codes and hierarchy validation, finite nonnegative and integral counts, duplicate
quarantine, occupancy/total/denominator and cross-source reconciliations, and explicit
missing/unknown/non-exhaustive statuses; confirm officially non-exhaustive wall-material
or dwelling-count categories are limited rather than rejected. Verify reconciliation of
demographic panels isolates conflicting dependency chains without mixing fields or
reviving quarantined values, propagates rejected statuses through periods, associations,
peers and evidence, and preserves independent valid metrics. Verify SLDB 2011
`SLDB_DOMYBYTY.CSV` header/row validation, duplicate-municipality quarantine, house/
dwelling type additive identities, nonnegative exclusive category <= occupied denominator
(non-exhaustive totals allowed), age residual rules, and household hierarchy rejection
kept rejected rather than unavailable; confirm rejected historical observations never
produce calculated changes and detailed original-territory 2011↔2021 comparisons are
explicitly limited, not like-for-like. Verify missing or rejected age categories make
harmonized bands unavailable/rejected (never zero) without crashing other families,
years or municipalities. Verify MOS completed dwellings through 2024 and separate 2025
BVZ/RÚIAN method-break handling with MOS overlap discrepancies disclosed rather than
merged. Audit normalized peer metrics, adaptive band or explicit peers honoring min/max
at 2021 census date, peer exclusion of focus, zero-eligible cohort rows and separate
observed/missing/invalid/limited coverage. Inspect every evidence finding's source
dependencies against `sources.json` and dependency manifests: concrete contributing
source IDs only (no obsolete `sldb21_naren` or generic `mos`), RSO06 identified for dated
census cohort selection, historical comparisons list opening/closing/denominator sources,
BVZ 2025 sources included for 2025 peer/period findings, and missing source coverage not
presented as verified peer comparison. Inspect source-failure isolation, core-focus
failure marking all findings rejected, exact analytical output inventory, normalized
sources/parameters, `execution.json` invocation metadata, checkpoint reuse/tampering
rules, installed-wheel offline reproducibility and analytical identity across
offline/online and workspace modes; artifacts differ only through execution metadata.
Confirm substantive Czech report values, coverage and limitations, and that statistically
unoccupied dwellings are not treated as immediately available, building age is not
technical condition, census infrastructure is not current capacity, and
construction-migration correlations are not causal. Do not accept future housing demand,
household projections, replacement forecasts, affordability, prices, spatial capacity,
land availability or web publication claims from a housing run.


## Conditional housing demand runs

Verify selected demography projection and housing dependencies: checkpoint inventory and
output hashes, state/validation-status agreement, municipality identity, demography
opening/horizon contract and opening-stock reconciliation, housing coverage of Census 2021
through the opening year, vintage/selection decisions and explicit override compatibility.
Check baseline units: residents, households, occupied dwellings, unoccupied/total
dwellings and household members are distinct; one household is not equated with one
dwelling. Confirm Census 2021 values have their reference date, reconstructed opening
stock is explicitly labelled modelled from census plus accepted completions and explicit
boundary/other-net assumptions, and unavailable demolition/conversion/occupancy-change
observations are not zero. Verify the flat singleton baseline share policy is used
because verified local age-specific household formation rates are unavailable, and that
no unsupported age-specific headship rates are applied. Confirm historical construction
intensity excludes rejected/incomplete years and the 2025 RÚIAN method break, while
building age is contextual only and not used to infer technical condition, renovation,
demolition or lifetime. Audit all demographic scenarios and constant-population baseline;
check constant occupancy-density baselines, declining household-size and alternative
formation/sharing profiles, replacement/loss/conversion/reuse and partial activation
scenarios with configured activation capped by census unoccupied stock and zero
replacement/activation marked explicit assumptions. Verify annual and cumulative
stock-flow identities (`closing = opening + constructed + conversions - losses`),
additional occupied requirement versus gross new construction, required average intensity
against observed historical intensity, specified construction scenario surplus/deficit and
conditional accommodation capacity (not predicted migration). Confirm demand scenarios
already include migration; aggregate-only turnover is marked illustrative, non-additive
and has no fabricated domestic/international split; migration comparison differences are
not double-counted. Check user population targets are labelled conditional scaled
requirements. Audit sensitivity variants for household size/occupancy density, replacement
rates, activation, future construction intensity/capacity and opening-stock uncertainty:
exported overrides, base values and effective options must reproduce actual outputs;
unavailable values propagate as unavailable; ranges are conditional contrasts, not
confidence intervals. Verify validation parameter bounds and impossible-assumption
rejection, scenario isolation, evidence unique IDs and source referential integrity
against dependency manifests, terminal validation failure with rejected evidence values
cleared, analytical identity separate from `execution.json`, checkpoint reuse/tamper/extra
file handling and installed-wheel offline reproduction. For D1–D5 acceptance also verify: horizon opening household counts and household change
use scenario-specific formation at progress 0 (including one-year horizons) rather than
the first projected year; fixed construction supply maintains occupied, reusable and
other-unoccupied buckets, applies released_units_reusable_share, uses gap-limited
conversions, reports unmet occupancy requirements and does not count other/unused stock as
available; same-date annual population overlaps between housing and demography are
reconciled (with territorial-break years excluded and March census not equated to
December annual stock), required bridge completion years drive candidate rejection and
identity is checked across parameters/validation/evidence/run-identity manifests;
downstream analytical fingerprints and file hashes exclude upstream execution.json while
full dependency artifact inventories remain verified and recorded only in execution.json
(legacy contracts explicit); historical construction uses a contiguous window, validates
population_exposure_status, preserves absolute completions when exposure denominators are
unavailable, discloses all bridge territorial/method-break years with conditional bounds,
includes denominator dependency source IDs, labels historical versus projected intensity
denominator bases separately, and keeps census total population versus residents in
dwellings distinct. Do not accept spatial capacity, development-area assessment, land
availability, affordability, real-estate prices, web publication or claims that
conditional requirements are market demand, financially feasible construction or legally
available development capacity.
