# Autonomous Czech municipal tax-sharing (RUD)

## Gap analysis

| User requirement | Earlier workflow | Autonomous RUD workflow |
| --- | --- | --- |
| Start with a place name and question | Prepared RUD inputs were required | The canonical agent instructions resolve the official municipality code and district through the ČSÚ municipal register and calculate only periods with verified legislative parameters and official sources. |
| Acquire and validate legal parameters | Coefficients were static code constants | Versioned YAML regimes record each decree, exact legal validity period, terminating decree, coefficients and reference dates. Official e-Sbírka decree JSON and the official Ministry of Finance fallback PDF/XLSX for `264/2023 Sb.` are pinned in the content-addressed cache. The applicable consolidated Act 243/2000 Sb. versions are pinned and their weights, tax rates, cap and reference-day rules are extracted and compared with curated configuration. |
| Validate municipal inputs | Annex inputs were trusted as supplied | Every annex row is validated before denominators: finite nonnegative decimals, integral population and employees, required fields, unique six-digit codes and the 10 ha resident cap. Counted area is never silently treated as raw cadastral area. |
| Counterfactual population effects | Held counted annex area fixed under a binding cap | `population_sensitivity` distinguishes counted and raw area. For cap-binding municipalities it uses a dated official ČSÚ RSO03A raw cadastral area whose baseline is validated against the annex; where raw area is unavailable or ambiguous, positive scenarios are bounded (`uncertain_raw_area`) and never labelled exact. |
| Tax revenue base | Applied shares to total municipal tax/levy transfers | The aggregate transfer proxy was removed from authoritative model fields. The model uses official Financial Administration national gross tax collections by category and the statutory Act rate for each tax year, separately for the main and 1.5 % employment pools, with explicit units, granularity and exclusions. |
| Observed municipal revenue | Separate CSV parser bypassed finance validation | Observed FINM201/FINM203 data is read through the shared validated finance ingestion (`load_archive` entity/period/type checks and `financial_local_errors` uniqueness/flow checks), distinguishing missing, null and observed zero rows and retaining independently usable rows where possible. |
| Evidence dependencies and status | Share findings referenced the pool and failed runs still looked usable | Findings expose direct, legal-validation and monetary source dependencies, statuses `validated`/`validated_with_limitations`/`rejected`, legal act/decree/termination/cross-check links and a consumption contract. |
| Historical and current legal coverage | 2024 Jan–Aug gap and no executable 2026 rules | Official MF fallback covers `264/2023 Sb.` in the 2024 gap. `511/2025 Sb.` and `145/2026 Sb.` are executable for as-of-date statutory calculations; incomplete current-year financial observations are explicitly not final. |
| Preserve offline reproducibility | Not supported for autonomous RUD | All static sources, Act texts, official decree documents and annexes are checksum-pinned and verified offline. |

## Ask a question

> Calculate the statutory tax-sharing shares and the marginal effect of population change
> for Mohelnice in 2024 and 2025. Compare them with model and observed tax revenue and
> explain the legal assumptions.

From a separate municipality workspace run:

```sh
municipal-framework rud Mohelnice --district Šumperk \
  --from 2024 --through 2025 --out runs/mohelnice-rud
```

Use `--as-of YYYY-MM-DD` for an explicit statutory as-of date (default today; cannot be
in the future). Complete current-year observations are handled explicitly: a current
calendar year may be calculated for statutory shares, but its MONITOR receipts are
marked `incomplete_calendar_year_not_final` and its national modelled base remains
unavailable until published. `--parameters FILE` selects another versioned YAML. The
default shared cache is `.municipal-cache/cz-finance`; `--offline` replays verified cached
objects and `--refresh` requests new vintages. `--from` defaults to 2024 and `--through`
defaults to the last complete calendar year.

## Versioned legislative parameters and sources

Canonical configuration:
[`src/municipal_framework/config/rud_parameters.yaml`](../src/municipal_framework/config/rud_parameters.yaml)
(root `config/rud_parameters.yaml` links to it). Version `1.1.0` contains:

