# Claims and registries

Source of truth: `publication/<year>/src/claims.yaml`; generated: `evidence.json`,
`indicators.json`.

## Claim fields

Stable `id` (prefix by chapter, e.g. `C-DEM-01`; never renumber), exact Czech wording,
`claim_type`, indicator IDs or named source, source URL and snapshot, indicator definition,
reference period, geographic coverage, calculation reference, limitations, review status,
supporting and contradictory evidence, related central registry IDs (F-, H-).

## Claim types and review status

The labels in force and the proposed model: `.agents/shared/evidence-vocabulary.md`.

## Wording by type

| Type | Wording |
| --- | --- |
| Fact, indicator, comparison | Plain statement with period and unit |
| Interpretation | "To odpovídá…", "Lze to vysvětlit…, ale…" plus alternatives |
| Hypothesis | "Hypotéza: …", with what would support or contradict it |
| Scenario assumption | "Za předpokladu, že…" |

## Before adding a claim

1. Search existing evidence (`find_evidence.py` in the `municipal-analysis` skill).
2. The claim's number must exist in an export or audit table; add an indicator, not a
   literal.
3. Claims with status other than reproduced need an explicit limitation in the text.
