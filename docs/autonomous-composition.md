# Composable cross-domain municipal analysis

`municipal-framework compose` (alias `cross-domain`) consolidates independently
executable and validated municipal domains into one analytical package. It composes
existing workflows instead of introducing a second analytics or orchestration engine:

- `demography` — observed population and conditional demographic projections;
- `finance` — historical budget position, indicators and descriptive peer benchmarks;
- `rud` — statutory tax-sharing periods and verified tax-base context;
- `housing` — historical construction, Census 2021 stock and residential development;
- `fiscal` — conditional RUD revenue effects of demographic scenarios;
- `housing-demand` — conditional household, occupied-dwelling and construction
  requirement scenarios.

Every domain can still be executed alone. Composition is optional; no monolithic
pipeline is required.

## Command

Run from a separate municipality workspace:

```sh
municipal-framework compose Mohelnice --district Šumperk \
  --domains all --from 2010 --through 2025 --to 2040 \
  --runs-root runs --out runs/composition

municipal-framework compose Telč --domains demography,housing,housing-demand \
  --to 2040 --out runs/composition
```

`--domains` accepts comma-separated names or `all`; `--domain NAME` is repeatable.
Required analytical dependencies are added automatically (`fiscal` needs
`demography`, `finance` and `rud`; `housing-demand` needs `demography` and `housing`;
`housing` needs `demography`). The requested scope is never silently reduced.

In a clean workspace, missing compatible domain runs are acquired by calling the
standard domain workflows with the same shared verified source caches
(`.municipal-cache/cz-demography`, `.municipal-cache/cz-finance`,
`.municipal-cache/cz-housing`). For an automatically acquired finance run, `--peers auto|none|CODE,CODE`
and `--peer-min`/`--peer-max` forward the standard finance peer selection (use
`--peers none` where descriptive peer coverage is not required or cannot be validated).
Use `--cache`, `--demography-cache`,
`--finance-cache` or `--housing-cache` to select existing caches, `--refresh` to
refresh newly acquired sources, and `--offline` to reuse only existing validated runs
and verified cached objects (offline composition does not acquire missing domains).
`--no-execute-missing` disables automatic execution explicitly. Explicit validated
overrides are available as `--demography-run`, `--finance-run`, `--rud-run`,
`--housing-run`, `--fiscal-run` and `--housing-demand-run`; an explicit invalid,
tampered, wrong-municipality or incompatible override is rejected rather than ignored.

Domain runners remain the only source of numerical results. The composition layer
validates and selects compatible outputs, runs cross-domain consistency checks and
writes a consolidated analytical package.

## Requested versus actual analytical scope

Requested scope is recorded separately from actual usable coverage and from each
domain dependency's minimum usable scope. `manifest.json` (`request.scope_coverage`,
`domains.*.requested_scope`/`actual_scope`/`coverage`/`dependency_minimum_scope`),
`validation.json`, `domain_summary.csv` and Czech `report.md` expose:

- observation windows: explicit `--from`/`--through` bounds are honored per domain;
  without explicit bounds, the selected run's declared request window is used (and a
  domain default if no run exists). Actual usable years are derived from accepted
  annual finance actual rows, observed demography population rows, housing focus-year
  rows with accepted statuses and RUD validated coverage intervals/years. Missing
  requested years are listed as `omitted_requested_years`; years before a domain's
  earliest supported coverage (finance before 2010, RUD before its earliest configured
  statutory regime) are listed separately as `unsupported_requested_years` and never
  invented. Legitimate domain source gaps/breaks stay explicit coverage limitations;
- finance peer settings: `--peers auto|none|CODE,CODE`, `--peer-min`/`--peer-max` are
  normalized, included in analytical identity and compared with actual finance peer
  metadata/files. Missing or different requested peer comparison is recorded as
  omitted requested peer coverage, and peer benchmarks are not used in composition
  outputs when the requested peer scope is not satisfied (or requested `none`);
- RUD statutory as-of dates: an explicit `--as-of` must match the selected RUD run's
  as-of date exactly. A later-as-of run is rejected rather than silently using later
  information; auto acquisition uses the requested as-of date;
- housing-demand assumptions and population targets: normalized requirements are
  included in compatibility and analytical identity; a run with different targets is
  incompatible and is reacquired where supported or fails explicitly offline;
- effective projection/scenario horizon: `--to YEAR` sets the composition horizon.
  A longer upstream demography projection or longer fiscal/housing-demand run is
  preserved as explicitly labelled `upstream_source_scope`/`upstream_source_horizon`
  and clipped to the requested effective horizon using accepted annual rows where
  available; all integrated scenario highlights, linkage rows, indicators, consistency
  comparisons and reports use the single effective horizon and every endpoint is marked
  `clipped_to_effective_horizon`. Upstream scenario evidence findings beyond the
  effective horizon are retained only as explicitly labelled out-of-scope unavailable
  diagnostics. Missing scenario endpoints are marked unavailable and never replaced by
  a later endpoint.