| Regime | Decree | Allocation year | Exact legal validity | Terminated by | Annex data reference |
| --- | --- | ---: | --- | --- | --- |
| `rud-264-2023` | `264/2023 Sb.` (MF fallback) | 2023 | 2023-09-01–2024-08-31 | `250/2024 Sb.` | population/area 2023-01-01, pupils 2022-09-30, employees 2022-12-01 |
| `rud-250-2024` | `250/2024 Sb.` | 2024 | 2024-09-01–2025-08-31 | `301/2025 Sb.` | population/area 2024-01-01, pupils 2023-09-30, employees 2023-12-01 |
| `rud-301-2025` | `301/2025 Sb.` | 2025 | 2025-09-01–2025-12-31 | `511/2025 Sb.` | population/area 2025-01-01, pupils 2024-09-30, employees 2024-12-01 |
| `rud-511-2025` | `511/2025 Sb.` | 2026 | 2026-01-01–2026-08-31 | `145/2026 Sb.` | transitional Act 267/2025 Art. VI(3): population/area 2025-01-01, pupils 2024-09-30, employees 2024-12-01 |
| `rud-145-2026` | `145/2026 Sb.` | 2026 | from 2026-09-01, open-ended as of date | — | Act §4(6)–(8),(11): population/area 2026-01-01, pupils 2025-09-30, employees 2025-12-01 |

Both 2024/2025 weight sets and the 2026 weights (`0.03/0.10/0.09/0.78` versus
`0.0280/0.0932/0.1515/0.7273`) are versioned by legal period and reconciled against all
6,254 annex municipalities in each decree. Current legislation is never applied
backwards; periods before 2023-09-01 remain unsupported unless a new verified regime is
added.

Applicable consolidated Act 243/2000 Sb. versions are pinned from the public
consolidated legal-text portal with official e-Sbírka references recorded as metadata.
Curated versus extracted parameters are explicit in `legal_framework.parameter_provenance`
and `validation.json.act_validation`: weights, tax rates, cap and reference-day rules are
extracted from the pinned Act text and compared with curated expectations; annex inputs
and shares come from official decrees. The MF fallback for `264/2023 Sb.` pins the
official decree PDF and annex XLSX, validates effective date, total other-municipality
percentage, repeal and all annex shares/dates.

## Analytical scope and assumptions

- Statutory shares are calculated for exact legal validity periods intersecting the
  requested complete-year window and clipped to the as-of date. `264/2023 Sb.` covers the
  former 1 January–31 August 2024 gap, so 2024 and 2025 are fully covered by verified
  periods in the validated window. No period is extrapolated outside its legal validity.
- All annex rows are validated before denominator or reconciliation work: finite,
  nonnegative, integral where required, unique codes, required employment data and
  counted area at or below 10 ha per resident. A counted annex area above the cap or any
  invalid row rejects the period rather than being silently capped.
- The statutory main share uses counted area (10 ha/resident cap), population, converted
  school count, progressive transition multipliers and statutory city factors. The
  published annex share is compared for every municipality and for the focus municipality
  within `0.00000101` percentage point tolerance.
- `property_size_coefficient` belongs to local property taxation under Act 338/1992 Sb.
  and is not used. Property tax itself is an own municipal revenue, not part of the
  shared main or employment RUD pool.
- **Tax-category-resolved model base.** The authoritative model uses the official
  Financial Administration statutory gross-revenue workbook
  (`GRAFY-INKASA_2022-2026.xlsx`, sheet `T A B U L K Y`, complete calendar-year totals in
  CZK). Included categories are DPH, DPFO from dependent activity, DPFO withholding tax,
  DPFO from tax returns (including flat-rate tax, which is included once under the same
  statutory rate for Act §4(1)(e) and (i)) and DPPO from tax returns. Property tax,
  windfall tax, road tax, excise/hazard/lottery levies, penalties, accessories and other
  transfers are excluded; the former aggregate municipal transfer dataset is no longer an
  authoritative model input. The pinned legacy collection workbook
  (`Inkasa_dani_1993-2025_grafy.xls`, million CZK) is retained solely for documented
  comparison: VAT shows a small scope difference (~0.08 %), DPPO and withholding DPFO are
  reclassified with an invariant combined sum, other categories match, and statutory
  hazard taxes are excluded from the §4(1) shared main pool. The statutory gross dataset
  is authoritative and `tax_base_comparison.csv` records every difference and resolution;
  an unresolved mismatch fails validation (`unresolved_mismatch`). Empty overlap is
  reported as `unavailable_no_comparable_years`, partial overlap as
  `partial_documented_scope_differences` with complete/legacy/compared/missing years,
  and only full coverage is `resolved_documented_scope_differences`. Monetary evidence
  requires comparison coverage of every model base year; otherwise monetary findings are
  marked `rejected` while independently verified share-only findings remain usable. The statutory rates
  are extracted from the pinned Act: 25.84 % (2023), 24.92 % (2024), 24.16 % (2025),
  25.93 % (2026). The main model is `share_pct / 100 × rate × national_category_base`; the
  employment model is `employment_share_pct / 100 × 1.5 % × national DPFO-dependent-activity base`.
