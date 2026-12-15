---
name: municipal-analysis
description: Analyse Czech municipalities from a natural-language request, obtain and validate public demographic evidence, run conditional projections, reproduce pinned profiles, or develop a strategy from validated evidence.
metadata:
  version: "1.3.0"
---

# Municipal analysis and strategic planning

Pick the task explicitly. Analysis builds the evidence. Strategy evaluates choices using a
given evidence baseline; it can start without running analysis again. Neither requires an
official-strategy audit or a publication.

## Execute the analysis

1. Read the user’s question and the [autonomous demography procedure](references/autonomous-demography.md).
   Use the official municipality name/code, any district context and the requested time horizon.
2. From a separate municipality workspace, run `municipal-framework demography <name-or-code>`
   for ordinary Czech demographic
   questions. Include `--to YEAR` for a projection. Install the package in an isolated
   environment if needed. Let the engine acquire, validate and pin inputs.
3. Inspect the checkpoint, full stock-flow balance, data coverage, age reconstruction checks,
   initial birth/death deviations and migration regimes. Distinguish forecast error from
   deterministic replay and use the rolling-origin backtest when model accuracy is in scope.
   Retry recoverable outages and preserve usable results. Ask the user only when genuine
   ambiguity or a material unavailable private input requires them.
4. Interpret the results separately from deterministic outputs. Cite evidence IDs,
   explain reasonable competing interpretations and report the published source limits.
5. If a web presentation is requested, follow municipal-publication and build a local
   review site directly from the autonomous run. Do not deploy or approve it.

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
