# Agent skills

The framework keeps one canonical copy of each skill under
[`.agents/skills/`](../.agents/skills). Skills guide the work of an agent in a
municipality repository. They tell the agent which inputs to check, when to call
the framework for calculations, and how to review and document the results. An
analyst can run the same Python commands directly. Python package installation and
skill installation are independent.

| Skill | When to use it |
| --- | --- |
| [`municipal-analysis`](../.agents/skills/municipal-analysis/SKILL.md) | Acquire and analyse public demographic, municipal finance, municipal tax-sharing, housing, housing-demand and existing spatial structure data, land-use plans and spatial constraints, residential development capacity and housing-demand comparison, compose arbitrary cross-domain subsets, assess conditional fiscal or housing scenarios, reproduce a pinned analysis or develop a strategy from evidence |
| [`municipal-evidence-review`](../.agents/skills/municipal-evidence-review/SKILL.md) | Independently check evidence (including finance, peer comparison, RUD, fiscal-scenario, housing, housing-demand, spatial-structure, spatial-planning, spatial-capacity and composed cross-domain verification procedures), audit an official strategy or compare source documents |
| [`municipal-publication`](../.agents/skills/municipal-publication/SKILL.md) | Assemble or review an edition, including its scope, data presentation, rights and release checks |

Analysis, strategy development and official-strategy audit can start independently.
The publication skill starts from authoritative outputs and an explicit publication
scope. All three have access to the shared [evidence vocabulary](../.agents/shared/evidence-vocabulary.md),
[source rights](../.agents/shared/public-sector-information-rights.md) and
[checkpoint procedure](../.agents/shared/state-and-checkpoints.md).

## Install in a municipality project

From the pinned framework checkout, pass the path of the municipality repository.

```sh
python tools/install_skills.py /path/to/municipality-project
python tools/install_skills.py /path/to/municipality-project --check
```

The installer creates relative symbolic links in the municipality repository. The
three links in `.agents/skills/` support Codex discovery, the three in `.claude/skills/`
support Claude Code discovery, and `.agents/shared` points to the common references.
Both providers therefore read the same source files.

The installer accepts existing links that resolve to the expected targets. A conflicting
link or directory requires a manual decision. The installer may have already created
earlier links when it encounters a conflict. After resolving it, rerun the installer
and then use `--check` to verify every target. Start a session in the municipality
repository and verify that the provider lists the skills. Link checks verify structure.
A live provider discovery check verifies visibility in the session.

On Windows the environment must support directory symlinks. When moving the repositories,
preserve their relative layout or reinstall the links. Record the framework revision,
skill metadata versions and hashes. To roll back, restore the previous checkout pin
and verify the links against that checkout.

## Start an agent in this checkout

Codex has the canonical project skills under `.agents/skills`. Claude Code uses the
relative `.claude/skills` link to that same tree and imports `AGENTS.md` from `CLAUDE.md`.
On a Windows checkout that cannot materialize symlinks, use the same local setup in WSL
or another symlink-capable environment. The two providers follow the same workflow and
neither needs provider-specific analytical code.