A shorter validated run may be retained as an explicit `limited_*_fallback`, with
omitted requested years/peer coverage listed; it is never presented as full requested
coverage. Selection ranks complete requested coverage and matching peer scope ahead of
partial fallbacks; online composition attempts to acquire complete coverage when a
validated fallback is limited, retaining the fallback only if acquisition fails or does
not improve scope.

Complete historical finance analysis (`role=requested`,
`financial_scope_kind=complete_historical_finance_for_requested_scope` when the
requested window and peer scope are covered, otherwise
`limited_historical_finance_fallback`) is distinct from a dependency-only financial
baseline sufficient for fiscal scenarios
(`financial_scope_kind=limited_financial_baseline_for_fiscal_dependency` or
`complete_historical_finance_dependency_context`; `dependency_minimum_scope` records
the required demographic closing year and satisfaction). The finance validator and its
audit requirements are unchanged; composition never relaxes them to obtain success.

## History-only demography and scenario-dependent workflows

A history-only demography run (no projection files, identity `horizon: null`) is a
supported composable contract for historical subsets: demography only, demography plus
finance/RUD, or historical housing. It is typed as `demography` with
`projection_available=false`; highlights/report carry no scenario values, and it cannot
satisfy a projection dependency.

Scenario-dependent composition (`fiscal`, `housing-demand`, including `all`) requires a
validated demography projection. It reuses an existing compatible projection run; in a
clean workspace `--to YEAR` is required before acquisition and history-only demography is
rejected with a clear CLI error. `municipal-framework compose ... --domains demography`
without `--to` executes/uses history-only demography when projections are not needed.

## Missing dependencies and partial failure

The dependency graph has no cycles and is exposed in `manifest.json` and
`validation.json`. Automatic discovery scans independent run directories under
`--runs-root`. Internal nested workflow runs (for example the private observation-only
`demography` child created by a housing run under `runs/housing/demography`) are not
independently consumable dependencies and are excluded from automatic discovery and
diagnostics; explicitly supplied paths are still validated deliberately.

When a requested domain cannot be acquired or validated, `checkpoint.json`,
`validation.json`, `evidence.json` and `manifest.json` carry status `partial_failure`
and list `failed_domains`. Successful independent domains and their evidence remain
traceable; failed domains and their dependents remain explicit unavailable areas and
are never replaced by zero or silently omitted from the requested scope. A failure of
an explicit override raises immediately.

Partial-failure analytical identity uses normalized failure outcomes
(`dependency_unavailable`, `no_compatible_run`, `execution_failed`) and deterministic
reasons/requested scope rather than volatile paths or error strings. Raw execution
diagnostics belong only in `execution.json`. Consequently offline no-run and online
source failure produce different analytical fingerprints, differing error strings with
the same failure category produce identical analytical files/fingerprint, checkpoint
reuse never serves stale failure diagnostics, and recovery after a dependency becomes
available changes the analytical identity and recomputes the output.

## Cross-domain consistency

The machine-readable table `cross_domain_consistency.csv` and the validation detail
distinguish contradictions from legitimate methodological differences:

- official municipality code, name and district identity across all selected domains;
- dependency graph, contract versions and requested-scope completeness;
- population at identical reference dates:
  - demography and housing year-end annual population (territorial-break years skipped);
  - dated finance population exposure against demography year-end population
    (current dated closing-stock contract uses the same 31 December year; the legacy
    undated exposure contract is compared to 31 December of the preceding year);
  - fiscal scenario `population_input` against demography projection opening/closing
    population at the same 1 January reference instant;
  - housing-demand scenario population against demography projection closing population;
  - fiscal and housing-demand scenario population inputs at matching dates;
- demographic scenario identities and opening/final horizons across projection,
  fiscal and housing-demand domains;
- observed opening population, projection opening populations and fiscal baseline;
- statistical units and denominators — residents, households, occupied dwellings and
  total dwellings remain distinct; household/dwelling identities and stock-flow checks
  are verified;
- Census 2021 (26 March 2021) versus annual year-end (31 December 2021) reference dates
  are recorded as a legitimate methodological difference, never forced equal;
- territorial, census and housing-method breaks (for example the 2025 RÚIAN/BVZ change)
  limit like-for-like comparison and are disclosed;
- monetary price bases: finance CPI base year, fiscal constant-real tax-base year and
  nominal/real semantics;
