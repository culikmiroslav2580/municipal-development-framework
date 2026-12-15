# From a question to a composable cross-domain municipal analysis

Read `AGENTS.md`, the canonical `municipal-analysis` skill and the relevant domain
procedures first. Translate a request such as "Analyze Mohelnice", "Analyze the
demographic and financial development of Telč", "Assess future housing requirements in
Zábřeh" or "Compare demographic scenarios with their fiscal and housing implications"
into:

- the official municipality name/code and district context;
- the meaningful domain subset:
  - population trends/projections → `demography`;
  - historical budgets, indicators and peer context → `finance`;
  - tax-sharing statutory share/legal context → `rud`;
  - historical housing construction/stock → `housing`;
  - conditional fiscal effects of demographic scenarios → `fiscal` (auto-adds
    `demography`, `finance`, `rud`);
  - conditional housing requirements/dwelling scenarios → `housing-demand` (auto-adds
    `demography`, `housing`);
- requested observation window and final horizon `--to YEAR`.

Use a separate municipality workspace, including when starting in the framework
checkout. Do not ask the user to prepare files or run domain commands manually.

## Run

```sh
municipal-framework compose Mohelnice --district Šumperk \
  --domains all --from 2010 --through 2025 --to 2040 \
  --runs-root runs --out runs/composition
```

Useful variants:

```sh
municipal-framework compose Telč --domains demography,finance --to 2040
municipal-framework compose Zábřeh --district Šumperk --domains housing-demand --to 2040
municipal-framework compose Mohelnice --domains fiscal --to 2040 --offline
```

`--domains`/`--domain` select any meaningful subset; closure adds required analytical
dependencies automatically. In a clean workspace run online (or with available verified
caches) so `compose` can execute missing dependencies through the standard domain
workflows. Known caches can be supplied with `--cache`, `--demography-cache`,
`--finance-cache`, `--housing-cache`; `--peers auto|none|CODE,CODE` and
`--peer-min`/`--peer-max` control peers for an automatically acquired finance run;
`--offline` reuses only existing validated runs
and verified cached sources and does not acquire missing domains. `--no-execute-missing`
disables automatic execution. Explicit validated overrides can be passed with
`--demography-run`, `--finance-run`, `--rud-run`, `--housing-run`, `--fiscal-run`,
`--housing-demand-run`. Do not override with failed, tampered, wrong-municipality or
incompatible runs; they are rejected with a reason.

Record requested vs actual scope explicitly: `--from`/`--through` historical bounds,
finance `--peers`/band, RUD `--as-of` (must match the selected run exactly; a later
as-of run is rejected), housing-demand assumptions/population targets and `--to`
effective horizon are normalized into compatibility, identity, manifest, validation and
report. Shorter validated fallbacks are allowed only as explicit limited coverage with
omitted/unsupported requested years or omitted peer coverage; never present them as
full requested history. Distinguish a complete requested historical finance analysis
from a limited dependency-only finance baseline sufficient for fiscal scenarios. Use
`--to YEAR` (or an existing validated projection run) for `fiscal`/`housing-demand`/
`all`; in a clean workspace with no projection these require `--to YEAR` before
acquisition. History-only demography (`horizon: null`) is supported for historical
subsets (demography, finance/RUD, historical housing) but cannot satisfy fiscal or
housing-demand projection dependencies. RUD years before its earliest configured legal
regime are an explicit domain limit, not data to invent.

Internal nested runs such as `runs/housing/demography` are part of the housing workflow
and are not independently consumable dependencies. Shared discovery excludes them from
automatic selection and diagnostics.

## Inspect and validate

Read `checkpoint.json`, the result directory, `manifest.json`, `validation.json`,
`evidence.json`, `sources.json`, `parameters.json`, `run_identity.json`,
`execution.json`, `domain_summary.csv`, `cross_domain_consistency.csv`,
`scenario_linkage.csv`, `integrated_indicators.csv` and Czech `report.md`.

Check:

- requested vs actual scope: `manifest.request.scope_coverage`,
  `domains.*.requested_scope`/`actual_scope`/`coverage`/`dependency_minimum_scope`,
  omitted/unsupported requested years, peer scope satisfaction, as-of matching,
  population-target matching, finance `financial_scope_kind` and effective horizon vs
  labelled `upstream_source_scope`;
- `validation.json.status` and checkpoint state:
  - `complete` / `complete_with_limitations` — selected requested scope is covered;
  - `partial_failure` — some requested/required domains failed or were unavailable;
    successful independent domains are preserved, failed domains remain explicit
    unavailable areas and must not be described as covered or replaced by zero;
  - `validation_failed` — hard contradiction/integrity failure; command raises and all
    findings are rejected with values cleared;
- requested vs selected domains/roles, dependency graph, contract versions, selected
  analytical fingerprints, analytical inventories and `execution.json` separation;
- every selected domain's own checkpoint state/validation status and limitations;
- effective-horizon clipping: longer upstream demography/fiscal/housing-demand runs
  are labelled with their upstream source horizon and clipped to the single requested
  effective horizon using accepted rows; out-of-scope upstream scenario evidence is
  labelled unavailable and never used;
- cross-domain consistency results and the distinction between:
  - contradictions (`status=mismatch`, `is_contradiction=true`) such as population
    differing at the same reference date, incompatible horizons/scenario identities;
  - legitimate methodological differences such as Census 26 March versus annual
    31 December, territorial/census/housing-method breaks, dated finance exposure vs
    mid-year rate denominators, nominal vs constant-real price bases;
  - limited/unavailable checks caused by missing/rejected observations;
- scenario identities and population inputs across demography, fiscal and housing-demand
  at matching dates;
- statistical units: residents, households, occupied dwellings and total dwellings
  remain distinct; households are not equated with dwellings;
- legislative assumption: fiscal regime must exist in selected RUD periods; future law
  is explicitly hypothetical;
- evidence IDs are namespaced and unique; rejected/unavailable findings have
  `usable=false` and never become usable through composition; source references resolve;
  physical source objects are not duplicated and lineage chains are complete;
- `report.md` and manifest cover demographic trends/scenarios, financial position/peer
  benchmarks, RUD/fiscal conditional effects, historical housing/stock, conditional
  housing requirements, scenario linkage, consistency, limitations and unavailable
  areas.

## Interpret

Write the interpretation separately from deterministic outputs. Cite namespaced
evidence IDs and original domain findings. Keep observed, reconstructed, conditional,
limited, unavailable and rejected items distinct.

Never state that:

- additional RUD revenue or fiscal differences equal net municipal fiscal benefit,
  a budget forecast, legal entitlement or guaranteed future law;
- conditional housing requirements equal market demand, financially feasible
  construction, legal development capacity or automatically available unoccupied
  dwellings;
- descriptive peers are causal controls;
- cross-domain scenario linkage proves causality or a strategic conclusion;
- rejected/unavailable findings are usable.

Do not implement spatial capacity, land availability, new analytical domains or web
publication from a composition run; external publication requires explicit human
authorization and remains a separate record. Report the workflows and checks actually
executed.
