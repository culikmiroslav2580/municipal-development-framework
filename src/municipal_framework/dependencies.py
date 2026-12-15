"""Shared analytical dependency contracts, validation and discovery.

The autonomous domain workflows keep their own calculations and command-line
entry points.  This module centralises the reusable pieces they need when
one analytical domain consumes another: contract metadata, checkpoint and
analytical-inventory validation, domain detection, safe run discovery and
dependency-graph helpers.  It does not acquire sources or calculate domain
results.
"""
# ruff: noqa: E501

import csv
import hashlib
import json
import re
import unicodedata
from pathlib import Path

from municipal_framework.profile import sha256

ANALYTICAL_CONTRACT_VERSION = "1.0.0"
EXECUTION_METADATA_FILE = "execution.json"
DOMAIN_ORDER = (
    "demography",
    "finance",
    "rud",
    "housing",
    "fiscal",
    "housing-demand",
)
DOMAIN_CONTRACTS = {
    "demography": {
        "analytical_contract_version": "1.0.0",
        "dependencies": (),
        "accepted_states": {
            "complete",
            "complete_with_limitations",
            "complete_with_projection_limitations",
        },
        "description": "Observed population series, reconstruction and cohort projection scenarios.",
    },
    "finance": {
        "analytical_contract_version": "1.0.0",
        "dependencies": (),
        "accepted_states": {"complete", "complete_with_limitations"},
        "description": "Historical municipal budget indicators, peer comparisons and validation.",
    },
    "rud": {
        "analytical_contract_version": "1.0.0",
        "dependencies": (),
        "accepted_states": {"complete", "complete_with_limitations"},
        "description": "Statutory tax-sharing shares, modelled revenue and verified legal periods.",
    },
    "housing": {
        "analytical_contract_version": "1.0.0",
        "dependencies": ("demography",),
        "accepted_states": {"complete", "complete_with_limitations"},
        "description": "Historical housing construction, Census stock and residential development.",
    },
    "fiscal": {
        "analytical_contract_version": "1.0.0",
        "dependencies": ("demography", "finance", "rud"),
        "accepted_states": {"complete", "complete_with_limitations"},
        "description": "Conditional RUD revenue implications of demographic scenarios.",
    },
    "housing-demand": {
        "analytical_contract_version": "1.0.0",
        "dependencies": ("demography", "housing"),
        "accepted_states": {"complete", "complete_with_limitations"},
        "description": "Conditional household, occupied-dwelling and construction requirement scenarios.",
    },
}
DOMAIN_ALIASES = {
    "housing_demand": "housing-demand",
    "housingdemand": "housing-demand",
    "cross-domain": "composition",
}


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_csv(path):
    with Path(path).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def normalized(text):
    return "".join(
        char
        for char in unicodedata.normalize("NFKD", str(text or "").casefold())
        if not unicodedata.combining(char)
    ).strip()


