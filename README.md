# Municipal Development Framework

[České README](docs/README.cs.md)

Municipal Development Framework is a Python toolkit for analysts and planning teams
working on the development of Czech municipalities. It helps answer questions such as
how much of a town's population change came from migration, how that compares with
similar towns, and how its age structure could evolve under different assumptions.

A municipality project supplies its own prepared data, comparison groups and scenario
assumptions. The framework runs shared calculations, records which inputs produced the
results, and can build a Czech-language review site. The municipality project owns its
source data, interpretation, planning decisions and approval for release.

## What you can do

| Task | How to use the framework | Result |
| --- | --- | --- |
| Analyse population and migration | `municipal-framework analyse` | Annual data, peer comparisons, conditional population projections and a traceable evidence file |
| Present an analysis for review | `municipal-framework publish` | Local static site with a chart explorer, tables, a print page and downloadable evidence |
| Review source documents | `municipal-framework audit-extract` or `audit-compare` | Statements or passage matches with locations for a reviewer to verify |
| Build a wider municipal study or strategy | Python modules and agent skills | Reusable calculations for domains such as housing, finance and spatial capacity, plus checks for strategy and implementation registers |

The first two commands form a small demographic workflow. Strategy development and
document review can start independently. A full municipal study uses those components
alongside its own data acquisition, thematic analysis and editorial work.

## Start with a question

In a municipality project with the [analysis skill installed](docs/skills.md#install-in-a-municipality-project),
give the agent a municipality name and a question. For example, ask how the population
of Mohelnice changed over the last ten complete years and how much of that change came
from migration. Ask for the annual figures and their sources. The agent can locate and
prepare available inputs, run the relevant calculations, and record the configuration
when it uses the CLI. Local documents or restricted data may require your input.

## Start here with the CLI

Use Python 3.12–3.14. Run these commands from the framework checkout to install the toolkit
in a virtual environment on macOS or Linux.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
municipal-framework --help
```

Install `".[audit]"` for PDF extraction, `".[economy]"` for legacy Excel support or
`".[spatial]"` for optional geospatial tools, using the same `python -m pip install`
command. The base install covers the demographic analysis and review site.

For your own data, start with the [example profile](examples/municipality.example.yaml)
and prepare the three input files described in the [workflow guide](docs/workflow.md).
The example is a template with fictional values. Each municipality project acquires and
prepares its own annual data, opening population and scenario parameters. Record the
origin and SHA-256 digest of each local input in the profile.

## Documentation

- [Workflow guide](docs/workflow.md) covers the four commands, input formats, outputs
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
