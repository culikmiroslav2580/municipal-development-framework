# Municipal finance

- Identify entities by IČO and the MONITOR entity identifier; verify against the register.
  Keep entity resolution separate from annual population exposure.
- Keep approved, amended and actual budgets apart; exclude incomplete current years.
- Consolidate revenue and expenditure; keep financing operations (loans, repayments,
  balance changes) out of revenue and expenditure.
- Show nominal and real values; name the price index and base year.
- Use independently dated official population exposure with a stated reference date
  (for autonomous runs: ČSÚ OBY02A closing stock at 31 December, indicator 2406K2).
- Treat balance-sheet debt as selected-account debt only when all selected accounts are
  observed and non-null; label partial sums and never equate them with statutory
  fiscal-rule debt (account 459 requires separate verification).
- Reconcile functional expenditure to detailed gross expenditure and explain the
  consolidation difference; report mapped, excluded and unmapped amounts and codes.
- Multi-year indicators need five observed years.
- Functional spending uses the versioned mapping (`src/municipal_framework/config/finance_classification.yaml`,
  also linked at `config/finance_classification.yaml`), which follows the legal
  classification regime of each year. Describe delivery models (municipal companies,
  contributory organisations) instead of assuming budget lines show full service costs.
- For autonomous historical analysis run `municipal-framework finance <name-or-code>`
  from a municipality workspace and follow the [autonomous finance procedure](autonomous-finance.md).
  Missing values stay missing; observed zeros stay zero and are listed separately from
  coverage gaps.
- Contracts: contracted, actual and budgeted amounts, VAT basis, grants and amendments are
  separate; never double count amendments.
- A historical operating surplus is not future investment capacity. Capacity statements
  need a commitments register and a test for non-recurring receipts.
- Peer comparisons use identical years, indicator definitions, population exposure and
  CPI base year; default adaptive size-band selection is descriptive, excludes the focus
  municipality, and reports cohort size, missing coverage and percentile rank
  (`100 × (count lower + 0.5 × count equal) / n`). Audit every eligible peer-year;
  exclude invalid/failed peer-years explicitly, distinguish invalid from absent and
  metric-missing, and report coverage status and year gaps. Never treat peers as causal
  controls.
- For historical municipal tax-sharing (RUD) use the separate
  [autonomous RUD procedure](autonomous-rud.md); do not infer RUD from finance cash data,
  extrapolate current coefficients backwards or treat the aggregate pool model as a
  statutory entitlement.
- No fiscal forecasts until parameters are evidenced.
