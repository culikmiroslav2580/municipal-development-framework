# Component extraction status

The framework extracts shared code and procedures from the Litovel project. Mohelnice
was used to check whether the demographic workflow and local review site could run
independently with another municipality's prepared inputs. The table shows what the
framework supplies and what each municipality project must prepare or decide.

| Component | Framework boundary | Municipality project responsibility |
| --- | --- | --- |
| Source integrity, inventory and backup | Immutable object checks, required-manifest input, safe copy/restore | Actual source objects, provider terms, manifest identities, legacy archive aliases and backups |
| Normalization and comparisons | Existing observation logic, annual accounting and configured periods/peers, Czech input parsers | Catalog selection, comparable cohorts, exclusions, territory changes and dated data |
| Demography | Existing cohort transitions, schedules, reconstruction, sensitivity and retrospective routines | Opening data, specific census holdouts, reference inputs, evidence and edition methodology |
| Housing | Existing household formation, vacancy/reuse, replacement and conditional delivery kernels | Observed stocks, modernisation assumptions, scenarios, evidence and reporting choices |
| Finance | Existing finance measures, appraisal, school cost and break-even kernels; Czech RUD rules | Legal reference period, assumptions, official receipts and unreconciled obligations |
| Spatial and connectivity | Polygon operations, flood overlay, capacity, Czech geometry and timetable primitives | Local plan readers, exact layer formats, land cover, accessibility assumptions and infrastructure dependencies |
| Strategy and implementation | Existing register validation, outcome/action traceability, gate and sequence functions; skills | Local diagnosis, explicitly normative choices, adopted status, action costs and outcome values |
| Audit and textual similarity | Pinned extraction, atomic candidate IDs, matching and existing chain/evidence functions; audit skill | Case-specific evidence resolvers, document/table layout adapters, qualified verdicts and counterevidence |
| Publication | Existing renderer, explorer runtime, dataset writer, edition profiles and release gate primitives | Full thematic data mapping, case narratives, attribution, custodian decisions, exact releases and deployment |
| Litovel historical editions | Consuming-project regression anchors | The existing project retains the original frozen outputs, private history and source store |

## What the extraction verified

The [historical checkpoint](../state/extraction.json) records the verified wheel hash
and the scope of each check. It reports:

- Nine tests against a standalone wheel, including an independent synthetic strategy
  and implementation example.
- Extraction and comparison on synthetic documents.
- A byte-identical replay of the archived Mohelnice analysis and review site, with
  Chromium checks.
- Regression checks in the Litovel project covering 420 release tests, 157 Chromium
  checks and reconciliation of 113 distribution members.
- Structural verification of skill links for both providers. Live discovery remained
  unverified.

The [extraction map](../extraction-map.json) and [inventory](../extraction-inventory.json)
record the origins and file hashes of the reviewed extraction. The checkpoint describes
a local review candidate. Owner sign-off and external release are still pending in
that record.

## Autonomous demographic workflow

[Gap analysis and execution guide](autonomous-demography.md) describes the extension
from the prepared Mohelnice proof to official source acquisition for a Czech place name.
The original extraction checkpoint continues to describe version 0.1.0.

## Remaining integration

Downstream migration was deferred in the checkpoint. A municipality project can switch
duplicated legacy functions to imports from a pinned wheel after validating its own
production paths. Keep case-specific acquisition outside standard public demography, planning and
audit decisions, and edition assembly in that project. Keep the approved release
artifacts, source manifests, review records, dependency versions and wheel together
so the municipality can reconstruct or roll back an edition.