- Annual national gross collections are allocated to partial legal periods uniformly by
  calendar days (`period_prorated_uniform_daily_accrual_at_official_annual_national_tax_base`).
  This is an explicitly labelled approximation, not a legal entitlement or binding budget
  calculation; `model_basis.csv` records every year segment, days, rate, base and weighted
  pool. The statutory workbook contains an incomplete 2026 series (through 2026-11-30),
  so 2026 statutory shares are computed while final 2026 model amounts remain unavailable
  (`incomplete_national_tax_collections_year_not_final`).
- **Raw cadastral area and counterfactuals.** Annex area is counted area, not raw area.
  Raw municipal area is read from pinned ČSÚ RSO03A (`Výměra území (ha)`, total type 0),
  whose baseline is validated against all annex municipalities. For `250/2024` and
  `301/2025` the matching vintage (RSO03A 2023 and 2024 respectively) validates exactly;
  `264/2023` shows 1,299 small source-vintage differences (RSO03A 2022) and is labelled
  limited; the official `145/2026` annex area column matches RSO03A 2024 rather than the
  declared 2025 vintage, which is reported as a declared-reference discrepancy. Raw area
  is used only where needed for cap-binding counterfactuals; non-binding annex caps keep
  exact results. If raw area is unavailable or uncertain, positive cap-binding scenarios
  return explicit lower/upper bounds and are marked `uncertain_raw_area`, never exact.
- **Validated observed revenue.** MONITOR FINM archives are loaded via the shared
  `finance_ingest.load_archive` with UCJED entity/IČO joins, required schema, complete
  December period and report-type checks, then `finance_metrics.financial_local_errors`
  uniqueness and flow-code checks. Shared FINM201 items 1111/1112/1113/1121/1211 are
  summed only when all contributing rows are non-null; missing rows, null contributing
  lines and observed zeros remain distinct; duplicate/ambiguous summaries are rejected
  per table; total tax revenue is FINM203 item 4010. Independently usable field rows are
  retained with explicit statuses, and both shared and total-tax rejection/unavailable
  reasons appear in validation and annual observations. Annual observations are not
  attributed to a partial legal period and current incomplete-year observations are not
  final.
- **Evidence status and dependencies.** Each finding distinguishes `direct_source_ids`,
  `legal_validation_source_ids` and `monetary_source_ids`. Share-only findings have empty
  monetary dependencies and remain usable when no tax base exists. Monetary findings
  require `fa_statutory_gross_revenue` plus validated Act/decree sources. Legal verification is
  linked to act, decree, termination and population/cadastral cross-check statuses.
  Findings carry `validated`, `validated_with_limitations` or `rejected`; rejected
  terminal validation marks all findings rejected and exposes a mandatory consumption
  contract.

## Outputs

- `periods.csv` — statutory period rows with decree, validity dates, inputs, shares,
  components, cadastral status, model values and marginal summary columns.
- `model_basis.csv` — year-segment national tax base, statutory rate, days, weighted
  main/employment pools and model availability.
- `tax_base_comparison.csv` — category-by-year comparison of the legacy collection series
  against the authoritative statutory gross-revenue workbook, with documented
  resolutions, invariant combined DPPO+withholding check and excluded hazard taxes.
- `marginals.csv` — exact or bounded ±1 resident sensitivities per period, raw-area
  status, bounds and model revenue effects.
