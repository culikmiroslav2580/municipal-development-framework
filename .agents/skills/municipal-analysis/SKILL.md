---
name: municipal-analysis
description: Analyse Czech municipalities from a natural-language request, obtain and validate public demographic or municipal finance evidence, run conditional projections, reproduce pinned profiles, or develop a strategy from validated evidence.
metadata:
  version: "1.8.0"
---

# Municipal analysis and strategic planning

Pick the task explicitly. Analysis builds the evidence. Strategy evaluates choices using a
given evidence baseline; it can start without running analysis again. Neither requires an
official-strategy audit or a publication.

## Execute the analysis

1. Pick the autonomous domain from the question. Read the
   [autonomous demography procedure](references/autonomous-demography.md) for population,
   the [autonomous finance procedure](references/autonomous-finance.md) for municipal
   budgets, accounting, debt and investment indicators, the
   [autonomous RUD procedure](references/autonomous-rud.md) for tax-sharing revenue and
   legislative parameters, or the
   [autonomous fiscal-scenario procedure](references/autonomous-fiscal.md) for conditional
   fiscal implications of validated demographic scenarios. Use the official municipality
   name/code, any district context and the requested year window or horizon.
2. From a separate municipality workspace, run `municipal-framework demography <name-or-code>`
   for ordinary Czech demographic questions, `municipal-framework finance <name-or-code>`
   for municipal finance questions, `municipal-framework rud <name-or-code>` for
   municipal tax-sharing revenue, and `municipal-framework fiscal <name-or-code>` for
   conditional fiscal implications of validated demographic scenarios. Include `--to YEAR`
   for a requested horizon/projection endpoint. For fiscal, bootstrap missing dependencies
   in an empty workspace using the standard demography, finance and RUD commands before
   running fiscal; do not ask the user to prepare inputs or run commands.
   Install the package in an isolated environment if needed. Let the engine acquire,
   validate and pin inputs.
3. Inspect the checkpoint and domain validation before using results. For demography check
   the stock-flow balance, data coverage, age reconstruction checks, initial birth/death
   deviations and migration regimes. For finance check processed and rejected years,
   reconciliation discrepancies, missing versus zero coverage, accounting entity identity,
   classification coverage, price-index base year and population exposure. For RUD check
   processed/rejected periods, exact legal validity periods, configured versus
   processed coverage and unverified gaps, versioned legal regime, Act pinning and
   decree/termination metadata, all annex input validation and published-share
   reconciliation, ČSÚ opening-population and cadastral-area baselines, tax-category
   model versus validated observed annual revenue statuses, bounded/uncertain
   counterfactuals, as-of incomplete-year observations and unavailable inputs. For fiscal
   scenarios check dependency state/validation-status consistency, run-identity and
   inventory consistency, compatibility/vintage selection, requested horizon clipping,
   stale-opening-year flags, statutory tax-base comparison coverage of the selected base
   year, full RUD share recalculation per projected population, constant-population
   baseline, annual and cumulative differences, separated
   demographic/legislative/macroeconomic effects, actual alternative sensitivity inputs,
   unique evidence IDs, explicit assumptions, unavailable-versus-bounded coverage and
   bounds, rejected terminal evidence with consumption contract, hypothetical future
   legislation, normalized analytical artifacts versus execution metadata, and offline
   reproducibility. Distinguish forecast error from deterministic replay and use the
   rolling-origin backtest when model accuracy is in scope. Retry recoverable outages and preserve usable
   results. Ask the user only when genuine ambiguity or a material unavailable private
   input requires them.
4. Interpret the results separately from deterministic outputs. Cite evidence IDs,
   explain reasonable competing interpretations and report the published source limits.
5. If a web presentation is requested, follow municipal-publication and build a local
   review site directly from a supported autonomous run. Do not deploy or approve it.

For exact historical reproduction with prepared inputs, use the profile contract and
`municipal-framework analyse <municipality.yaml>`.

- Keep observed, calculated, reconstructed and conditional results distinct. Investigate
  competing mechanisms and counterevidence. Treat a null effect or a negative result fairly.
- For strategy development use [the strategic-planning procedure](references/strategic-planning.md).
  Strategy objectives, alternatives or public priorities require explicit human value choices.
- Before a handover use [the shared checkpoint procedure](../../shared/state-and-checkpoints.md).

Read the relevant domain reference before selecting metrics or interpreting results:
benchmarks, demography/migration/housing, economy/transport/services, finance, or spatial
constraints. Apply [source rights rules](../../shared/public-sector-information-rights.md).
