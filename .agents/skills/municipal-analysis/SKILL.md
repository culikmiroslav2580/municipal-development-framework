---
name: municipal-analysis
description: Reproduce municipal diagnostics and conditional scenarios, or develop a strategy from validated evidence. Use for municipality profiles, source verification, deterministic models and the separate strategic planning workflow.
metadata:
  version: "1.0.0"
---

# Municipal analysis and strategic planning

Pick the task explicitly. Analysis builds the evidence. Strategy evaluates choices using a
given evidence baseline; it can start without running analysis again. Neither requires an
official-strategy audit or a publication.

- Verify geographic codes, indicator definitions, reference dates and territorial breaks.
  Pin exact source bytes. Never turn missing values into zeros or mix residential concepts.
- Reuse the engine for accounting, comparison and modeling. Use the profile contract and
  preserve validation, baseline lineage and provenance. Run
  `municipal-framework analyse <municipality.yaml>` for the supplied representative workflow.
  Document gaps where the municipality's own pipeline has additional inputs.
- Keep observed, calculated, reconstructed and conditional results distinct. Investigate
  competing mechanisms and counterevidence. Treat a null effect or a negative result fairly.
- For strategy development use [the strategic-planning procedure](references/strategic-planning.md).
  Strategy objectives, alternatives or public priorities require explicit human value choices.
- Before a handover use [the shared checkpoint procedure](../../shared/state-and-checkpoints.md).

Read the relevant domain reference before selecting metrics or interpreting results:
benchmarks, demography/migration/housing, economy/transport/services, finance, or spatial
constraints. Apply [source rights rules](../../shared/public-sector-information-rights.md).
