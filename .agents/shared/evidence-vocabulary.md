# Evidence vocabulary

The one definition of the labels the skills use. There are two layers:

- **In force:** the labels the production registries actually contain. Use these when
  writing to an existing registry.
- **Proposed:** the multidimensional model in the packaged evidence schema.
  It is not migrated (approval A5). Never write proposed fields into production registries.

Keep the independent questions apart. "What kind of claim is it?", "Was the number
reproduced?" and "Does the evidence support the statement?" are separate fields.

## In force: the consuming project's evidence registry

`findings` (F-), `hypotheses` (H-), `policy_proposals`.

| Field | Values in use |
| --- | --- |
| `evidence_type` | `calculated`, `cross_release_calculation`, `source_reconciliation`, `documentary_crosswalk`, `official_reported`, `official_documentary`, `descriptive_hypothesis`, `causal_hypothesis`, `hypothesis` |
| `review_status` | `open`, `reproduced`, `reproduced_with_limitations`, `independently_reconciled`, `supported_descriptively`, `mixed_descriptive_evidence`, `review_required` |

## In force: publication registry `publication/<year>/src/claims.yaml`

Generated into `evidence.json` and `indicators.json`.

| Field | Values in use |
| --- | --- |
| `claim_type` | `observed_fact`, `calculated_indicator`, `descriptive_comparison`, `interpretation`, `causal_hypothesis`, `scenario_assumption`, `policy_proposal` |
| `review_status` | `independently_reproduced`, `new_independent_calculation`, `reproduced_with_limitations`, `secondary_evidence`, `open_hypothesis`, `requires_specialist_review` |

## Claim assessment for official documents and publication claims

| Category | Meaning |
| --- | --- |
| Supported by available evidence | Reproduced and consistent with comparators and definitions |
| Partially supported | Part of a compound claim holds, or it holds with qualifications |
| Insufficient evidence | Available data cannot decide it |
| Contradicted by available evidence | Reproducible data show the opposite or a materially different value |
| Outdated input data | Correct for an old period, but newer data differ |
| Not yet verifiable | The needed data exist but are not yet acquired or are being produced |

Insufficient evidence is not falsification.

## Missing values

Missing stays missing, an observed zero stays zero, and unknown is never "no". When a value
is absent, say which of these applies: `unknown`, `unavailable`, `unverified`,
`contradicted`, `not_applicable`.

## Proposed model (not in force)

The model adds `descriptive_hypothesis` and `mechanism_hypothesis` as claim types and
separates verification status, hypothesis assessment and causal identification. It adds
revisions and assessment history.

- Schema: the packaged evidence schema.