def artifact_fingerprint(files):
    payload = json.dumps(files, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def normalize_domain_name(value):
    text = str(value).strip().casefold().replace("_", "-")
    return DOMAIN_ALIASES.get(text, DOMAIN_ALIASES.get(text.replace("-", ""), text))


def normalize_domains(values, *, default="all"):
    """Return a canonical tuple of requested domains.

    ``values`` may be None, a comma/space separated string or an iterable.
    Duplicates are removed without silently dropping unsupported names.
    """
    if values is None:
        values = default
    if isinstance(values, str):
        raw = [item for item in re.split(r"[,\s]+", values) if item]
    else:
        raw = list(values)
    if not raw:
        raise ValueError("At least one analytical domain must be requested")
    selected = set()
    for item in raw:
        name = normalize_domain_name(item)
        if name == "all":
            selected.update(DOMAIN_ORDER)
            continue
        if name not in DOMAIN_CONTRACTS:
            supported = ", ".join(DOMAIN_ORDER)
            raise ValueError(f"Unsupported analytical domain {item!r}; supported: {supported}")
        selected.add(name)
    return tuple(domain for domain in DOMAIN_ORDER if domain in selected)


def validate_dependency_graph(contracts=None):
    """Validate that domain dependency edges exist and contain no cycle."""
    contracts = contracts or DOMAIN_CONTRACTS
    errors = []
    for kind, spec in contracts.items():
        for dependency in spec.get("dependencies", ()):
            if dependency not in contracts:
                errors.append(
                    {
                        "check": "dependency_graph_unknown_node",
                        "domain": kind,
                        "dependency": dependency,
                    }
                )
    cycle = None
    visiting, visited = [], set()

    def visit(node):
        nonlocal cycle
        if cycle is not None:
            return
        if node in visiting:
            start = visiting.index(node)
            cycle = [*visiting[start:], node]
            return
        if node in visited:
            return
        visiting.append(node)
        for dependency in contracts.get(node, {}).get("dependencies", ()):
            if dependency in contracts:
                visit(dependency)
        visiting.pop()
        visited.add(node)

    for node in contracts:
        visit(node)
    if cycle is not None:
        errors.append({"check": "dependency_graph_cycle", "cycle": cycle})
    return {"status": "passed" if not errors else "failed", "errors": errors, "cycle": cycle}


def dependency_closure(requested, *, contracts=None):
    """Expand requested domains with all recursive analytical dependencies."""
    contracts = contracts or DOMAIN_CONTRACTS
    requested = normalize_domains(requested) if contracts is DOMAIN_CONTRACTS else tuple(requested)
    graph_check = validate_dependency_graph(contracts)
    if graph_check["status"] != "passed":
        raise ValueError(f"Dependency graph is invalid: {graph_check['errors']}")
    selected = set()

    def add(node):
        if node in selected:
            return
        if node not in contracts:
            raise ValueError(f"Unsupported analytical domain: {node}")
        selected.add(node)
        for dependency in contracts[node].get("dependencies", ()):
            add(dependency)

    for kind in requested:
        add(kind)
    ordered = tuple(kind for kind in DOMAIN_ORDER if kind in selected)
    for kind in requested:
        if kind not in ordered:
            ordered = (*ordered, kind)
    return ordered


def topological_order(domains, *, contracts=None):
    """Return dependencies before dependents with deterministic tie-breaking."""
    contracts = contracts or DOMAIN_CONTRACTS
    graph_check = validate_dependency_graph(contracts)
    if graph_check["status"] != "passed":
        raise ValueError(f"Dependency graph is invalid: {graph_check['errors']}")
    remaining = set(domains)
    ordered = []
    order_index = {kind: index for index, kind in enumerate(DOMAIN_ORDER)}

    def sort_key(node):
        return (order_index.get(node, len(order_index)), node)

    while remaining:
        ready = [
            node
            for node in remaining
            if all(
                dependency in ordered or dependency not in remaining
                for dependency in contracts.get(node, {}).get("dependencies", ())
            )
        ]
        if not ready:
            # validate_dependency_graph already reports cycles; this remains a guard
            # for callers that supply a dynamically modified contract mapping.
            raise ValueError(f"Dependency cycle detected among: {sorted(remaining)}")
        chosen = min(ready, key=sort_key)
        ordered.append(chosen)
        remaining.remove(chosen)
    return ordered


def _same_municipality(left, right):
    if not isinstance(left, dict) or not isinstance(right, dict):
        return False
    if not left.get("code") or not right.get("code"):
        return False
    if str(left.get("code")) != str(right.get("code")):
        return False
    for field in ("name", "district"):
        if (
            left.get(field)
            and right.get(field)
            and normalized(left[field]) != normalized(right[field])
        ):
            return False
    return True


def _municipality_from_identity(identity):
    if not isinstance(identity, dict):
        return None
    for container in (identity.get("parameters"), identity.get("request"), identity):
        if isinstance(container, dict):
            municipality = container.get("municipality")
            if isinstance(municipality, dict) and municipality.get("code"):
                return municipality
    return None


def municipality_matches(municipality, query, district=None):
    if not isinstance(municipality, dict) or not municipality.get("code"):
        return False
    if re.fullmatch(r"[0-9]{6}", str(query).strip()):
        if str(municipality.get("code")) != str(query).strip():
            return False
    elif normalized(municipality.get("name")) != normalized(query):
        return False
    if district and normalized(municipality.get("district")) != normalized(district):
        return False
    return True


def demography_contract_mode(result_dir, files=None):
    """Classify a demography output as projection or history-only contract."""
    result_dir = Path(result_dir)
    names = (
        set(files)
        if files is not None
        else {
            path.name for path in result_dir.iterdir() if path.is_file()
        }
        if result_dir.is_dir()
        else set()
    )
    if {"projection.csv", "opening_stock.csv", "projection_groups.csv"} & names:
        return "projection"
    if not {"annual.csv", "validation.json", "run_identity.json"} <= names:
        return None
    annual_path = result_dir / "annual.csv"
    if not annual_path.is_file():
        return None
    header = annual_path.read_text(encoding="utf-8").splitlines()[0]
    if "population" in header and "budget_stage" not in header:
        return "history_only"
    return None


def detect_domain(result_dir, files=None):
    """Detect an autonomous analytical run contract from its output files."""
    result_dir = Path(result_dir)
    names = (
        set(files)
        if files is not None
        else {
            path.name
            for path in result_dir.iterdir()
            if path.is_file()
        }
        if result_dir.is_dir()
        else set()
    )
    if {"manifest.json", "cross_domain_consistency.csv"} <= names:
        return "composition"
    if {"demand_scenarios_annual.csv", "baseline_stock.csv"} <= names:
        return "housing-demand"
    if {
        "effects_summary.csv",
        "sensitivity.csv",
        "tax_base_comparison.csv",
        "constant_population_baseline.csv",
    } <= names:
        return "fiscal"
    if {"annual_construction.csv", "census_dwellings.csv"} <= names:
        return "housing"
    if {"periods.csv", "model_basis.csv"} <= names:
        return "rud"
    if {"projection.csv", "opening_stock.csv", "projection_groups.csv"} <= names:
        return "demography"
    if {"annual.csv", "parameters.json", "validation.json"} <= names:
        annual_path = result_dir / "annual.csv"
        if annual_path.is_file():
            header = annual_path.read_text(encoding="utf-8").splitlines()[0]
            if "budget_stage" in header and "tax_revenue_czk_nominal" in header:
                return "finance"
    if (
        {"annual.csv", "validation.json", "run_identity.json", "evidence.json", "sources.json"}
        <= names
        and "parameters.json" not in names
        and demography_contract_mode(result_dir, names) == "history_only"
    ):
        return "demography"
    return None


def preview_kind(run_dir):
    """Best-effort contract kind preview from checkpoint inventory."""
    run_dir = Path(run_dir)
    checkpoint_path = run_dir / "checkpoint.json"
    if not checkpoint_path.is_file():
        return None
    try:
        checkpoint = read_json(checkpoint_path)
    except (OSError, ValueError, json.JSONDecodeError):
        return None
    files = checkpoint.get("files")
    result_dir = run_dir / str(checkpoint.get("result_directory") or "")
    if not isinstance(files, dict):
        return detect_domain(result_dir) if result_dir.is_dir() else None
    names = set(files)
    if {"manifest.json", "cross_domain_consistency.csv"} <= names:
        return "composition"
    if {"demand_scenarios_annual.csv", "baseline_stock.csv"} <= names:
        return "housing-demand"
    if {"effects_summary.csv", "sensitivity.csv", "tax_base_comparison.csv"} <= names:
        return "fiscal"
    if "annual_construction.csv" in names:
        return "housing"
    if "periods.csv" in names:
        return "rud"
    if {"projection.csv", "opening_stock.csv"} <= names:
        return "demography"
    if {"annual.csv", "parameters.json", "validation.json"} <= names:
        annual_path = result_dir / "annual.csv"
        if annual_path.is_file():
            header = annual_path.read_text(encoding="utf-8").splitlines()[0]
            if "budget_stage" in header:
                return "finance"
    if (
        {"annual.csv", "validation.json", "run_identity.json", "evidence.json", "sources.json"}
        <= names
        and "parameters.json" not in names
        and result_dir.is_dir()
    ):
        mode = demography_contract_mode(result_dir, names)
        if mode == "history_only":
            return "demography"
    return detect_domain(result_dir) if result_dir.is_dir() else None


def discover_run_directories(runs_root, explicit=()):
    """Discover independently consumable checkpoints below ``runs_root``.

    Internal nested workflow runs (for example a housing run's private
    ``demography`` child created under the housing output directory) are not
    independent analytical dependencies.  They are excluded from automatic
    discovery.  An explicitly supplied path is always included so callers can
    still validate or reject it deliberately.
    """
    runs_root = Path(runs_root)
    explicit_paths = {
        Path(path).resolve() for path in explicit if path is not None
    }
    found = set()
    if runs_root.is_dir():
        found.update(path.parent.resolve() for path in runs_root.rglob("checkpoint.json"))
    for path in explicit:
        if path is not None:
            candidate = Path(path).resolve()
            if (candidate / "checkpoint.json").is_file():
                found.add(candidate)
            elif (candidate.parent / "checkpoint.json").is_file():
                found.add(candidate.parent)

    independent, nested = [], []
    stop_parent = runs_root.resolve().parent
    for run_dir in sorted(found, key=lambda item: item.as_posix()):
        nested_inside = False
        ancestor = run_dir.parent
        while ancestor != stop_parent and ancestor != ancestor.parent:
            if (ancestor / "checkpoint.json").is_file():
                nested_inside = True
                break
            if runs_root.is_absolute() and ancestor == runs_root.resolve().parent:
                break
            ancestor = ancestor.parent
        if nested_inside and run_dir not in explicit_paths:
            nested.append(run_dir)
            continue
        independent.append(run_dir)
    return independent, nested


def _verify_checkpoint(run_dir):
    run_dir = Path(run_dir)
    checkpoint_path = run_dir / "checkpoint.json"
    if not checkpoint_path.is_file():
        raise ValueError(f"Run directory lacks checkpoint.json: {run_dir}")
    checkpoint = read_json(checkpoint_path)
    if not checkpoint.get("result_directory"):
        raise ValueError(f"Checkpoint lacks result_directory: {run_dir}")
    result_dir = run_dir / checkpoint["result_directory"]
    if not result_dir.is_dir():
        raise ValueError(f"Checkpoint result directory is missing: {result_dir}")
    files = checkpoint.get("files") or {}
    if not isinstance(files, dict) or not files:
        raise ValueError(f"Checkpoint has no verified output inventory: {run_dir}")
    actual_files = {path.name for path in result_dir.iterdir() if path.is_file()}
    if actual_files != set(files):
        raise ValueError(
            "Run checkpoint inventory differs from result directory "
            f"(unlisted={sorted(actual_files - set(files))}, "
            f"missing={sorted(set(files) - actual_files)}): {run_dir}"
        )
    for name, expected in sorted(files.items()):
        path = result_dir / name
        if not path.is_file():
            raise ValueError(f"Checkpoint output is missing: {path}")
        if sha256(path) != expected:
            raise ValueError(f"Checkpoint output hash differs: {path}")
    if checkpoint.get("artifact_fingerprint"):
        compact = artifact_fingerprint(files)
        spaced = hashlib.sha256(
            json.dumps(files, sort_keys=True).encode("utf-8")
        ).hexdigest()
        if checkpoint["artifact_fingerprint"] not in {compact, spaced}:
            raise ValueError(
                f"Checkpoint artifact fingerprint differs from file inventory: {run_dir}"
            )
    execution_name = checkpoint.get("execution_metadata_file") or EXECUTION_METADATA_FILE
    if checkpoint.get("execution_metadata_file") and execution_name not in files:
        raise ValueError(f"Checkpoint declares missing execution metadata file: {run_dir}")
    expected_analytical = {
        name: digest for name, digest in files.items() if name != execution_name
    }
    analytical_files = checkpoint.get("analytical_files")
    if analytical_files is not None:
        if not isinstance(analytical_files, dict) or analytical_files != expected_analytical:
            raise ValueError(
                "Checkpoint analytical_files differs from verified files excluding "
                f"execution metadata: {run_dir}"
            )
    else:
        analytical_files = expected_analytical
    if not analytical_files:
        raise ValueError(f"Checkpoint has no analytical output files: {run_dir}")
    analytical_fingerprint = checkpoint.get("analytical_fingerprint")
    if analytical_fingerprint and checkpoint.get("fingerprint") and (
        analytical_fingerprint != checkpoint.get("fingerprint")
    ):
        raise ValueError(
            f"Checkpoint analytical fingerprint conflicts with run fingerprint: {run_dir}"
        )
    return checkpoint, result_dir, files, analytical_files, execution_name


def _municipality_identity(kind, result_dir):
    candidates = []
    for name in ("parameters.json", "scenario_parameters.json", "validation.json", "evidence.json"):
        path = result_dir / name
        if path.is_file():
            try:
                payload = read_json(path)
            except (OSError, ValueError, json.JSONDecodeError):
                continue
            if isinstance(payload, dict) and isinstance(payload.get("municipality"), dict):
                candidates.append((name, payload["municipality"]))
    identity_path = result_dir / "run_identity.json"
    if identity_path.is_file():
        try:
            identity = read_json(identity_path)
        except (OSError, ValueError, json.JSONDecodeError):
            identity = None
        municipality = _municipality_from_identity(identity)
        if municipality:
            candidates.append(("run_identity.json", municipality))
    if not candidates:
        raise ValueError(f"{kind} run lacks municipality identity")
    primary_name, primary = candidates[0]
    if not primary.get("code"):
        raise ValueError(f"{kind} run {primary_name} lacks municipality code")
    for name, other in candidates[1:]:
        if not other.get("code"):
            raise ValueError(f"{kind} run {name} lacks municipality code")
        if not _same_municipality(primary, other):
            raise ValueError(
                f"{kind} run municipality in {name} differs from {primary_name}"
            )
    return primary


def _validate_history_demography_candidate(run_dir, runs_root=None):
    run_dir = Path(run_dir)
    checkpoint, result_dir, files, analytical_files, execution_name = _verify_checkpoint(run_dir)
    required = {
        "annual.csv",
        "validation.json",
        "evidence.json",
        "run_identity.json",
        "sources.json",
    }
    missing = required - set(files)
    if missing:
        raise ValueError(
            f"History-only demography run lacks required outputs {sorted(missing)}: {run_dir}"
        )
    state = checkpoint.get("state")
    accepted = DOMAIN_CONTRACTS["demography"]["accepted_states"]
    if state not in accepted:
        raise ValueError(f"History-only demography run state {state!r} is not reusable: {run_dir}")
    validation = read_json(result_dir / "validation.json")
    if validation.get("status") not in accepted:
        raise ValueError(
            "History-only demography validation status "
            f"{validation.get('status')!r} is not accepted: {run_dir}"
        )
    if validation.get("status") != state:
        raise ValueError(
            f"History-only demography checkpoint state {state!r} conflicts with validation status: {run_dir}"
        )
    identity = read_json(result_dir / "run_identity.json")
    request = identity.get("request") if isinstance(identity, dict) else None
    if not isinstance(request, dict) or not isinstance(request.get("municipality"), dict):
        raise ValueError(f"History-only demography run identity lacks request contract: {run_dir}")
    if request.get("horizon") is not None:
        raise ValueError(
            "History-only demography run identity declares a projection horizon without projection outputs: "
            f"{run_dir}"
        )
    try:
        request_first = int(request["first"])
        request_last = int(request["last"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(
            f"History-only demography run lacks supported request years: {run_dir}"
        ) from error
    if request_first > request_last:
        raise ValueError(f"History-only demography request first exceeds last: {run_dir}")
    municipality = _municipality_identity("demography", result_dir)
    if not _same_municipality(request["municipality"], municipality):
        raise ValueError(f"History-only demography municipality identity differs: {run_dir}")
    evidence = read_json(result_dir / "evidence.json")
    evidence_municipality = evidence.get("municipality") if isinstance(evidence, dict) else None
    if not _same_municipality(evidence_municipality, municipality):
        raise ValueError(f"History-only demography evidence municipality differs: {run_dir}")
    sources = read_json(result_dir / "sources.json")
    if not isinstance(sources.get("verified_objects"), dict):
        raise ValueError(f"History-only demography sources.json lacks verified_objects: {run_dir}")
    annual = read_csv(result_dir / "annual.csv")
    if not annual or "year" not in annual[0] or "population" not in annual[0]:
        raise ValueError(f"History-only demography annual.csv uses unsupported contract: {run_dir}")
    observed = {}
    for row in annual:
        year_raw = (row.get("year") or "").strip()
        population_raw = (row.get("population") or "").strip()
        if not year_raw.isdigit() or not population_raw:
            continue
        try:
            value = float(population_raw)
        except ValueError as error:
            raise ValueError(f"Invalid demography annual population: {population_raw}") from error
        if value < 0:
            raise ValueError(f"Negative demography annual population: {run_dir}")
        observed[int(year_raw)] = value
    if not observed:
        raise ValueError(f"History-only demography run has no usable observed population: {run_dir}")
    closing_year = max(observed)
    opening_year = closing_year
    candidate = {
        "kind": "demography",
        "path": run_dir,
        "result_dir": result_dir,
        "checkpoint": checkpoint,
        "validation": validation,
        "evidence": evidence,
        "parameters": {},
        "identity": identity,
        "sources": sources,
        "municipality": municipality,
        "fingerprint": checkpoint.get("analytical_fingerprint") or checkpoint.get("fingerprint"),
        "state": state,
        "validation_status": validation.get("status"),
        "files": files,
        "analytical_files": analytical_files,
        "analytical_files_contract": (
            "checkpoint_analytical_files_excluding_execution_metadata"
            if checkpoint.get("analytical_files") is not None
            else "legacy_checkpoint_files_excluding_execution_metadata"
        ),
        "artifact_files": files,
        "execution_metadata_file": execution_name,
        "projection_available": False,
        "request_first": request_first,
        "request_last": request_last,
        "opening_year": opening_year,
        "closing_year": closing_year,
        "end_year": None,
        "observed_population_by_year": observed,
        "observed_population_territorial_break": {
            int(row["year"]): str(row.get("territorial_break", "")).strip().casefold()
            in {"true", "1", "yes", "y"}
            for row in annual
            if str(row.get("year", "")).isdigit()
        },
        "observed_years": sorted(observed),
    }
    return candidate


def _validate_composite(kind, run_dir, checkpoint, result_dir, files):
    if kind == "fiscal":
        from municipal_framework import fiscal_scenarios as contract

        required = set(contract.ANALYTICAL_OUTPUT_FILES)
        dependency_kinds = ("demography", "finance", "rud")
        expected_deps = set(dependency_kinds)
    else:
        from municipal_framework import housing_demand as contract

        required = set(contract.ANALYTICAL_OUTPUT_FILES)
        dependency_kinds = ("demography", "housing")
        expected_deps = set(dependency_kinds)
    missing = required - set(files)
    if missing:
        raise ValueError(f"{kind} run lacks required analytical outputs {sorted(missing)}")
    allowed = required | {EXECUTION_METADATA_FILE}
    extras = set(files) - allowed
    if extras:
        raise ValueError(f"{kind} run has unsupported output files {sorted(extras)}")
    state = checkpoint.get("state")
    accepted = DOMAIN_CONTRACTS[kind]["accepted_states"]
    if state not in accepted:
        raise ValueError(f"{kind} run state {state!r} is not reusable")
    validation = read_json(result_dir / "validation.json")
    if validation.get("status") not in accepted:
        raise ValueError(
            f"{kind} run validation status {validation.get('status')!r} is not accepted"
        )
    if validation.get("status") != state:
        raise ValueError(
            f"{kind} checkpoint state {state!r} conflicts with validation status "
            f"{validation.get('status')!r}"
        )
    evidence = read_json(result_dir / "evidence.json")
    if evidence.get("status") not in (None, state):
        raise ValueError(
            f"{kind} evidence status {evidence.get('status')!r} conflicts with checkpoint state"
        )
    parameters = read_json(result_dir / "parameters.json")
    municipality = _municipality_identity(kind, result_dir)
    for name, payload in (
        ("parameters.json", parameters),
        ("validation.json", validation),
        ("evidence.json", evidence),
    ):
        other = payload.get("municipality") if isinstance(payload, dict) else None
        if not isinstance(other, dict) or not _same_municipality(other, municipality):
            raise ValueError(f"{kind} run {name} municipality identity mismatch")
    dependencies = _recorded_dependencies(kind, parameters, result_dir)
    if not expected_deps <= set(dependencies):
        raise ValueError(
            f"{kind} run lacks dependency identity for {sorted(expected_deps - set(dependencies))}"
        )
    scope = {}
    if kind == "fiscal":
        try:
            scope["first_fiscal_year"] = int(parameters["first_fiscal_year"])
            scope["last_fiscal_year"] = int(parameters["last_fiscal_year"])
            scope["tax_base_year"] = int(parameters["tax_base_year"])
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"Fiscal run lacks supported horizon/contract fields: {run_dir}") from error
        if scope["first_fiscal_year"] > scope["last_fiscal_year"]:
            raise ValueError(f"Fiscal run has invalid fiscal years: {run_dir}")
        scope["requested_to"] = parameters.get("requested_to")
        scope["horizon_clipped"] = bool(parameters.get("horizon_clipped_to_requested_to"))
        validation_years = validation.get("years")
        if isinstance(validation_years, dict):
            for key in ("first_fiscal_year", "last_fiscal_year", "tax_base_year"):
                if validation_years.get(key) is not None and int(validation_years[key]) != scope[key]:
                    raise ValueError(f"Fiscal validation {key} differs from parameters: {run_dir}")
    else:
        try:
            scope["opening_year"] = int(parameters["opening_year"])
            scope["horizon_year"] = int(parameters["horizon_year"])
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(
                f"Housing-demand run lacks supported horizon/contract fields: {run_dir}"
            ) from error
        if scope["opening_year"] >= scope["horizon_year"]:
            raise ValueError(f"Housing-demand run has invalid opening/horizon years: {run_dir}")
        scope["requested_to"] = parameters.get("requested_to")
        scope["horizon_clipped"] = bool(parameters.get("horizon_clipped"))
    sources = read_json(result_dir / "sources.json") if (result_dir / "sources.json").is_file() else {}
    candidate = {
        "kind": kind,
        "path": Path(run_dir),
        "result_dir": result_dir,
        "checkpoint": checkpoint,
        "validation": validation,
        "evidence": evidence,
        "parameters": parameters,
        "identity": read_json(result_dir / "run_identity.json"),
        "sources": sources,
        "municipality": municipality,
        "fingerprint": checkpoint.get("analytical_fingerprint") or checkpoint.get("fingerprint"),
        "state": state,
        "validation_status": validation.get("status"),
        "dependencies_recorded": dependencies,
        "contract_version": DOMAIN_CONTRACTS[kind]["analytical_contract_version"],
    }
    candidate.update(scope)
    return candidate


def _recorded_dependencies(kind, parameters, result_dir):
    """Normalize recorded upstream dependency fingerprints for composite runs."""
    recorded = {}
    if kind == "fiscal":
        dependencies_payload = parameters.get("dependencies") or {}
        for name, item in dependencies_payload.items():
            if not isinstance(item, dict):
                continue
            selected = item.get("selected") if isinstance(item.get("selected"), dict) else item
            if selected.get("fingerprint"):
                recorded[name] = selected["fingerprint"]
    elif kind == "housing-demand":
        for name, item in (parameters.get("dependencies") or {}).items():
            if isinstance(item, dict) and item.get("fingerprint"):
                recorded[name] = item["fingerprint"]
            elif isinstance(item, str):
                recorded[name] = item
    if not recorded:
        identity_path = result_dir / "run_identity.json"
        if identity_path.is_file():
            identity = read_json(identity_path)
            dependencies = identity.get("dependencies") or identity.get("dependency") or {}
            for name, item in dependencies.items():
                if isinstance(item, dict) and item.get("fingerprint"):
                    recorded[name] = item["fingerprint"]
    if not recorded:
        sources_path = result_dir / "sources.json"
        if sources_path.is_file():
            sources = read_json(sources_path)
            for name, item in (sources.get("dependency_fingerprints") or {}).items():
                if isinstance(item, dict) and item.get("fingerprint"):
                    recorded[name] = item["fingerprint"]
                elif isinstance(item, str):
                    recorded[name] = item
    return recorded


def _scope_for(kind, candidate, parameters, validation, identity):
    scope = {}
    if kind == "demography":
        scope.update(
            projection_available=bool(candidate.get("projection_available", True)),
            request_first=candidate.get("request_first"),
            request_last=candidate.get("request_last"),
            opening_year=candidate.get("opening_year"),
            closing_year=candidate.get("closing_year"),
            end_year=candidate.get("end_year"),
            observed_years=sorted(candidate.get("observed_years") or []),
        )
    elif kind == "finance":
        scope.update(
            request_first=candidate.get("request_first"),
            request_last=candidate.get("request_last"),
            price_base_year=candidate.get("price_base_year"),
            latest_actual_year=candidate.get("latest_actual_year"),
        )
    elif kind == "rud":
        scope.update(
            request_first=candidate.get("request_first"),
            request_last=candidate.get("request_last"),
            as_of_date=(identity.get("request") or {}).get("as_of_date"),
            latest_period=candidate.get("latest_period", {}).get("period_id"),
            verified_period_count=len(candidate.get("periods", [])),
            period_count=len(candidate.get("periods", [])),
            verification_status=candidate.get("verification_status"),
        )
    elif kind == "housing":
        scope.update(
            first_year=candidate.get("first_year"),
            last_year=candidate.get("last_year"),
        )
    elif kind == "fiscal":
        scope.update(
            first_fiscal_year=candidate.get("first_fiscal_year"),
            last_fiscal_year=candidate.get("last_fiscal_year"),
            tax_base_year=candidate.get("tax_base_year"),
            requested_to=candidate.get("requested_to"),
            horizon_clipped=candidate.get("horizon_clipped"),
        )
    elif kind == "housing-demand":
        scope.update(
            opening_year=candidate.get("opening_year"),
            horizon_year=candidate.get("horizon_year"),
            requested_to=candidate.get("requested_to"),
            horizon_clipped=candidate.get("horizon_clipped"),
        )
    return scope


def validate_candidate(run_dir, runs_root=None):
    """Validate a run checkpoint and normalize its analytical contract."""
    run_dir = Path(run_dir).resolve()
    run_dir = Path(run_dir)
    kind = preview_kind(run_dir)
    if kind is None:
        checkpoint, result_dir, files, analytical_files, execution_name = _verify_checkpoint(
            run_dir
        )
        kind = detect_domain(result_dir, files)
        if kind is None:
            raise ValueError(f"Run is not a supported analytical dependency: {run_dir}")
    else:
        checkpoint, result_dir, files, analytical_files, execution_name = _verify_checkpoint(
            run_dir
        )
    if kind == "composition":
        raise ValueError(f"Composition output is not an independent analytical dependency: {run_dir}")
    if kind not in DOMAIN_CONTRACTS:
        raise ValueError(f"Run is not a supported analytical dependency: {run_dir}")
    if kind == "housing":
        from municipal_framework import housing_demand

        candidate = housing_demand._validate_housing_candidate(run_dir, runs_root)
    elif kind == "demography":
        mode = demography_contract_mode(
            result_dir, files
        )
        if mode == "history_only":
            candidate = _validate_history_demography_candidate(run_dir, runs_root)
        else:
            from municipal_framework import housing_demand

            candidate = housing_demand._validate_demography_candidate(run_dir, runs_root)
            candidate["projection_available"] = True
            if isinstance(candidate.get("identity"), dict):
                request = candidate["identity"].get("request") or {}
                candidate["request_first"] = request.get("first")
                candidate["request_last"] = request.get("last")
            candidate["observed_years"] = sorted(
                {
                    int(row["year"])
                    for row in read_csv(result_dir / "annual.csv")
                    if str(row.get("year", "")).isdigit()
                    and (row.get("population") or "").strip()
                }
            )
    elif kind in {"finance", "rud"}:
        from municipal_framework import fiscal_scenarios

        candidate = fiscal_scenarios._validate_candidate(run_dir, runs_root)
        if candidate["kind"] != kind:
            raise ValueError(f"Run contract kind differs from detected kind: {run_dir}")
    else:
        candidate = _validate_composite(kind, run_dir, checkpoint, result_dir, files)
        candidate["analytical_fingerprint"] = checkpoint.get("analytical_fingerprint") or candidate[
            "fingerprint"
        ]
        candidate["artifact_fingerprint"] = checkpoint.get("artifact_fingerprint") or artifact_fingerprint(
            files
        )
    # Verify common analytical identity / inventory fields irrespective of domain validator.
    if candidate.get("analytical_files") is not None and candidate["analytical_files"] != analytical_files:
        raise ValueError(
            f"{kind} analytical inventory differs from verified checkpoint inventory: {run_dir}"
        )
    if checkpoint.get("analytical_files") is not None and checkpoint["analytical_files"] != analytical_files:
        raise ValueError(f"{kind} checkpoint analytical_files inventory is invalid: {run_dir}")
    analytical_fp = checkpoint.get("analytical_fingerprint") or checkpoint.get("fingerprint")
    if not analytical_fp:
        raise ValueError(f"{kind} checkpoint lacks analytical identity: {run_dir}")
    if candidate.get("fingerprint") and candidate["fingerprint"] != analytical_fp:
        raise ValueError(
            f"{kind} candidate fingerprint differs from checkpoint analytical identity: {run_dir}"
        )
    candidate.setdefault("analytical_fingerprint", analytical_fp)
    candidate["analytical_files"] = analytical_files
    candidate["analytical_files_contract"] = (
        "checkpoint_analytical_files_excluding_execution_metadata"
        if checkpoint.get("analytical_files") is not None
        else "legacy_checkpoint_files_excluding_execution_metadata"
    )
    candidate["artifact_files"] = files
    candidate["execution_metadata_file"] = execution_name
    candidate["files"] = files
    candidate["fingerprint"] = analytical_fp
    candidate["artifact_fingerprint"] = checkpoint.get("artifact_fingerprint") or artifact_fingerprint(
        files
    )
    supported_version = DOMAIN_CONTRACTS[kind]["analytical_contract_version"]
    declared_versions = []
    for payload in (
        checkpoint,
        candidate.get("identity") or {},
        candidate.get("parameters") or {},
    ):
        if isinstance(payload, dict):
            for key in ("contract_version", "analytical_contract_version"):
                if payload.get(key) is not None:
                    declared_versions.append(str(payload[key]))
    unsupported = sorted({value for value in declared_versions if value != supported_version})
    if unsupported:
        raise ValueError(
            f"{kind} run declares unsupported analytical contract version {unsupported}: {run_dir}"
        )
    candidate["contract_version"] = supported_version
    candidate["contract_dependencies"] = tuple(DOMAIN_CONTRACTS[kind]["dependencies"])
    if not isinstance(candidate.get("sources"), dict):
        sources_path = result_dir / "sources.json"
        candidate["sources"] = read_json(sources_path) if sources_path.is_file() else {}
    if "parameters" not in candidate:
        parameters_path = result_dir / "parameters.json"
        candidate["parameters"] = read_json(parameters_path) if parameters_path.is_file() else {}
    if "evidence" not in candidate:
        evidence_path = result_dir / "evidence.json"
        candidate["evidence"] = read_json(evidence_path) if evidence_path.is_file() else {}
    if "identity" not in candidate:
        identity_path = result_dir / "run_identity.json"
        candidate["identity"] = read_json(identity_path) if identity_path.is_file() else {}
    if "validation" not in candidate:
        candidate["validation"] = read_json(result_dir / "validation.json")
    if not isinstance(candidate.get("municipality"), dict) or not candidate["municipality"].get("code"):
        candidate["municipality"] = _municipality_identity(kind, result_dir)
    candidate["domain_scope"] = _scope_for(
        kind,
        candidate,
        candidate["parameters"],
        candidate["validation"],
        candidate["identity"],
    )
    return candidate


def candidate_summary(candidate):
    summary = {
        "kind": candidate["kind"],
        "contract_version": candidate.get("contract_version"),
        "result_directory": candidate["checkpoint"].get("result_directory"),
        "analytical_fingerprint": candidate.get("analytical_fingerprint")
        or candidate.get("fingerprint"),
        "state": candidate.get("state"),
        "validation_status": candidate.get("validation_status"),
        "municipality": candidate.get("municipality"),
    }
    summary.update(candidate.get("domain_scope") or _scope_for(
        candidate["kind"],
        candidate,
        candidate.get("parameters") or {},
        candidate.get("validation") or {},
        candidate.get("identity") or {},
    ))
    return summary
