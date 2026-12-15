# Municipal Development Framework

[České README](docs/README.cs.md)

Municipal Development Framework is a Python toolkit for analysts and planning teams
working on the development of Czech municipalities. It helps answer questions such as
how much of a town's population change came from migration, how that compares with
similar towns, and how its age structure could evolve under different assumptions.

For standard demographic questions, give Codex or Claude Code a Czech municipality
and a question. The agent can run source acquisition, analysis and a conditional cohort
projection without a prepared profile. Keep the interpretation and approval for release
in the municipality workspace.

## What you can do

| Task | How to use the framework | Result |
| --- | --- | --- |
| Start with a municipality name or code | `municipal-framework demography` | Official source lookup, annual observations, optional projections and traceable evidence |
| Reproduce an existing analysis | `municipal-framework analyse` | Pinned input profile, peer comparisons and existing conditional population projections |
| Present an analysis for review | `municipal-framework publish` | Local static site with a chart explorer, tables, a print page and downloadable evidence |
| Review source documents | `municipal-framework audit-extract` or `audit-compare` | Statements or passage matches with locations for a reviewer to verify |
| Build a wider municipal study or strategy | Python modules and agent skills | Reusable calculations for domains such as housing, finance and spatial capacity, plus checks for strategy and implementation registers |

Strategy and document review can start independently. The first autonomous workflow
covers demography. Wider studies still need domain-specific preparation.

## Start with a question

Open Codex or Claude Code from this checkout, then ask:

> Analyse how the population of Telč has changed and project it to 2040.
> Explain the results, cite the sources and describe the assumptions.

The agent should run the workflow, review the evidence and deliver a source-linked
interpretation. There is also a [procedure for installing skills in another project](docs/skills.md).

## Start here with the CLI

Use Python 3.12–3.14. Run these commands from the framework checkout to install the toolkit
in a virtual environment on macOS or Linux.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
# Choose a separate municipality workspace, then run from that directory.
cd /path/to/municipality-workspace
municipal-framework demography Telč --to 2040 --out runs/telc
```

Install `".[audit]"` for PDF extraction, `".[economy]"` for legacy Excel support or
`".[spatial]"` for optional geospatial tools, using the same `python -m pip install`
command. The base install covers the demographic analysis and review site.

Run from the municipality workspace so the source cache and outputs stay outside the framework checkout.
The run writes a checkpoint to the requested directory and retains the data in a
local content-addressed cache. Add `--from 2016` for a shorter historical window,
or `--offline` for a replay of verified cached inputs. Add `--backtest` to a projection
run for held-out historical checks. Use the [profile guide](docs/workflow.md)
for exact reproduction of an existing profile.

## Documentation

- [Autonomous demography](docs/autonomous-demography.md) covers the testable execution contract and remaining gaps.
- [Workflow guide](docs/workflow.md) covers the available commands, input formats, outputs
  and how to reproduce a run.
- [Project architecture](docs/architecture.md) maps the source tree, explains how major
  components fit together and shows how to verify changes.
- [Agent skills](docs/skills.md) explains the three procedures and how to install them
  for Codex or Claude Code.
- [Component status](docs/extraction-status.md) records the scope of the extraction
  from the original Litovel project, the Mohelnice portability check and remaining
  work in municipality projects.

## Licences

Software is AGPL-3.0-only. Original documentation, methodology and textual skills are
CC BY-SA 4.0. Third-party dependencies and independently acquired inputs retain their
own terms. See [component rights](LICENSES/COMPONENTS.md) and
[third-party notices](THIRD-PARTY-NOTICES.md).