- legislative assumptions: the fiscal baseline regime must exist in the selected RUD
  periods and future-law assumptions remain explicitly hypothetical;
- upstream dependency identities: fiscal and housing-demand exact analytical
  fingerprints; housing's internal observation-only demography is reconciled by
  same-date accepted population overlap rather than pretending it is the same run;
- missing, rejected and limited observation propagation.

A hard contradiction (for example a population value at the same date that differs
between two accepted domains, an incompatible horizon, an unresolved evidence source or
duplicate evidence ID) makes `validation.json.status` `validation_failed`; all emitted
findings are marked rejected with `usable=false` and values cleared before the command
raises. The same fail-closed consumption policy gates highlights, scenario linkage,
integrated indicators and the Czech report: rejected/unavailable metrics become
unavailable/blank with explicit status rather than leaking raw CSV diagnostics. Upstream
statuses are classified contract-aware; unrecognized statuses fail closed as unavailable,
are flagged in validation and never default to validated. Bounded conditional findings
remain explicitly `bounded` (usable only as bounded, not exact).

## Outputs

The run directory contains `checkpoint.json` and a fingerprinted result directory with:

- `manifest.json` — consolidated analytical manifest: municipality, requested and
  selected domain scope, dependency graph, domain contracts, analytical fingerprints,
  exact analytical file inventories, highlights, scenario linkage, consistency summary,
  evidence/source summaries, limitations, unavailable areas and pending publication
  approval;
- `domain_summary.csv` — one row per selected domain with role, selection mode, state,
  contract version, analytical identities, horizon, finding/issue/limitation counts and
  unavailable areas;
- `cross_domain_consistency.csv` — check ID, domains, status, contradiction flag,
  reference dates, checked/comparable/skipped years, mismatch count, policy and detail;
- `scenario_linkage.csv` — per-scenario conditional linkage of demography population,
  fiscal cumulative demographic effect and housing-demand baseline reference-profile
  household/dwelling requirements; explicitly not causal, not net municipal fiscal
  benefit and not market demand;
- `integrated_indicators.csv` — selected traceable domain indicators linked to evidence
  IDs and reference files;
- `evidence.json` — consolidated evidence with namespaced stable IDs
  (`<domain>:<original_id>`, `cross-domain:XD-...`), original IDs/statuses,
  consumption statuses, usability flags, resolved source references, source lineage and
  deterministic cross-domain findings;
- `sources.json` — deduplicated physical source objects (identical source bytes/URL are
  stored once with aliases and `direct_domains`/`used_by`), dependency references with
  embedded-run reconciliation, source aliases, reference index and complete per-domain
  source dependency chains;
- `validation.json` — domain validation status, evidence/source integrity, consistency
  checks, requested-vs-actual scope coverage, normalized failure outcomes, graph,
  nested-run exclusion, limitations and unavailable areas;
- `parameters.json` — normalized request and contract/selection metadata;
- `run_identity.json` — normalized analytical identity inputs;
- `execution.json` — execution-only invocation paths/mode, automatic execution details,
  discovery/rejection records and full upstream artifact inventories. It never enters
  the analytical fingerprint;
- `report.md` — Czech cross-domain report covering demographic trends/scenarios,
  financial position and peer context, RUD and conditional fiscal effects, historical
  housing and conditional requirements, consistency results, limitations, unavailable
  areas and provenance.

## Identity and reproduction

The analytical fingerprint depends on the normalized municipality, requested domain
scope, composition contract, selected upstream analytical fingerprints and normalized
analytical file inventories, code and runtime. It is independent of workspace path,
invocation paths, offline/online mode, auto/explicit selection and upstream
`execution.json` metadata. The artifact fingerprint covers every emitted file including
`execution.json`. Composition checkpoint reuse verifies the exact analytical inventory
and hashes; a tampered output or unexpected extra file causes a fresh recomputation of
the same analytical fingerprint. Offline replay over the same validated runs reproduces
identical analytical files; switching mode/path changes only execution metadata.

## Interpretation boundaries

- Additional RUD revenue or fiscal scenario differences are not net municipal fiscal
  benefit, budget forecasts, legal entitlements or guaranteed future legislation.
- Conditional housing requirements are not market demand, financially feasible
  construction, legal development capacity or automatically available unoccupied
  dwellings.
- Peers are descriptive context, not causal controls; cross-domain linkage is
  conditional co-occurrence, not causality or a strategic recommendation.
- Rejected and unavailable findings (`consumption_status` rejected/unavailable,
  `usable=false`) must not be used after composition.
- Composition does not implement spatial capacity, land availability, new analytical
  domains or web publication. Human approval remains pending and separate.