- `observed_annual.csv` and `observed_tax_items.csv` — validated annual MONITOR values,
  shared/total statuses and per-item row/null details.
- `evidence.json`, `validation.json`, `parameters.json`, `sources.json`,
  `run_identity.json`, `checkpoint.json` and Czech `report.md`.

## Validation case

Validated offline from the pinned cache in separate municipality workspaces:

- **Mohelnice** (`540471`, okres Šumperk): periods for `264/2023 Sb.` (2024-01-01–2024-08-31),
  `250/2024 Sb.` (2024-09-01–2025-08-31) and `301/2025 Sb.` (2025-09-01–2025-12-31);
  2024 and 2025 fully covered, no gaps. Published shares: 0.066227 %, 0.066795 %,
  0.068124 %; all match recomputed shares within tolerance. Every annex row and ČSÚ
  opening population match; `250/2024` and `301/2025` cadastral baselines validate
  exactly, `264/2023` is limited by RSO03A 2022 source discrepancies. Corrected
  tax-category model on the authoritative
  statutory gross basis (calendar-year totals): 2024 main 188,617,512 Kč + employment
  4,850,349 Kč = 193,467,861 Kč; 2025 main 202,440,004 Kč + employment 5,131,174 Kč =
  207,571,178 Kč (up 80,087 Kč / 0.04 % and 76,720 Kč / 0.04 % from the legacy-scope
  values as the statutory dataset became authoritative). Observed validated shared revenue is 194,419,619.28 Kč (2024) and
  208,932,180.55 Kč (2025); observed total tax revenue 258,010,163.14 Kč and
  271,595,949.33 Kč, identical to the previously accepted finance outputs. ±1 resident
  changes the period share by about 0.0000058–0.0000059 p.p.; exact 2024-annex period
  model delta is about 17,134 Kč per +1 resident.
- **Brno** (`582786`, okres Brno-město), statutory city with city factor 2.2961: all three
  periods validated on the final statutory gross-revenue basis, model totals 2024
  14,649,520,100 Kč and 2025 15,564,128,179 Kč (fingerprint
  `b5630f9e06c6b2fc97a679856dab45c3e2951f55c044bdc846a5c1a9ba01a5f8`); observed
  shared revenue 14,676,876,366.41 Kč and 15,498,657,170.14 Kč.
- **Třebetín** (`530972`, okres Kutná Hora), genuinely cap-binding municipality:
  counted areas 1,160/1,140 ha for populations 116/114, official raw RSO03A areas
  1,240.4617/1,240.4923 ha. Counterfactuals are exact using raw area (e.g., +1 resident
  raises counted area from 1,140 to 1,150 ha in the `250/2024` period); model totals on
  the final statutory gross-revenue basis 2024 3,043,041 Kč and 2025 3,175,660 Kč
  (fingerprint `02370a9612bcd09a8cb3a5b9f181793bf41392325eddd8963fb473d936730119`).
- **2026 as-of validation**: `511/2025 Sb.` (2026-01-01–2026-08-31) and `145/2026 Sb.`
  (2026-09-01–as-of date) statutory shares validate; act transitional/general dates
  validate; model stays unavailable because the statutory workbook's 2026 series is
  incomplete (through 2026-11-30) and not final (`incomplete_national_tax_collections_year_not_final`);
  2026 observed row is `incomplete_calendar_year_not_final` with null financial values.
  `145/2026` declared cadastral reference discrepancy is reported.
- Offline Mohelnice replay from two fresh output directories (final statutory-basis
  fingerprint `b630589e84f4eaf383acd0cef34d5906a4ebeb7a271d124b1dcd000c47b82a5c`)
  produces identical fingerprints and all 12 file hashes. Tax-base comparison covers
  2022–2025 with `resolved_documented_scope_differences`; DPH differs by 0.076–0.086 %,
  DPPO + withholding is invariant, and hazard taxes are excluded.

Independent human expert review remains pending. Conditional fiscal implications of
demographic scenarios are implemented in a separate `municipal-framework fiscal` workflow
that consumes validated runs; a RUD run itself still does not perform long-term fiscal
projection, RUD policy scenarios or web publication.
