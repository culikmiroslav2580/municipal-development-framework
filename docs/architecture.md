# Project architecture

The framework has two entry points. The installed Python package acquires Czech public demographic data and runs calculations, including
workflows that use prepared inputs. The agent skills in the source checkout explain
how to plan, review and document municipal work. A municipality project can use either
entry point independently and keeps its own data, narratives and approval records.

```mermaid
flowchart LR
    Question["Municipality name or code and years"] --> Auto["demography"]
    Sources["Public Czech sources and pinned cache"] --> Auto
    Auto --> Case["Report, coverage, scenarios and optional backtest"]
    Profile["Municipality profile and prepared inputs"] --> Analysis["analyse"]
    Analysis --> Evidence["CSV outputs and evidence.json"]
    Evidence --> Site["Local review site"]
    Profile --> Site
    Documents["Pinned documents"] --> Review["Extraction and similarity candidates"]
    Registers["Local evidence and strategy registers"] --> Strategy["Strategy and action validation"]
```

## Source map

Package module paths below are relative to [`src/municipal_framework/`](../src/municipal_framework).

| Area | Where to start | Responsibility |
| --- | --- | --- |
| Command and input validation | `cli.py`, `profile.py`, `schemas/municipality.schema.json` | Route commands, validate the YAML profile and verify the paths and SHA-256 hashes of the analysis inputs |
| Autonomous demography | `demography.py`, `cz/demography_sources.py`, `cz/demography_model.py`, `cz/demography_diagnostics.py`, `cz/demography_backtest.py` | Resolve a place, acquire public Czech sources, build the population balance, run cohort scenarios and check forecast sensitivities and historical errors |
| Prepared-profile analysis | `workflow.py`, `periods.py`, `cohort_model.py` | Read the annual panel with DuckDB, aggregate comparison periods, run annual age-by-sex transitions and write traceable results |
| Upstream data and domain analysis | `ingest.py`, `analyze.py`, `validate.py`, `snapshot_store.py`, `cz/` | Provide normalization, panel building, source reconciliation, snapshot handling and adapters for Czech datasets and formats |
| Additional models | `cohort_*.py`, `housing_*.py`, `fiscal_*.py`, `finance_metrics.py`, `spatial_*.py`, `flood_models.py`, `mobility_diagnostics.py` | Provide domain calculations used with data and assumptions supplied by the calling project |
| Strategy | `strategic_framework.py`, `strategic_implementation.py`, `implementation_programme.py` | Check evidence and objective references and compile an implementation programme from local registers |
| Evidence and document review | `document_text.py`, `claim_candidates.py`, `text_similarity.py`, `strategy_audit*.py` | Extract and match passages and support a separate review of an official strategy |
| Publication | `publication.py`, `publication_demography.py`, `publication_edition*.py`, `assets/` | Build the standalone candidate and supply reusable static rendering, browser assets, distribution and release checks |

`analyse` calls `workflow.run` on a prepared Parquet file. The upstream module
`analyze.py` builds panels from an observations database and is used by callers that
assemble their own inputs. Likewise, the `publish` command calls
`publication.publish` for prepared profiles. `publish-demography` calls
`publication_demography.publish_demography` on a verified autonomous checkpoint and
shares static assets and renderers without changing the model. The separate `publish.py`
module provides a DuckDB-based
publication function for callers with their own assembly workflow.

The schemas and Czech source catalogue ship with the package. The municipality profile schema is applied by
`profile.load`. The evidence and project-state schemas describe proposed formats.
The CLI writes its own simpler `evidence.json` contract, and the extraction checkpoint
has its own format.

## Repository layout

| Path | Contents |
| --- | --- |
| [`pyproject.toml`](../pyproject.toml) | Package metadata, supported Python versions, dependency groups, CLI entry point and tooling configuration |
| [`examples/`](../examples) | A profile template for configuring a municipality workspace |
| [`tests/`](../tests) | Package-level checks for shared behaviour, including an independent strategy example |
| [`.agents/skills/`](../.agents/skills) and [`.agents/shared/`](../.agents/shared) | Canonical procedures, evidence vocabulary, rights checks and checkpoints |
| [`tools/install_skills.py`](../tools/install_skills.py) | Installer for repository-local skill links |
| [Extraction map](../extraction-map.json), [inventory](../extraction-inventory.json) and [checkpoint](../state/extraction.json) | Source origins, recorded file hashes and validation history for the reviewed extraction |

The wheel contains the Python modules, schemas, browser assets and licence files. Use a
source checkout to install the agent skills. Municipality workspaces use the installed
package with their own source cache or a prepared profile, depending on the workflow.

## Verify a change

From an activated Python 3.12–3.14 environment in the source checkout, install the package
with all extras to exercise optional imports as well.

```sh
python -m pip install ".[dev,audit,economy,spatial]"
python -m pytest
```

The tests cover package imports, cohort accounting, peer selection, missing data,
source snapshots, profile paths and hashes, selected finance and audit operations,
strategy and action references, and the distinction between review and approval.
The all-module import test skips when GeoPandas is absent.

For changes that affect analytical or publication outputs, install a fresh wheel in a
separate environment and replay the relevant command with the same options and pinned
sources or with the same prepared profile and input hashes. Compare the output tables, evidence selectors and publication files. Record the
tested workflows, environment and differences in the applicable checkpoint. The
[component status](extraction-status.md) describes the scope of the historical replay.
