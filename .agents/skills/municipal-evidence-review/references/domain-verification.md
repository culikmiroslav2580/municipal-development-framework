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
