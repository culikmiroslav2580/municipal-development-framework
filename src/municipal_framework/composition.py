"""Composable cross-domain municipal analysis over validated autonomous runs.

This module composes existing domain workflows without reimplementing their
analytics.  It resolves dependency graphs, validates and selects compatible
runs, may acquire missing dependencies by calling the standard domain runners,
checks cross-domain comparability, and writes one reproducible consolidated
manifest, evidence package, consistency table and Czech report.
"""
# ruff: noqa: E501

import copy
import csv
import hashlib
import json
import logging
import platform
import re
from collections import defaultdict
from datetime import date
from importlib.metadata import version
from math import isclose, isfinite
from pathlib import Path

from municipal_framework import dependencies
from municipal_framework.dependencies import read_csv, read_json
from municipal_framework.profile import sha256


def _read_csv_optional(path):
    path = Path(path)
    return read_csv(path) if path.is_file() else []


LOG = logging.getLogger(__name__)
EXECUTION_METADATA_FILE = "execution.json"
ANALYTICAL_OUTPUT_FILES = {
    "manifest.json",
    "domain_summary.csv",
    "cross_domain_consistency.csv",
    "scenario_linkage.csv",
    "integrated_indicators.csv",
    "evidence.json",
    "validation.json",
    "parameters.json",
    "sources.json",
    "run_identity.json",
    "report.md",
}
REQUIRED_OUTPUT_FILES = ANALYTICAL_OUTPUT_FILES | {EXECUTION_METADATA_FILE}
ACCEPTED_COMPOSITION_STATES = {"complete", "complete_with_limitations", "partial_failure"}
COMPOSITION_CONTRACT = {
    "name": "municipal-cross-domain-composition",
    "version": "1.0.0",
    "dependency_contract_versions": {
        kind: spec["analytical_contract_version"]
        for kind, spec in dependencies.DOMAIN_CONTRACTS.items()
    },
}
DEFAULT_LIMITATIONS = [
    "cross_domain_findings_are_consistency_and_conditional_cooccurrence_not_causality",
    "cross_domain_peers_are_descriptive_context_not_controls",
    "conditional_scenario_results_are_not_forecasts_or_legal_entitlements",
    "no_spatial_capacity_land_availability_or_web_publication",
    "publication_approval_remains_pending",
]
CONSISTENCY_FIELDS = (
    "check_id",
    "domains",
    "comparison",
    "status",
    "is_contradiction",
    "reference_dates",
    "checked_years",
    "comparable_years",
    "skipped_years",
    "mismatch_count",
    "policy",
    "detail",
)
DOMAIN_SUMMARY_FIELDS = (
    "domain",
    "role",
    "selection",
    "status",
    "contract_version",
    "analytical_fingerprint",
    "artifact_fingerprint",
    "analytical_inventory_sha256",
    "horizon_start",
    "horizon_end",
    "scope_coverage_status",
    "financial_scope_kind",
    "requested_first",
    "requested_through",
    "actual_years",
    "omitted_requested_years",
    "unsupported_requested_years",
    "peer_scope_status",
    "dependency_fingerprints",
    "findings_count",
    "usable_findings_count",
    "rejected_findings_count",
    "unavailable_findings_count",
    "issues_count",
    "limitations_count",
    "unavailable_areas",
)
SCENARIO_LINKAGE_FIELDS = (
    "scenario",
    "opening_year",
    "horizon_year",
    "demography_opening_population",
    "demography_horizon_population",
    "fiscal_population_input",
    "fiscal_tax_base_year",
    "fiscal_cumulative_demographic_effect_czk",
    "fiscal_cumulative_effect_lower_czk",
    "fiscal_cumulative_effect_upper_czk",
    "fiscal_summary_status",
    "housing_demand_baseline_scenario_id",
    "housing_demand_horizon_population",
    "housing_demand_horizon_households",
    "housing_demand_horizon_occupied_dwellings",
    "housing_demand_additional_occupied_requirement",
    "housing_demand_cumulative_gross_new_construction",
    "housing_demand_required_average_annual_construction",
    "housing_demand_required_average_annual_intensity_per_1000_population",
    "housing_demand_historical_mean_annual_completions",
    "housing_demand_historical_mean_intensity_per_1000",
    "housing_demand_summary_status",
    "housing_demand_finding_id",
    "conditionality",
    "interpretation_boundary",
)
INDICATOR_FIELDS = (
    "indicator_id",
    "domain",
    "metric",
    "year",
    "scenario",
    "value",
    "unit",
    "status",
    "consumption_status",
    "usable",
    "evidence_id",
    "reference_file",
    "reference_run_fingerprint",
)


def _json_ready(value):
    if isinstance(value, dict):
        return {str(key): _json_ready(item) for key, item in value.items()}
    if isinstance(value, set):
        return [_json_ready(item) for item in sorted(value)]
    if isinstance(value, (list, tuple)):
        return [_json_ready(item) for item in value]
    if isinstance(value, Path):
        return value.as_posix()
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            return None
        return value
    return value


def _write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(_json_ready(value), ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _write_csv(path, rows, fields):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(fields), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            output = {}
            for field in fields:
                value = row.get(field)
                if isinstance(value, (dict, list, tuple, set)):
                    value = json.dumps(_json_ready(value), ensure_ascii=False, sort_keys=True)
                elif value is None:
                    value = ""
                output[field] = value
            writer.writerow(output)


def _execution_path(path):
    if path is None:
        return None
    resolved = Path(path).resolve()
    try:
        return resolved.relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return resolved.as_posix()


def _sanitize_reason(message, runs_root):
    text = str(message)
    for value in {
        str(runs_root),
        str(Path(runs_root).resolve()),
    }:
        if value and value != ".":
            text = text.replace(value, "runs")
    return text


def _float(value):
    if value in (None, ""):
        return None
    try:
        number = float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return number


def _int(value):
    if value in (None, ""):
        return None
    try:
        return int(float(str(value)))
    except (TypeError, ValueError):
        return None


def _is_true(value):
    return str(value).strip().casefold() in {"true", "1", "yes", "y"}


def _close(left, right):
    return isclose(left, right, rel_tol=1e-9, abs_tol=1e-6)


def _inventory_digest(files):
    payload = json.dumps(files, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _recorded_dependency_fingerprints(candidate):
    kind = candidate["kind"]
    parameters = candidate.get("parameters") or {}
    recorded = {}
    if kind == "fiscal":
        for name, item in (parameters.get("dependencies") or {}).items():
            if not isinstance(item, dict):
                continue
            selected = item.get("selected") if isinstance(item.get("selected"), dict) else item
            if selected.get("fingerprint"):
                recorded[name] = selected["fingerprint"]
    elif kind == "housing-demand":
        for name, item in (parameters.get("dependencies") or {}).items():
            if isinstance(item, dict) and item.get("fingerprint"):
                recorded[name] = item["fingerprint"]
    if not recorded:
        record = dependencies._recorded_dependencies(
            kind, parameters, candidate.get("result_dir")
        )
        if kind == "housing":
            # The housing workflow records its internal demography dependency.
            for name, item in record.items():
                recorded[name] = item
    return recorded


def _domain_contract_version(candidate):
    return candidate.get("contract_version") or dependencies.DOMAIN_CONTRACTS[
        candidate["kind"]
    ]["analytical_contract_version"]


def _validate_explicit(kind, path):
    path = Path(path)
    if not path.is_dir():
        raise ValueError(f"Explicit {kind} run directory does not exist: {path}")
    try:
        candidate = dependencies.validate_candidate(path)
    except (ValueError, KeyError, OSError, json.JSONDecodeError) as error:
        raise ValueError(
            f"Explicit {kind} run is not a valid reusable dependency: {error}"
        ) from error
    if candidate["kind"] != kind:
        raise ValueError(
            f"Explicit {kind} override is a {candidate['kind']} run: {path}"
        )
    return candidate


def _scan_catalog(runs_root, query, district, explicit_candidates, rejected):
    candidates = defaultdict(list)
    explicit_paths = {str(candidate["path"].resolve()) for candidate in explicit_candidates}
    directories, nested = dependencies.discover_run_directories(runs_root)
    for run_dir in directories:
        if str(run_dir.resolve()) in explicit_paths:
            # Explicit candidates were validated separately and are registered below.
            continue
        preview = dependencies.preview_kind(run_dir)
        if preview == "composition":
            continue
        try:
            candidate = dependencies.validate_candidate(run_dir)
        except (ValueError, KeyError, OSError, json.JSONDecodeError) as error:
            message = str(error)
            label = run_dir.as_posix()
            for value in {str(run_dir), str(Path(run_dir).resolve())}:
                message = message.replace(value, label)
            rejected.append(
                {
                    "path": dependencies._run_label(run_dir, runs_root)
                    if hasattr(dependencies, "_run_label")
                    else _execution_path(run_dir),
                    "kind": preview,
                    "reason": message,
                }
            )
            continue
        if not dependencies.municipality_matches(candidate["municipality"], query, district):
            continue
        candidates[candidate["kind"]].append(candidate)
    for candidate in explicit_candidates:
        candidates[candidate["kind"]].append(candidate)
    # Ambiguous municipality names are rejected before any acquisition or output.
    codes = {}
    for kind_candidates in candidates.values():
        for candidate in kind_candidates:
            municipality = candidate["municipality"]
            codes.setdefault(str(municipality["code"]), municipality)
    if (
        len(codes) > 1
        and district is None
        and not re.fullmatch(r"[0-9]{6}", str(query).strip())
    ):
        details = ", ".join(
            f"{item.get('name')} ({item.get('district')}, {item.get('code')})"
            for item in sorted(codes.values(), key=lambda value: str(value.get("code")))[:10]
        )
        raise ValueError(
            f"Municipality {query!r} matches multiple places: {details}; specify district or code"
        )
    return candidates, nested


def _rank_demography(candidate, requested_to):
    from municipal_framework import fiscal_scenarios

    return fiscal_scenarios._demography_rank(candidate, requested_to)


def _rank_finance(candidate):
    from municipal_framework import fiscal_scenarios

    return fiscal_scenarios._finance_rank(candidate)


def _rank_rud(candidate):
    from municipal_framework import fiscal_scenarios

    baseline_period = candidate.get("baseline_period") or candidate.get("latest_period")
    if baseline_period is None:
        return (0, "", str(candidate.get("analytical_fingerprint")))
    return fiscal_scenarios._rud_rank(candidate, baseline_period)


def _rank_housing(candidate):
    compatibility = candidate.get("coverage_compatibility") or {}
    breaks = len(compatibility.get("bridge_territorial_break_years") or []) + len(
        compatibility.get("bridge_method_break_years") or []
    )
    return (
        1 if compatibility.get("status") == "consistent" else 0,
        1 if candidate["state"] == "complete" else 0,
        -breaks,
        candidate["last_year"],
        str(candidate["fingerprint"]),
    )


def _rank_composite(candidate):
    return (
        1 if candidate["state"] == "complete" else 0,
        str(candidate.get("analytical_fingerprint")),
    )


def _effective_horizon(selected, requested_to):
    demography = selected.get("demography")
    if demography is None or not demography.get("projection_available", True):
        return None
    end_year = demography.get("end_year")
    if end_year is None:
        return None
    return min(int(requested_to), end_year) if requested_to is not None else end_year


def _normalize_population_targets(population_targets):
    if population_targets is None:
        return None
    if not isinstance(population_targets, (list, tuple)):
        raise ValueError("population_targets must be a list")
    normalized = []
    for index, entry in enumerate(population_targets):
        if isinstance(entry, dict):
            target = entry.get("population", entry.get("target"))
            label = entry.get("label", f"target_{index + 1}")
        else:
            target = entry
            label = f"target_{index + 1}"
        if (
            not isinstance(target, (int, float))
            or isinstance(target, bool)
            or not isfinite(float(target))
            or float(target) <= 0
        ):
            raise ValueError(f"Population target {label!r} must be positive")
        normalized.append({"label": str(label), "population": float(target)})
    return normalized


def _requested_assumptions(options):
    expected = copy.deepcopy(options.get("assumptions") or {})
    targets = options.get("normalized_population_targets")
    if targets is None:
        if "population_targets" in expected:
            targets = _normalize_population_targets(expected.get("population_targets"))
        else:
            targets = []
    expected.pop("population_targets", None)
    return expected, copy.deepcopy(targets)


def _assumptions_match(candidate, options):
    expected, targets = _requested_assumptions(options)
    parameters = candidate.get("parameters") or {}
    candidate_targets = parameters.get("population_targets")
    if candidate_targets is None:
        candidate_targets = (
            parameters.get("normalized_assumptions") or {}
        ).get("population_targets", [])
    try:
        candidate_targets = _normalize_population_targets(candidate_targets or [])
    except ValueError:
        return False
    if candidate_targets != targets:
        return False
    if not expected:
        return True
    normalized_assumptions = parameters.get("normalized_assumptions")
    if not isinstance(normalized_assumptions, dict):
        return False

    def subset(expected_value, actual):
        if isinstance(expected_value, dict):
            return isinstance(actual, dict) and all(
                key in actual and subset(value, actual[key])
                for key, value in expected_value.items()
            )
        if isinstance(expected_value, list):
            return expected_value == actual
        return expected_value == actual

    return subset(expected, normalized_assumptions)


def _normalized_date_text(value):
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value.isoformat()
    text = str(value).strip()
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError as error:
        raise ValueError(f"As-of date must be an ISO date YYYY-MM-DD: {value!r}") from error


def _normalized_peer_request(options):
    from municipal_framework import finance as finance_module

    normalized = finance_module.normalize_peer_request(
        options.get("peers", "auto"),
        options.get("peer_min"),
        options.get("peer_max"),
    )
    if normalized.get("mode") == "explicit":
        normalized = {
            **normalized,
            "tokens": sorted(normalized.get("tokens", []), key=lambda item: item.casefold()),
        }
    return normalized


def _declared_observation_window(kind, candidate):
    if candidate is None:
        return None, None
    if kind == "demography":
        first = candidate.get("request_first")
        last = candidate.get("request_last")
        if first is None or last is None:
            request = ((candidate.get("identity") or {}).get("request") or {})
            first = request.get("first")
            last = request.get("last")
        return _int(first), _int(last)
    if kind == "finance":
        return _int(candidate.get("request_first")), _int(candidate.get("request_last"))
    if kind == "housing":
        return _int(candidate.get("first_year")), _int(candidate.get("last_year"))
    if kind == "rud":
        request = ((candidate.get("identity") or {}).get("request") or {})
        return _int(request.get("first")), _int(request.get("last"))
    return None, None


def _domain_default_window(kind):
    today = date.today()
    if kind == "demography":
        return 2000, today.year - 1
    if kind == "finance":
        return 2010, today.year - 1
    if kind == "housing":
        return 2010, min(today.year - 1, 2025)
    if kind == "rud":
        return 2024, today.year
    return None, None


def _years_between(first, through):
    if first is None or through is None or first > through:
        return []
    return list(range(int(first), int(through) + 1))


def _rud_earliest_supported_year(candidate):
    if candidate is not None:
        parameters = candidate.get("parameters") or {}
        years = [
            _int(regime.get("allocation_year"))
            for regime in parameters.get("regimes", []) or []
            if isinstance(regime, dict)
        ]
        years = [year for year in years if year is not None]
        if years:
            return min(years)
        validation = candidate.get("validation") or {}
        configured = validation.get("configured_legal_coverage") or {}
        intervals = configured.get("coverage_intervals") if isinstance(configured, dict) else None
        if isinstance(intervals, list) and intervals:
            year = _int(str(intervals[0].get("start") or "")[:4])
            if year is not None:
                return year
    return 2023


def _actual_observation_years(kind, candidate):
    """Return actual usable observation coverage from the selected domain run."""
    result_dir = candidate["result_dir"]
    if kind == "demography":
        observed = candidate.get("observed_years")
        if observed is not None:
            return sorted(int(year) for year in observed)
        return sorted(
            {
                int(row["year"])
                for row in _read_csv_optional(result_dir / "annual.csv")
                if str(row.get("year", "")).isdigit()
                and (row.get("population") or "").strip()
            }
        )
    if kind == "finance":
        years = set()
        for row in _read_csv_optional(result_dir / "annual.csv"):
            if row.get("budget_stage") != "actual":
                continue
            year = _int(row.get("year"))
            if year is None:
                continue
            if (
                row.get("tax_revenue_czk_nominal") in (None, "")
                and row.get("total_revenue_czk_nominal") in (None, "")
            ):
                continue
            try:
                if row.get("tax_revenue_czk_nominal") not in (None, ""):
                    float(row["tax_revenue_czk_nominal"])
                if row.get("total_revenue_czk_nominal") not in (None, ""):
                    float(row["total_revenue_czk_nominal"])
            except ValueError:
                continue
            years.add(year)
        return sorted(years)
    if kind == "housing":
        code = str(candidate["municipality"]["code"])
        years = set()
        for row in _read_csv_optional(result_dir / "annual_construction.csv"):
            if str(row.get("municipality_code")) != code:
                continue
            year = _int(row.get("year"))
            if year is None:
                continue
            if row.get("status") in {"rejected", "unavailable"}:
                continue
            if (
                row.get("population_status") in {"verified", "limited", "observed"}
                or row.get("completion_status") in {"verified", "limited", "observed"}
            ):
                years.add(year)
        return sorted(years)
    if kind == "rud":
        validation = candidate.get("validation") or {}
        covered = set()
        for key in (
            "years_fully_covered",
            "years_with_unverified_periods",
            "years_incomplete_by_as_of",
        ):
            covered.update(int(year) for year in (validation.get(key) or []))
        intervals = validation.get("coverage_intervals") or []
        for interval in intervals:
            if not isinstance(interval, dict):
                continue
            start_year = _int(str(interval.get("start") or "")[:4])
            end_year = _int(str(interval.get("end") or "")[:4])
            if start_year is not None and end_year is not None:
                covered.update(range(start_year, end_year + 1))
        if covered:
            return sorted(covered)
        period_years = set()
        for row in _read_csv_optional(result_dir / "periods.csv"):
            start_year = _int(str(row.get("period_start") or "")[:4])
            end_year = _int(str(row.get("period_end") or "")[:4])
            allocation_year = _int(row.get("allocation_year"))
            if start_year is not None and end_year is not None:
                period_years.update(range(start_year, end_year + 1))
            elif allocation_year is not None:
                period_years.add(allocation_year)
        return sorted(period_years)
    return []


def _actual_finance_peer_info(candidate):
    parameters = candidate.get("parameters") or {}
    request = parameters.get("request") if isinstance(parameters.get("request"), dict) else {}
    validation = candidate.get("validation") or {}
    evidence = candidate.get("evidence") or {}
    meta = (
        parameters.get("peer_comparison")
        if isinstance(parameters.get("peer_comparison"), dict)
        else validation.get("peer_comparison")
        if isinstance(validation.get("peer_comparison"), dict)
        else evidence.get("peer_comparison")
        if isinstance(evidence.get("peer_comparison"), dict)
        else {}
    )
    actual_request = None
    if request.get("peers") is not None:
        try:
            actual_request = _normalized_peer_request(
                {
                    "peers": request.get("peers"),
                    "peer_min": request.get("peer_min"),
                    "peer_max": request.get("peer_max"),
                }
            )
        except ValueError:
            actual_request = None
    if actual_request is None:
        identity_request = (candidate.get("identity") or {}).get("request") or {}
        identity_peer = identity_request.get("peer_comparison")
        if isinstance(identity_peer, dict) and identity_peer.get("mode"):
            actual_request = {"mode": identity_peer.get("mode")}
    selection = parameters.get("peer_selection") if isinstance(parameters.get("peer_selection"), dict) else {}
    selected_codes = []
    for source in (
        meta.get("selected_peer_codes"),
        selection.get("selected_peer_codes"),
    ):
        if isinstance(source, list) and source:
            selected_codes = sorted(str(code) for code in source)
            break
    peer_files = sorted(
        name
        for name in candidate.get("files", {})
        if name.startswith("peer_") and name.endswith(".csv")
    )
    selection_status = (
        meta.get("selection_status")
        or selection.get("selection_status")
        or ("disabled" if (actual_request or {}).get("mode") == "none" else None)
    )
    mode = (actual_request or {}).get("mode") or ("none" if not peer_files else "unknown")
    return {
        "mode": mode,
        "request": actual_request,
        "selection_status": selection_status,
        "selected_peer_codes": selected_codes,
        "peer_files": peer_files,
        "peer_outputs_available": bool(peer_files) and mode != "none" and selection_status not in {"disabled", "failed"},
        "metadata_available": bool(meta) or actual_request is not None,
    }


def _peer_scope_coverage(requested_peer, candidate, role):
    actual = _actual_finance_peer_info(candidate)
    requested_mode = requested_peer.get("mode", "auto")
    detail = {
        "requested": requested_peer,
        "actual_mode": actual["mode"],
        "actual_request": actual["request"],
        "actual_selection_status": actual["selection_status"],
        "actual_selected_peer_codes": actual["selected_peer_codes"],
        "actual_peer_outputs_available": actual["peer_outputs_available"],
    }
    if role != "requested":
        detail.update(
            status="not_required_for_dependency_role",
            satisfied=True,
            peer_outputs_in_composition_scope=False,
        )
        return detail
    if requested_mode == "none":
        detail.update(
            status="satisfied_disabled_by_requested_scope",
            satisfied=True,
            peer_outputs_in_composition_scope=False,
        )
        return detail
    if requested_mode == "auto":
        satisfied = (
            actual["mode"] == "auto"
            and actual["peer_outputs_available"]
            and actual["selection_status"] not in {"disabled", "failed"}
        )
        actual_req = actual["request"] or {}
        if satisfied and (
            requested_peer.get("peer_min") != actual_req.get("peer_min")
            or requested_peer.get("peer_max") != actual_req.get("peer_max")
        ):
            satisfied = False
            detail["reason"] = "requested_peer_band_differs_from_actual_run"
        if not satisfied:
            detail.setdefault(
                "reason", "requested_automatic_peer_comparison_unavailable_in_selected_run"
            )
        detail.update(
            status="satisfied" if satisfied else "omitted_requested_peer_coverage",
            satisfied=satisfied,
            peer_outputs_in_composition_scope=satisfied,
        )
        return detail
    # Explicit peer list.
    requested_tokens = sorted(
        (str(token).strip() for token in requested_peer.get("tokens", []) if str(token).strip()),
        key=str.casefold,
    )
    actual_req = actual["request"] or {}
    actual_tokens = sorted(
        (str(token).strip() for token in actual_req.get("tokens", []) if str(token).strip()),
        key=str.casefold,
    )
    satisfied = False
    if actual["mode"] == "explicit" and actual["peer_outputs_available"]:
        if actual_tokens:
            satisfied = [token.casefold() for token in actual_tokens] == [
                token.casefold() for token in requested_tokens
            ]
        elif requested_tokens and all(
            re.fullmatch(r"[0-9]{6}", token) for token in requested_tokens
        ):
            satisfied = sorted(requested_tokens) == actual["selected_peer_codes"]
    if not satisfied:
        detail["reason"] = "requested_explicit_peers_unavailable_or_different_in_selected_run"
    detail.update(
        status="satisfied" if satisfied else "omitted_requested_peer_coverage",
        satisfied=satisfied,
        peer_outputs_in_composition_scope=satisfied,
    )
    return detail


def _candidate_effective_horizon(kind, candidate, selected, requested_to):
    if kind == "demography":
        if not candidate.get("projection_available", True):
            return None
        end_year = candidate.get("end_year")
        if end_year is None:
            return None
        return min(int(requested_to), end_year) if requested_to is not None else end_year
    return _effective_horizon(selected, requested_to)


def _demography_projection_endpoint_coverage(kind, candidate, effective_horizon):
    if kind != "demography":
        return None
    if not candidate.get("projection_available", True):
        return {
            "projection_available": False,
            "projection_status": "history_only",
            "effective_horizon": None,
            "scenarios": {},
            "missing_scenarios": [],
        }
    projection_dir = candidate["result_dir"]
    scenarios = set()
    endpoints = {}
    for row in _read_csv_optional(projection_dir / "projection.csv"):
        scenario = row.get("scenario")
        reference_year = _int(str(row.get("reference_date") or "")[:4])
        if scenario:
            scenarios.add(scenario)
        if scenario and reference_year == effective_horizon:
            value = _float(row.get("closing_population"))
            status_raw = row.get("status") or "conditional_scenario"
            endpoints[scenario] = {
                "value": value,
                "status": status_raw,
            }
    missing = sorted(scenario for scenario in scenarios if scenario not in endpoints)
    return {
        "projection_available": True,
        "projection_status": "available" if not missing else "incomplete_at_effective_horizon",
        "upstream_projection_end_year": candidate.get("end_year"),
        "effective_horizon": effective_horizon,
        "scenarios": endpoints,
        "missing_scenarios": missing,
    }


def _scoped_finding_id(policy, domain, original_id, effective_horizon):
    if original_id is None:
        return None
    finding = policy.get("by_key", {}).get((domain, original_id))
    if finding is None:
        return original_id
    if finding.get("composition_scope_status") == "excluded_upstream_beyond_effective_horizon":
        return None
    year = _int(finding.get("year"))
    if effective_horizon is not None and year is not None and year > effective_horizon:
        return None
    return original_id


def _finding_exceeds_effective_horizon(kind, finding, effective_horizon):
    if effective_horizon is None:
        return False
    year = _int(finding.get("year"))
    if year is None or year <= effective_horizon:
        return False
    finding_kind = str(finding.get("kind") or "").casefold()
    if kind == "demography":
        return finding.get("scenario") is not None and "conditional" in finding_kind
    if kind == "fiscal":
        return finding.get("scenario") is not None and "conditional" in finding_kind
    if kind == "housing-demand":
        original_id = str(finding.get("id") or "")
        return "conditional" in finding_kind or "-HORIZON-" in original_id
    return False


def _fiscal_rows_at_effective_horizon(data, candidate, effective_horizon):
    fiscal = data.get("fiscal") or {}
    if not fiscal:
        return []
    upstream = _int(candidate.get("last_fiscal_year"))
    horizon_rows = list(fiscal.get("horizon") or [])
    params = candidate.get("parameters") or {}
    by_year = fiscal.get("by_scenario_year") or {}
    annual = fiscal.get("annual") or []
    scenarios = sorted(fiscal.get("scenarios") or [])

    def unavailable_row(scenario, reason):
        return {
            "scenario": scenario,
            "first_year": candidate.get("first_fiscal_year"),
            "last_year": effective_horizon,
            "baseline_population": params.get("baseline_population"),
            "final_population_input": None,
            "cumulative_revenue_czk": None,
            "cumulative_constant_population_baseline_revenue_czk": None,
            "cumulative_demographic_effect_czk": None,
            "cumulative_demographic_effect_lower_czk": None,
            "cumulative_demographic_effect_upper_czk": None,
            "status": "unavailable",
            "legislative_assumption_status": "hypothetical_not_guaranteed_future_law",
            "clipped_from_upstream_horizon": (
                upstream if upstream is not None and upstream > effective_horizon else None
            ),
            "reason": reason,
        }

    if upstream is not None and upstream <= (effective_horizon or -1):
        rows = []
        for scenario in scenarios:
            exact = next(
                (
                    row
                    for row in horizon_rows
                    if row.get("scenario") == scenario
                    and _int(row.get("last_year")) == effective_horizon
                ),
                None,
            )
            if exact is not None:
                rows.append(exact)
            else:
                rows.append(
                    unavailable_row(
                        scenario, "missing_horizon_summary_endpoint_at_effective_horizon"
                    )
                )
        return rows
    annual_by_scenario = {}
    for row in annual:
        if _int(row.get("year")) == effective_horizon and row.get("scenario"):
            annual_by_scenario[row["scenario"]] = row
    rows = []
    for scenario in scenarios:
        exact = next(
            (
                row
                for row in horizon_rows
                if row.get("scenario") == scenario
                and _int(row.get("last_year")) == effective_horizon
            ),
            None,
        )
        if exact is not None:
            rows.append(exact)
            continue
        if scenario == "constant_population_baseline":
            rows.append(
                unavailable_row(
                    scenario,
                    "constant_population_baseline_annual_row_unavailable_at_requested_horizon",
                )
            )
            continue
        annual_row = annual_by_scenario.get(scenario) or by_year.get(
            (scenario, effective_horizon)
        )
        if annual_row is None:
            rows.append(
                unavailable_row(
                    scenario, "fiscal_annual_row_unavailable_at_requested_horizon"
                )
            )
            continue
        rows.append(
            {
                "scenario": scenario,
                "first_year": candidate.get("first_fiscal_year"),
                "last_year": effective_horizon,
                "baseline_population": params.get("baseline_population"),
                "final_population_input": annual_row.get("population_input"),
                "cumulative_revenue_czk": annual_row.get(
                    "cumulative_scenario_revenue_czk"
                ),
                "cumulative_constant_population_baseline_revenue_czk": annual_row.get(
                    "cumulative_constant_population_baseline_revenue_czk"
                ),
                "cumulative_demographic_effect_czk": annual_row.get(
                    "cumulative_difference_vs_constant_population_czk"
                ),
                "cumulative_demographic_effect_lower_czk": annual_row.get(
                    "cumulative_difference_vs_constant_population_lower_czk"
                ),
                "cumulative_demographic_effect_upper_czk": annual_row.get(
                    "cumulative_difference_vs_constant_population_upper_czk"
                ),
                "status": annual_row.get("status"),
                "legislative_assumption_status": annual_row.get(
                    "legislative_assumption_status"
                ),
                "clipped_from_upstream_horizon": upstream,
            }
        )
    return rows


def _hd_rows_at_effective_horizon(
    data, candidate, profile, stock, effective_horizon
):
    hd = data.get("housing-demand") or {}
    if not hd:
        return []
    upstream = _int(candidate.get("horizon_year"))
    if upstream is not None and upstream <= (effective_horizon or -1):
        return [
            row
            for row in hd.get("horizon") or []
            if row.get("assumption_profile") == profile
            and row.get("stock_scenario") == stock
            and _int(row.get("horizon_year")) == effective_horizon
        ]
    params = candidate.get("parameters") or {}
    opening_year = _int(candidate.get("opening_year"))
    opening_occupied = None
    result_dir = candidate.get("result_dir")
    if result_dir is not None:
        for row in _read_csv_optional(result_dir / "baseline_stock.csv"):
            if (
                row.get("section") == "opening_reconstructed_model"
                and row.get("field") == "opening_modelled_occupied_dwellings"
            ):
                opening_occupied = _float(row.get("value"))
                break
    historical = params.get("historical_construction_intensity") or {}
    historical_completions = historical.get(
        "mean_annual_completions", historical.get("mean_annual_completed_dwellings")
    )
    historical_intensity = historical.get(
        "mean_intensity_per_1000", historical.get("mean_intensity_per_1000_population")
    )
    annual = hd.get("annual") or []
    rows_by_id = {}
    for row in annual:
        if (
            row.get("assumption_profile") != profile
            or row.get("stock_scenario") != stock
            or _int(row.get("year")) != effective_horizon
        ):
            continue
        scenario_id = row.get("scenario_id") or (
            f"{row.get('demographic_scenario')}|{profile}|{stock}"
        )
        rows_by_id.setdefault(scenario_id, row)
    rows = []
    for scenario_id, row in sorted(rows_by_id.items()):
        occupied = _float(row.get("occupied_dwellings"))
        population = _float(row.get("population"))
        households = _float(row.get("households"))
        cumulative_gross = _float(row.get("cumulative_gross_new_construction"))
        years_projected = (
            effective_horizon - opening_year
            if opening_year is not None and effective_horizon is not None
            else None
        )
        required_average = (
            cumulative_gross / years_projected
            if cumulative_gross is not None
            and years_projected is not None
            and years_projected > 0
            else None
        )
        population_samples = []
        for sample in annual:
            sample_scenario_id = sample.get("scenario_id") or (
                f"{sample.get('demographic_scenario')}|{profile}|{stock}"
            )
            sample_year = _int(sample.get("year"))
            if (
                sample_scenario_id != scenario_id
                or sample.get("assumption_profile") != profile
                or sample.get("stock_scenario") != stock
                or sample_year is None
                or sample_year > effective_horizon
                or (opening_year is not None and sample_year <= opening_year)
            ):
                continue
            sample_population = _float(sample.get("population"))
            if sample_population is not None:
                population_samples.append(sample_population)
        mean_population = (
            sum(population_samples) / len(population_samples)
            if population_samples
            else None
        )
        required_intensity = (
            required_average / mean_population * 1000.0
            if required_average is not None and mean_population
            else None
        )
        additional = (
            occupied - opening_occupied
            if occupied is not None and opening_occupied is not None
            else _float(row.get("additional_occupied_requirement"))
        )
        rows.append(
            {
                "scenario_id": scenario_id,
                "demographic_scenario": row.get("demographic_scenario"),
                "assumption_profile": profile,
                "stock_scenario": stock,
                "opening_year": opening_year,
                "horizon_year": effective_horizon,
                "status": row.get("status"),
                "horizon_population": population,
                "horizon_households": households,
                "horizon_occupied_dwellings": occupied,
                "additional_occupied_requirement": additional,
                "cumulative_gross_new_construction": cumulative_gross,
                "required_average_annual_construction": required_average,
                "required_average_annual_intensity_per_1000_population": required_intensity,
                "historical_mean_annual_completions": historical_completions,
                "historical_mean_intensity_per_1000": historical_intensity,
                "clipped_from_upstream_horizon": upstream,
                "source_file": "demand_scenarios_annual.csv",
            }
        )
    return rows


def _clip_domain_data(data, effective_horizon):
    if effective_horizon is None:
        return data
    if "fiscal" in data:
        fiscal = data["fiscal"]
        fiscal["annual"] = [
            row
            for row in fiscal.get("annual", [])
            if (_int(row.get("year")) or 0) <= effective_horizon
        ]
        fiscal["by_scenario_year"] = {
            key: value
            for key, value in (fiscal.get("by_scenario_year") or {}).items()
            if key[1] <= effective_horizon
        }
        fiscal["horizon"] = [
            row
            for row in fiscal.get("horizon", [])
            if (_int(row.get("last_year")) or 0) <= effective_horizon
        ]
        fiscal["horizon_by_scenario"] = {
            scenario: row
            for scenario, row in (fiscal.get("horizon_by_scenario") or {}).items()
            if (_int(row.get("last_year")) or 0) <= effective_horizon
        }
    if "housing-demand" in data:
        hd = data["housing-demand"]
        hd["annual"] = [
            row
            for row in hd.get("annual", [])
            if (_int(row.get("year")) or 0) <= effective_horizon
        ]
        hd["population"] = {
            key: value
            for key, value in (hd.get("population") or {}).items()
            if key[1] <= effective_horizon
        }
        hd["horizon"] = [
            row
            for row in hd.get("horizon", [])
            if (_int(row.get("horizon_year")) or 0) <= effective_horizon
        ]
        hd["horizon_by_id"] = {
            scenario_id: row
            for scenario_id, row in (hd.get("horizon_by_id") or {}).items()
            if (_int(row.get("horizon_year")) or 0) <= effective_horizon
        }
    return data


def _evaluate_domain_scope(kind, role, candidate, selected, options, requested_to):
    explicit_first = options.get("first")
    explicit_through = options.get("through")
    explicit_as_of = options.get("requested_as_of")
    declared_first, declared_last = _declared_observation_window(kind, candidate)
    default_first, default_last = _domain_default_window(kind)
    scope = {
        "domain": kind,
        "role": role,
        "declared_run_window": {"first": declared_first, "through": declared_last},
        "actual_years": [],
        "requested_scope": {},
        "actual_scope": {},
        "dependency_minimum_scope": {},
        "coverage": {},
    }
    # Semantic options requested from the composition caller.
    if kind == "finance":
        peer_request = _normalized_peer_request(options)
        scope["requested_scope"]["peers"] = peer_request
        scope["actual_scope"]["peers"] = _actual_finance_peer_info(candidate)
    if kind == "rud":
        scope["requested_scope"]["as_of"] = explicit_as_of
        actual_as_of = ((candidate.get("identity") or {}).get("request") or {}).get(
            "as_of_date"
        )
        scope["actual_scope"]["as_of"] = actual_as_of
        scope["actual_scope"]["earliest_supported_year"] = _rud_earliest_supported_year(
            candidate
        )
    if kind == "housing-demand":
        _expected_assumptions, targets = _requested_assumptions(options)
        scope["requested_scope"]["population_targets"] = targets
        scope["requested_scope"]["assumptions"] = copy.deepcopy(
            options.get("assumptions") or {}
        )
        actual_parameters = candidate.get("parameters") or {}
        scope["actual_scope"]["population_targets"] = actual_parameters.get(
            "population_targets"
        )
        scope["actual_scope"]["normalized_assumptions"] = actual_parameters.get(
            "normalized_assumptions"
        )
    if kind == "demography":
        effective_horizon = _candidate_effective_horizon(
            kind, candidate, selected, requested_to
        )
        projection_coverage = _demography_projection_endpoint_coverage(
            kind, candidate, effective_horizon
        )
        scope["requested_scope"]["projection_horizon"] = requested_to
        scope["requested_scope"]["projection_required"] = bool(
            requested_to is not None
            or "fiscal" in options["closure"]
            or "housing-demand" in options["closure"]
        )
        scope["actual_scope"]["projection_available"] = bool(
            candidate.get("projection_available", True)
        )
        scope["actual_scope"]["upstream_projection_end_year"] = candidate.get("end_year")
        scope["actual_scope"]["projection_endpoint_coverage"] = projection_coverage
    if kind in {"fiscal", "housing-demand"}:
        scope["requested_scope"]["horizon"] = requested_to
        effective_horizon = _candidate_effective_horizon(
            kind, candidate, selected, requested_to
        )
        upstream_horizon = (
            candidate.get("last_fiscal_year")
            if kind == "fiscal"
            else candidate.get("horizon_year")
        )
        scope["actual_scope"]["horizon"] = upstream_horizon
        scope["actual_scope"]["clipped_to_requested_horizon"] = bool(
            effective_horizon is not None
            and upstream_horizon is not None
            and upstream_horizon > effective_horizon
        )
        scope["actual_scope"]["upstream_horizon"] = upstream_horizon
        result_dir = candidate.get("result_dir")
        if kind == "fiscal" and result_dir is not None:
            rows = _read_csv_optional(result_dir / "horizon_summary.csv")
            annual_rows = _read_csv_optional(result_dir / "annual.csv")
            annual_at_horizon = {
                row.get("scenario"): row
                for row in annual_rows
                if row.get("scenario") and _int(row.get("year")) == effective_horizon
            }
            present = set()
            unavailable = []
            for row in rows:
                scenario = row.get("scenario")
                if not scenario or _int(row.get("last_year")) != effective_horizon:
                    continue
                consumption, _display, error = _classify_metric_status(
                    row.get("status"), default_consumption="conditional"
                )
                if error or consumption in {"rejected", "unavailable"}:
                    unavailable.append(scenario)
                else:
                    present.add(scenario)
            if scope["actual_scope"].get("clipped_to_requested_horizon"):
                for scenario, row in annual_at_horizon.items():
                    if scenario in present:
                        continue
                    consumption, _display, error = _classify_metric_status(
                        row.get("status"), default_consumption="conditional"
                    )
                    if error or consumption in {"rejected", "unavailable"}:
                        unavailable.append(scenario)
                    else:
                        present.add(scenario)
            expected = {
                row.get("scenario")
                for row in annual_rows
                if row.get("scenario")
                and row.get("scenario") != "constant_population_baseline"
            }
            missing = sorted(expected - present)
            scope["actual_scope"]["missing_fiscal_scenario_endpoints"] = missing
            scope["actual_scope"]["unavailable_fiscal_scenario_endpoints"] = sorted(
                set(unavailable)
            )
            if effective_horizon is not None:
                row = next(
                    (
                        item
                        for item in rows
                        if item.get("scenario") == "constant_population_baseline"
                        and _int(item.get("last_year")) == effective_horizon
                    ),
                    None,
                )
                if row is not None:
                    consumption, _display, error = _classify_metric_status(
                        row.get("status"), default_consumption="conditional"
                    )
                    if error or consumption in {"rejected", "unavailable"}:
                        scope["actual_scope"][
                            "unavailable_fiscal_scenario_endpoints"
                        ] = sorted(
                            set(
                                scope["actual_scope"][
                                    "unavailable_fiscal_scenario_endpoints"
                                ]
                                + ["constant_population_baseline"]
                            )
                        )
        elif kind == "housing-demand" and result_dir is not None:
            parameters = candidate.get("parameters") or {}
            profile = parameters.get("baseline_profile", "reference")
            stock = parameters.get("baseline_stock_scenario", "reference")
            rows = _read_csv_optional(result_dir / "horizon_summary.csv")
            annual_rows = _read_csv_optional(result_dir / "annual.csv")
            present = []
            for row in rows:
                if (
                    row.get("assumption_profile") == profile
                    and row.get("stock_scenario") == stock
                    and _int(row.get("horizon_year")) == effective_horizon
                ):
                    consumption, _display, error = _classify_metric_status(
                        row.get("status"), default_consumption="conditional"
                    )
                    if not error and consumption not in {"rejected", "unavailable"}:
                        present.append(row.get("scenario_id"))
            if scope["actual_scope"].get("clipped_to_requested_horizon"):
                for row in annual_rows:
                    if (
                        row.get("assumption_profile") == profile
                        and row.get("stock_scenario") == stock
                        and _int(row.get("year")) == effective_horizon
                    ):
                        scenario_id = row.get("scenario_id") or (
                            f"{row.get('demographic_scenario')}|{profile}|{stock}"
                        )
                        consumption, _display, error = _classify_metric_status(
                            row.get("status"), default_consumption="conditional"
                        )
                        if not error and consumption not in {"rejected", "unavailable"}:
                            present.append(scenario_id)
            scope["actual_scope"]["present_housing_demand_endpoints"] = sorted(
                {str(item) for item in present if item}
            )
    # Observation window requested for this composition role.
    if kind in {"demography", "finance", "housing", "rud"}:
        if explicit_first is not None or explicit_through is not None:
            first = explicit_first if explicit_first is not None else (declared_first or default_first)
            through = (
                explicit_through
                if explicit_through is not None
                else (declared_last or default_last)
            )
            window_basis = "explicit_composition_options"
        else:
            first = declared_first if declared_first is not None else default_first
            through = declared_last if declared_last is not None else default_last
            window_basis = (
                "selected_run_declared_request" if declared_first is not None else "domain_default_window"
            )
        scope["requested_scope"]["observation_window"] = {
            "first": first,
            "through": through,
            "basis": window_basis,
        }
        actual_years = _actual_observation_years(kind, candidate)
        scope["actual_years"] = actual_years
        requested_years = _years_between(first, through)
        actual_year_set = set(actual_years)
        if kind == "rud":
            earliest = _rud_earliest_supported_year(candidate)
            unsupported_years = [
                year for year in requested_years if year < earliest
            ]
            supported_requested = [
                year for year in requested_years if year >= earliest
            ]
        elif kind == "demography":
            unsupported_years = [year for year in requested_years if year < 2000]
            supported_requested = [year for year in requested_years if year >= 2000]
        elif kind == "finance":
            unsupported_years = [year for year in requested_years if year < 2010]
            supported_requested = [year for year in requested_years if year >= 2010]
        elif kind == "housing":
            unsupported_years = [year for year in requested_years if year < 2000]
            supported_requested = [year for year in requested_years if year >= 2000]
        else:
            unsupported_years = []
            supported_requested = requested_years
        omitted_years = [year for year in supported_requested if year not in actual_year_set]
        covered_years = [year for year in supported_requested if year in actual_year_set]
        partial_years = []
        if kind == "rud":
            validation = candidate.get("validation") or {}
            partial_years = sorted(
                {
                    int(year)
                    for year in [
                        *(validation.get("years_with_unverified_periods") or []),
                        *(validation.get("years_incomplete_by_as_of") or []),
                    ]
                    if int(year) in covered_years
                }
            )
        extra_years = [year for year in actual_years if year not in set(requested_years)]
        scope["actual_scope"]["observation_years"] = actual_years
        scope["coverage"]["requested_years"] = requested_years
        scope["coverage"]["supported_requested_years"] = supported_requested
        scope["coverage"]["covered_years"] = covered_years
        scope["coverage"]["omitted_requested_years"] = omitted_years
        scope["coverage"]["unsupported_requested_years"] = unsupported_years
        scope["coverage"]["partially_covered_years"] = partial_years
        scope["coverage"]["extra_actual_years"] = extra_years
    # Dependency minimum usable scope (recorded separately from requested scope).
    if kind == "finance" and "fiscal" in options["closure"] and "demography" in selected:
        required_year = selected["demography"]["closing_year"]
        dependency_min = {
            "required_closing_year": required_year,
            "required_latest_actual_year": required_year,
            "actual_latest_actual_year": candidate.get("latest_actual_year"),
            "purpose": "fiscal_scenario_baseline",
            "status": "satisfied"
            if (candidate.get("latest_actual_year") or -1) >= required_year
            and (candidate.get("request_last") or -1) >= required_year
            else "not_satisfied",
        }
    elif kind == "demography" and (
        "fiscal" in options["closure"] or "housing-demand" in options["closure"]
    ):
        if requested_to is not None:
            target_horizon = int(requested_to)
        else:
            target_horizon = candidate.get("end_year")
        dependency_min = {
            "required_projection_available": True,
            "required_effective_horizon": target_horizon,
            "actual_projection_available": bool(
                candidate.get("projection_available", True)
            ),
            "purpose": "scenario_projection_dependency",
            "status": "satisfied"
            if candidate.get("projection_available", True)
            and candidate.get("end_year") is not None
            and (
                requested_to is None
                or candidate.get("end_year", -1) >= int(requested_to)
            )
            else "not_satisfied",
        }
    elif kind == "demography" and "housing" in options["closure"]:
        dependency_min = {
            "required_observation_through": candidate.get("opening_year"),
            "purpose": "historical_housing_population_overlap",
            "status": "satisfied"
            if candidate.get("opening_year") is not None
            else "not_satisfied",
        }
    elif kind == "housing" and "housing-demand" in options["closure"]:
        opening_year = selected.get("demography", {}).get("opening_year")
        dependency_min = {
            "required_first_year_max": 2021,
            "required_last_year_min": opening_year,
            "purpose": "housing_demand_census_opening_bridge",
            "status": "satisfied"
            if candidate.get("first_year", 9999) <= 2021
            and (
                opening_year is None
                or candidate.get("last_year", -1) >= opening_year
            )
            else "not_satisfied",
        }
    elif kind == "rud" and "fiscal" in options["closure"]:
        dependency_min = {
            "required_population_reference_year": (
                selected.get("demography", {}).get("opening_year", 0) + 1
            ),
            "as_of": explicit_as_of or scope["actual_scope"].get("as_of"),
            "purpose": "fiscal_statutory_baseline",
            "status": "satisfied"
            if candidate.get("period_reference_years")
            and (
                selected.get("demography", {}).get("opening_year", 0) + 1
                in set(candidate.get("period_reference_years", {}).values())
            )
            else "not_satisfied",
        }
    else:
        dependency_min = {
            "purpose": "not_a_dependency_of_another_requested_domain",
            "status": "not_applicable",
        }
    scope["dependency_minimum_scope"] = dependency_min
    # Coverage aggregation.
    issues = []
    omitted = scope["coverage"].get("omitted_requested_years") or []
    unsupported = scope["coverage"].get("unsupported_requested_years") or []
    partial_years = scope["coverage"].get("partially_covered_years") or []
    if omitted:
        issues.append("omitted_requested_observation_years")
        scope["actual_scope"]["unavailable_fields"] = {
            "requested_observation_years": omitted
        }
    if unsupported:
        issues.append("unsupported_requested_years_before_domain_coverage")
    if partial_years:
        issues.append("partially_covered_or_incomplete_requested_years")
    if kind == "finance":
        peer_coverage = _peer_scope_coverage(
            scope["requested_scope"]["peers"], candidate, role
        )
        scope["coverage"]["peers"] = peer_coverage
        if not peer_coverage.get("satisfied"):
            issues.append("omitted_requested_peer_coverage")
        scope["dependency_minimum_scope"].setdefault(
            "status", "satisfied"
        )
    if kind == "rud" and explicit_as_of is not None:
        actual_as_of = scope["actual_scope"].get("as_of")
        if actual_as_of != explicit_as_of:
            issues.append("as_of_date_differs_from_requested")
    if kind == "demography":
        projection_coverage = scope["actual_scope"].get(
            "projection_endpoint_coverage"
        ) or {}
        if requested_to is not None and not candidate.get("projection_available", True):
            issues.append("requested_projection_horizon_unavailable_history_only")
        if projection_coverage.get("missing_scenarios"):
            issues.append("missing_requested_projection_scenario_endpoints")
            scope["actual_scope"]["unavailable_fields"] = {
                **scope["actual_scope"].get("unavailable_fields", {}),
                "projection_scenarios": projection_coverage["missing_scenarios"],
            }
    if kind in {"fiscal", "housing-demand"}:
        expected = (
            candidate.get("last_fiscal_year")
            if kind == "fiscal"
            else candidate.get("horizon_year")
        )
        effective = _candidate_effective_horizon(
            kind, candidate, selected, requested_to
        )
        if effective is not None and expected != effective:
            if (
                kind in {"fiscal", "housing-demand"}
                and requested_to is not None
                and expected is not None
                and expected > effective
            ):
                scope["actual_scope"]["clipped_to_requested_horizon"] = True
            else:
                issues.append("effective_horizon_mismatch")
        if kind == "fiscal":
            missing_endpoints = scope["actual_scope"].get(
                "missing_fiscal_scenario_endpoints"
            )
            unavailable_endpoints = scope["actual_scope"].get(
                "unavailable_fiscal_scenario_endpoints"
            )
            if missing_endpoints or unavailable_endpoints:
                issues.append("missing_or_unavailable_requested_fiscal_scenario_endpoints")
                scope["actual_scope"]["unavailable_fields"] = {
                    **scope["actual_scope"].get("unavailable_fields", {}),
                    "fiscal_scenarios": [
                        *(missing_endpoints or []),
                        *(unavailable_endpoints or []),
                    ],
                }
        elif kind == "housing-demand":
            if effective is not None and not scope["actual_scope"].get(
                "present_housing_demand_endpoints"
            ):
                issues.append(
                    "missing_or_unavailable_requested_housing_demand_endpoints"
                )
    if kind == "housing-demand" and not _assumptions_match(candidate, options):
        issues.append("requested_assumptions_or_population_targets_differ")
    scope["coverage"]["issues"] = sorted(set(issues))
    scope["coverage"]["status"] = "limited" if issues else "consistent"
    if kind == "finance":
        full_window = scope["coverage"]["status"] == "consistent"
        peering = scope["coverage"].get("peers", {})
        if role == "requested":
            scope["financial_scope_kind"] = (
                "complete_historical_finance_for_requested_scope"
                if full_window and peering.get("satisfied")
                else "limited_historical_finance_fallback"
            )
        else:
            scope["financial_scope_kind"] = (
                "complete_historical_finance_dependency_context"
                if full_window
                else "limited_financial_baseline_for_fiscal_dependency"
            )
            scope["financial_scope_kind_note"] = (
                "Dependency-only finance is required as a fiscal baseline covering the "
                "demographic closing year; it is not a requested full historical finance analysis."
            )
    return scope


def _build_scope_summary(selected, requested, failures, options, requested_to):
    plans = {}
    for kind in dependencies.DOMAIN_ORDER:
        if kind in selected:
            role = "requested" if kind in requested else "dependency"
            plans[kind] = _evaluate_domain_scope(
                kind,
                role,
                selected[kind],
                selected,
                options,
                requested_to,
            )
            if kind == "demography":
                candidate = selected[kind]
                plans[kind]["composition_scope"] = {
                    "requested_to": requested_to,
                    "effective_horizon": _candidate_effective_horizon(
                        kind, candidate, selected, requested_to
                    ),
                    "projection_available": bool(
                        candidate.get("projection_available", True)
                    ),
                    "upstream_projection_end_year": candidate.get("end_year"),
                    "scope_basis": (
                        "requested_horizon"
                        if requested_to is not None
                        else "upstream_projection_horizon"
                        if candidate.get("projection_available", True)
                        else "history_only_no_projection_requested"
                    ),
                }
            elif kind in {"fiscal", "housing-demand"}:
                upstream_horizon = (
                    selected[kind].get("last_fiscal_year")
                    if kind == "fiscal"
                    else selected[kind].get("horizon_year")
                )
                effective = _effective_horizon(selected, requested_to)
                plans[kind]["composition_scope"] = {
                    "requested_to": requested_to,
                    "effective_horizon": effective,
                    "upstream_selected_horizon": upstream_horizon,
                    "clipped_to_requested_horizon": bool(
                        effective is not None
                        and upstream_horizon is not None
                        and upstream_horizon > effective
                    ),
                    "scope_basis": (
                        "requested_horizon" if requested_to is not None else "upstream_selected_horizon"
                    ),
                }
        elif kind in failures:
            role = "requested" if kind in requested else "dependency"
            failure = failures[kind]
            requested_scope = {}
            if kind in {"demography", "finance", "housing", "rud"}:
                first = (
                    options.get("first")
                    if options.get("first") is not None
                    else _domain_default_window(kind)[0]
                )
                through = (
                    options.get("through")
                    if options.get("through") is not None
                    else _domain_default_window(kind)[1]
                )
                requested_scope["observation_window"] = {
                    "first": first,
                    "through": through,
                    "basis": (
                        "explicit_composition_options"
                        if options.get("first") is not None
                        or options.get("through") is not None
                        else "domain_default_window"
                    ),
                }
            if kind == "finance":
                requested_scope["peers"] = _normalized_peer_request(options)
            if kind == "rud":
                requested_scope["as_of"] = options.get("requested_as_of")
            if kind == "demography":
                requested_scope["projection_horizon"] = requested_to
            if kind in {"fiscal", "housing-demand"}:
                requested_scope["horizon"] = requested_to
            if kind == "housing-demand":
                requested_scope["population_targets"] = options.get(
                    "normalized_population_targets"
                )
                requested_scope["assumptions"] = copy.deepcopy(
                    options.get("assumptions") or {}
                )
            plans[kind] = {
                "domain": kind,
                "role": role,
                "status": "unavailable",
                "requested_scope": requested_scope,
                "actual_scope": {},
                "dependency_minimum_scope": {},
                "coverage": {
                    "status": "unavailable",
                    "issues": [failure.get("code") or "unavailable"],
                    "failure_code": failure.get("code"),
                    "failure_reason": failure.get("reason"),
                    "omitted_requested_years": [],
                    "unsupported_requested_years": [],
                },
            }
    return plans


def _scope_overall_status(scope_plans, failures, closure, selected):
    if any(kind not in selected for kind in closure) or failures:
        return "unavailable"
    statuses = [
        plan.get("coverage", {}).get("status") for plan in scope_plans.values()
    ]
    if any(status == "unavailable" for status in statuses):
        return "unavailable"
    if any(status == "limited" for status in statuses):
        return "limited"
    return "consistent"


def _compatibility(kind, candidate, selected, options, requested_to):
    reasons = []
    if candidate["kind"] != kind:
        return [f"detected kind {candidate['kind']} differs from requested {kind}"]
    if kind == "demography":
        projection_available = bool(candidate.get("projection_available", True))
        scenario_dependent = bool(
            {"fiscal", "housing-demand"} & set(options["closure"])
        )
        if not projection_available:
            if scenario_dependent:
                reasons.append(
                    "history-only demography lacks the cohort projection required by "
                    "fiscal/housing-demand dependencies"
                )
            if requested_to is not None:
                reasons.append(
                    "history-only demography cannot satisfy requested projection horizon "
                    f"{requested_to}"
                )
        elif requested_to is not None and candidate["end_year"] < requested_to:
            reasons.append(
                f"demography projection ends in {candidate['end_year']}, "
                f"before requested horizon {requested_to}"
            )
    elif kind == "finance":
        required_year = None
        if "demography" in selected and "fiscal" in options["closure"]:
            required_year = selected["demography"]["closing_year"]
        elif "demography" in selected and "finance" in options.get("requested", set()):
            required_year = selected["demography"]["closing_year"]
        if required_year is not None:
            if candidate["request_last"] < required_year:
                reasons.append(
                    f"finance requested last year {candidate['request_last']} precedes "
                    f"required baseline year {required_year}"
                )
            if candidate["latest_actual_year"] < required_year:
                reasons.append(
                    f"finance latest usable actual year {candidate['latest_actual_year']} "
                    f"precedes required baseline year {required_year}"
                )
    elif kind == "rud":
        from municipal_framework import fiscal_scenarios

        if "fiscal" in options["closure"]:
            if "demography" not in selected:
                reasons.append(
                    "RUD fiscal baseline requires a selected demography run with a verified opening year"
                )
            else:
                desired = selected["demography"]["opening_year"] + 1
                aligned = fiscal_scenarios._rud_aligned_period(candidate, desired)
                if aligned is None:
                    years = sorted(
                        set(candidate.get("period_reference_years", {}).values())
                    )
                    reasons.append(
                        "RUD run has no verified period whose population reference year "
                        f"matches first fiscal year {desired} (available: {years})"
                    )
                else:
                    candidate = copy.copy(candidate)
                    candidate["baseline_period"] = aligned
        explicit_as_of = options.get("requested_as_of")
        if explicit_as_of is not None:
            actual_as_of = ((candidate.get("identity") or {}).get("request") or {}).get(
                "as_of_date"
            )
            if actual_as_of != explicit_as_of:
                reasons.append(
                    f"RUD actual as_of_date {actual_as_of!r} differs from requested "
                    f"as_of {explicit_as_of!r}"
                )
    elif kind == "housing":
        from municipal_framework import housing_demand

        demography = selected.get("demography")
        if demography is None:
            reasons.append("housing requires a selected demography run")
        else:
            if candidate["first_year"] > 2021:
                reasons.append(
                    f"housing window starts in {candidate['first_year']} after census 2021"
                )
            opening_year = demography["opening_year"]
            if candidate["last_year"] < opening_year:
                reasons.append(
                    f"housing available years end in {candidate['last_year']} before "
                    f"demography opening year {opening_year}"
                )
            compatibility = housing_demand._housing_demography_compatibility(
                candidate,
                demography,
                demography["municipality"]["code"],
                opening_year,
            )
            candidate = copy.copy(candidate)
            candidate["coverage_compatibility"] = compatibility
            if compatibility["bridge_missing_years"]:
                reasons.append(
                    "missing or rejected required opening-bridge completion years: "
                    + ",".join(map(str, compatibility["bridge_missing_years"]))
                )
            if compatibility["status"] == "mismatch":
                reasons.append(
                    "same-date annual population differs from selected demography run: "
                    + "; ".join(
                        f"{item['year']}:{item['housing_population']}!="
                        f"{item['demography_population']}"
                        for item in compatibility["mismatches"][:5]
                    )
                )
    elif kind == "fiscal":
        expected_dependencies = ("demography", "finance", "rud")
        if not all(name in selected for name in expected_dependencies):
            reasons.append("fiscal requires selected demography, finance and RUD runs")
        else:
            recorded = _recorded_dependency_fingerprints(candidate)
            for name in expected_dependencies:
                expected = selected[name]["fingerprint"]
                if recorded.get(name) != expected:
                    reasons.append(
                        f"fiscal recorded dependency {name} fingerprint "
                        f"{recorded.get(name)!r} differs from selected {expected}"
                    )
            demography = selected["demography"]
            if not demography.get("projection_available", True):
                reasons.append(
                    "fiscal requires a validated demography projection run, not history-only demography"
                )
            expected_first = demography["opening_year"] + 1
            expected_last = _effective_horizon(selected, requested_to)
            if candidate["first_fiscal_year"] != expected_first:
                reasons.append(
                    f"fiscal first year {candidate['first_fiscal_year']} differs from "
                    f"demography opening year + 1 ({expected_first})"
                )
            if requested_to is not None:
                if candidate["last_fiscal_year"] < expected_last:
                    reasons.append(
                        f"fiscal last year {candidate['last_fiscal_year']} precedes "
                        f"requested effective horizon {expected_last}"
                    )
            elif candidate["last_fiscal_year"] != expected_last:
                reasons.append(
                    f"fiscal last year {candidate['last_fiscal_year']} differs from "
                    f"effective horizon {expected_last}"
                )
    elif kind == "housing-demand":
        expected_dependencies = ("demography", "housing")
        if not all(name in selected for name in expected_dependencies):
            reasons.append("housing-demand requires selected demography and housing runs")
        else:
            recorded = _recorded_dependency_fingerprints(candidate)
            for name in expected_dependencies:
                expected = selected[name]["fingerprint"]
                if recorded.get(name) != expected:
                    reasons.append(
                        f"housing-demand recorded dependency {name} fingerprint "
                        f"{recorded.get(name)!r} differs from selected {expected}"
                    )
            demography = selected["demography"]
            if not demography.get("projection_available", True):
                reasons.append(
                    "housing-demand requires a validated demography projection run, "
                    "not history-only demography"
                )
            expected_horizon = _effective_horizon(selected, requested_to)
            if candidate["opening_year"] != demography["opening_year"]:
                reasons.append(
                    f"housing-demand opening year {candidate['opening_year']} differs from "
                    f"demography opening year {demography['opening_year']}"
                )
            if requested_to is not None:
                if candidate["horizon_year"] < expected_horizon:
                    reasons.append(
                        f"housing-demand horizon {candidate['horizon_year']} precedes "
                        f"requested effective horizon {expected_horizon}"
                    )
            elif candidate["horizon_year"] != expected_horizon:
                reasons.append(
                    f"housing-demand horizon {candidate['horizon_year']} differs from "
                    f"effective horizon {expected_horizon}"
                )
            if not _assumptions_match(candidate, options):
                reasons.append(
                    "housing-demand assumptions or population targets differ from requested options"
                )
    return reasons


def _auto_run_directory(runs_root, kind, suffix):
    base = Path(runs_root) / kind
    if not (base / "checkpoint.json").exists():
        return base
    safe_suffix = re.sub(r"[^A-Za-z0-9_.-]+", "-", str(suffix)).strip("-") or "default"
    return Path(runs_root) / f"{kind}-composition-{safe_suffix}"


def _execute_domain(kind, query, district, options, selected, runs_root):
    requested_to = options.get("requested_to")
    first = options.get("first")
    through = options.get("through")
    refresh = bool(options.get("refresh"))
    demography_cache = Path(options["demography_cache"])
    finance_cache = Path(options["finance_cache"])
    housing_cache = Path(options["housing_cache"])
    today = date.today()
    if kind == "demography":
        from municipal_framework import demography

        effective_first = int(first) if first is not None else 2000
        effective_last = int(through) if through is not None else today.year - 1
        suffix = f"from-{effective_first}-through-{effective_last}-to-{requested_to or 'history'}"
        out = _auto_run_directory(runs_root, kind, suffix)
        invocation = {
            "first": effective_first,
            "last": effective_last,
            "horizon": requested_to,
            "cache": demography_cache,
        }
        demography.run(
            query,
            district=district,
            first=effective_first,
            last=effective_last,
            horizon=requested_to,
            out=out,
            cache=demography_cache,
            offline=False,
            refresh=refresh,
        )
    elif kind == "finance":
        from municipal_framework import finance

        effective_first = int(first) if first is not None else 2010
        if "demography" in selected:
            effective_last = selected["demography"]["closing_year"]
            if through is not None and "finance" in options.get("requested", set()):
                effective_last = max(effective_last, int(through))
        elif through is not None:
            effective_last = int(through)
        else:
            effective_last = today.year - 1
        suffix = f"from-{effective_first}-through-{effective_last}"
        out = _auto_run_directory(runs_root, kind, suffix)
        invocation = {
            "first": effective_first,
            "last": effective_last,
            "cache": finance_cache,
        }
        finance.run(
            query,
            district=district,
            first=effective_first,
            last=effective_last,
            out=out,
            cache=finance_cache,
            offline=False,
            refresh=refresh,
            peers=options.get("peers", "auto"),
            peer_min=options.get("peer_min"),
            peer_max=options.get("peer_max"),
        )
    elif kind == "rud":
        from municipal_framework import rud

        effective_first = int(first) if first is not None else 2024
        if effective_first < 2024 and "fiscal" in options["closure"]:
            effective_first = 2024
        if "fiscal" in options["closure"] and "demography" in selected:
            desired_population_reference_year = selected["demography"]["opening_year"] + 1
            effective_last = max(
                today.year,
                int(through) if through is not None else today.year,
                desired_population_reference_year,
            )
            if effective_last > today.year:
                raise ValueError(
                    "RUD statutory population reference year "
                    f"{desired_population_reference_year} is later than current year "
                    f"{today.year}; fiscal scenarios require verified statutory periods"
                )
        elif through is not None:
            effective_last = min(int(through), today.year)
        else:
            effective_last = today.year
        if effective_last > today.year:
            raise ValueError(
                f"RUD requested year {effective_last} exceeds current year {today.year}"
            )
        if effective_first > effective_last:
            effective_first = effective_last
        as_of = options.get("as_of") or today.isoformat()
        suffix = f"from-{effective_first}-through-{effective_last}-asof-{as_of}"
        out = _auto_run_directory(runs_root, kind, suffix)
        invocation = {
            "first": effective_first,
            "last": effective_last,
            "as_of": str(as_of),
            "cache": finance_cache,
        }
        rud.run(
            query,
            district=district,
            first=effective_first,
            last=effective_last,
            out=out,
            cache=finance_cache,
            offline=False,
            refresh=refresh,
            as_of=as_of,
        )
    elif kind == "housing":
        from municipal_framework import housing

        effective_first = int(first) if first is not None else 2010
        demography = selected["demography"]
        effective_last = max(demography["opening_year"], int(through) if through else 0)
        suffix = f"from-{effective_first}-through-{effective_last}"
        out = _auto_run_directory(runs_root, kind, suffix)
        invocation = {
            "first": effective_first,
            "through": effective_last,
            "cache": housing_cache,
            "demography_cache": demography_cache,
        }
        housing.run(
            query,
            district=district,
            first=effective_first,
            through=effective_last,
            out=out,
            cache=housing_cache,
            demography_cache=demography_cache,
            offline=False,
            refresh=refresh,
        )
    elif kind == "fiscal":
        from municipal_framework import fiscal_scenarios

        suffix = f"to-{requested_to or 'full'}"
        out = _auto_run_directory(runs_root, kind, suffix)
        invocation = {
            "to": requested_to,
            "cache": finance_cache,
            "dependencies": {
                name: _execution_path(selected[name]["path"])
                for name in ("demography", "finance", "rud")
            },
        }
        fiscal_scenarios.run(
            query,
            district=district,
            runs_root=Path(runs_root),
            out=out,
            cache=finance_cache,
            demography_run=selected["demography"]["path"],
            finance_run=selected["finance"]["path"],
            rud_run=selected["rud"]["path"],
            to=requested_to,
            offline=False,
        )
    else:
        from municipal_framework import housing_demand

        suffix = f"to-{requested_to or 'full'}"
        out = _auto_run_directory(runs_root, kind, suffix)
        invocation = {
            "to": requested_to,
            "assumptions": copy.deepcopy(options.get("assumptions") or {}),
            "population_targets": options.get("population_targets"),
            "dependencies": {
                name: _execution_path(selected[name]["path"])
                for name in ("demography", "housing")
            },
        }
        housing_demand.run(
            query,
            district=district,
            runs_root=Path(runs_root),
            out=out,
            demography_run=selected["demography"]["path"],
            housing_run=selected["housing"]["path"],
            to=requested_to,
            assumptions=options.get("assumptions"),
            population_targets=options.get("population_targets"),
            offline=False,
        )
    candidate = dependencies.validate_candidate(out)
    if not dependencies.municipality_matches(candidate["municipality"], query, district):
        raise ValueError(f"Executed {kind} run belongs to another municipality")
    return candidate, {
        "out": _execution_path(out),
        "invocation": invocation,
    }


def _resolve_domains(
    query,
    district,
    requested,
    closure,
    topological,
    runs_root,
    overrides,
    options,
    rejected_candidates,
):
    explicit_candidates = {}
    for kind, path in overrides.items():
        if path is None:
            continue
        if kind not in closure:
            raise ValueError(
                f"Explicit {kind} override was supplied but {kind} is not required by "
                f"requested domains {list(requested)}"
            )
        explicit_candidates[kind] = _validate_explicit(kind, path)
    if explicit_candidates:
        municipality_codes = {candidate["municipality"]["code"] for candidate in explicit_candidates.values()}
        if len(municipality_codes) > 1:
            raise ValueError("Explicit overrides belong to different municipalities")
        for kind, candidate in explicit_candidates.items():
            if not dependencies.municipality_matches(candidate["municipality"], query, district):
                raise ValueError(
                    f"Explicit {kind} run belongs to another municipality: "
                    f"{candidate['municipality']}"
                )
    candidates_by_kind, nested = _scan_catalog(
        runs_root, query, district, list(explicit_candidates.values()), rejected_candidates
    )
    selected = {}
    decisions = {}
    failures = {}
    execution_domains = {}
    requested_to = options.get("requested_to")

    def fail(kind, code, reason, *, missing_dependencies=None, diagnostic=None):
        failure = {
            "status": "unavailable",
            "code": code,
            "reason": reason,
        }
        if missing_dependencies:
            failure["missing_dependencies"] = sorted(missing_dependencies)
        failures[kind] = failure
        decision = {
            "selection": "failed",
            "code": code,
            "reason": reason,
            "selected": None,
            "alternatives_considered": [],
        }
        if diagnostic is not None:
            decision["diagnostic"] = diagnostic
        decisions[kind] = decision

    def scope_priority(kind, role, candidate, current_selected):
        scope = _evaluate_domain_scope(
            kind, role, candidate, current_selected, options, requested_to
        )
        coverage = scope.get("coverage") or {}
        peers = coverage.get("peers") or {}
        dependency_minimum = scope.get("dependency_minimum_scope") or {}
        priority = (
            1 if coverage.get("status") == "consistent" else 0,
            1
            if dependency_minimum.get("status") in {"satisfied", "not_applicable"}
            else 0,
            1 if peers.get("satisfied", True) else 0,
            -len(coverage.get("omitted_requested_years") or []),
            -len(coverage.get("unsupported_requested_years") or []),
        )
        return priority, scope

    for kind in topological:
        contract_dependencies = dependencies.DOMAIN_CONTRACTS[kind]["dependencies"]
        missing_dependencies = [
            dependency for dependency in contract_dependencies if dependency not in selected
        ]
        if missing_dependencies:
            fail(
                kind,
                "dependency_unavailable",
                "required analytical dependency unavailable: "
                + ", ".join(missing_dependencies),
                missing_dependencies=missing_dependencies,
            )
            continue
        if kind in explicit_candidates:
            candidate = explicit_candidates[kind]
            # Recompute compatibility metadata such as housing coverage.
            reasons = _compatibility(kind, candidate, selected, options, requested_to)
            if reasons:
                raise ValueError(
                    f"Explicit {kind} run is incompatible with dependency/horizon scope: "
                    + "; ".join(reasons)
                )
            # Attach computed compatibility detail for downstream checks.
            if kind == "housing":
                from municipal_framework import housing_demand

                compatibility = housing_demand._housing_demography_compatibility(
                    candidate,
                    selected["demography"],
                    selected["demography"]["municipality"]["code"],
                    selected["demography"]["opening_year"],
                )
                candidate = copy.copy(candidate)
                candidate["coverage_compatibility"] = compatibility
            if kind == "rud" and "fiscal" in closure:
                from municipal_framework import fiscal_scenarios

                aligned = fiscal_scenarios._rud_aligned_period(
                    candidate, selected["demography"]["opening_year"] + 1
                )
                candidate = copy.copy(candidate)
                candidate["baseline_period"] = aligned
            selected[kind] = candidate
            decisions[kind] = {
                "selection": "explicit",
                "selected": dependencies.candidate_summary(candidate),
                "alternatives_considered": [],
                "selection_rule": "explicit validated override checked for identity and compatibility",
            }
            continue
        viable, incompatible = [], []
        for candidate in candidates_by_kind.get(kind, []):
            reasons = _compatibility(kind, candidate, selected, options, requested_to)
            if reasons:
                incompatible.append({"candidate": candidate, "reasons": reasons})
                rejected_candidates.append(
                    {
                        "path": _execution_path(candidate["path"]),
                        "kind": kind,
                        "fingerprint": candidate["fingerprint"],
                        "reason": "incompatible with composition scope: " + "; ".join(reasons),
                    }
                )
                continue
            if kind == "housing":
                from municipal_framework import housing_demand

                compatibility = housing_demand._housing_demography_compatibility(
                    candidate,
                    selected["demography"],
                    selected["demography"]["municipality"]["code"],
                    selected["demography"]["opening_year"],
                )
                candidate = copy.copy(candidate)
                candidate["coverage_compatibility"] = compatibility
            if kind == "rud" and "fiscal" in closure:
                from municipal_framework import fiscal_scenarios

                aligned = fiscal_scenarios._rud_aligned_period(
                    candidate, selected["demography"]["opening_year"] + 1
                )
                candidate = copy.copy(candidate)
                candidate["baseline_period"] = aligned
            viable.append(candidate)
        role = "requested" if kind in requested else "dependency"
        scenario_dependent = bool({"fiscal", "housing-demand"} & set(closure))
        if not viable and kind == "demography" and scenario_dependent and requested_to is None:
            raise ValueError(
                "Scenario-dependent composition (fiscal/housing-demand) requires --to YEAR "
                "when no validated demography projection run is available; history-only "
                "demography is not sufficient. Provide --to YEAR or acquire a projection "
                "run with municipal-framework demography <municipality> --to YEAR first."
            )
        if viable:
            scored = []
            for item in viable:
                priority, scope = scope_priority(kind, role, item, selected)
                scored.append((priority, item, scope))
            def domain_rank(entry):
                item_kind, item_candidate = kind, entry[1]
                if item_kind == "demography":
                    return _rank_demography(item_candidate, requested_to)
                if item_kind == "finance":
                    return _rank_finance(item_candidate)
                if item_kind == "rud":
                    return _rank_rud(item_candidate)
                if item_kind == "housing":
                    return _rank_housing(item_candidate)
                return _rank_composite(item_candidate)

            best = max(scored, key=lambda entry: (entry[0], domain_rank(entry)))
            chosen, chosen_scope = best[1], best[2]
            selected[kind] = chosen
            decisions[kind] = {
                "selection": "reused",
                "selected": dependencies.candidate_summary(chosen),
                "alternatives_considered": [
                    {
                        "fingerprint": item[1]["fingerprint"],
                        "state": item[1]["state"],
                        "scope_coverage_status": item[2].get("coverage", {}).get("status"),
                        "selected": item[1] is chosen,
                    }
                    for item in sorted(scored, key=lambda entry: str(entry[1]["fingerprint"]))
                ],
                "incompatible_candidates": [
                    {
                        "fingerprint": item["candidate"]["fingerprint"],
                        "reasons": item["reasons"],
                    }
                    for item in incompatible
                ],
                "selection_rule": (
                    "validated reusable run matching municipality, requested horizon, "
                    "requested coverage/peer scope and selected analytical dependency "
                    "identities; complete requested coverage preferred, then deterministic "
                    "domain ranking; shorter validated fallback retained with explicit limitation"
                ),
            }
            if (
                options.get("execute_missing")
                and chosen_scope.get("coverage", {}).get("status") != "consistent"
            ):
                try:
                    LOG.info(
                        "Composing domain %s: requesting complete coverage for requested scope",
                        kind,
                    )
                    executed, execution_info = _execute_domain(
                        kind, query, district, options, selected, runs_root
                    )
                    reasons = _compatibility(
                        kind, executed, selected, options, requested_to
                    )
                    if reasons:
                        raise ValueError(
                            "executed run is incompatible with composition scope: "
                            + "; ".join(reasons)
                        )
                    if kind == "housing":
                        from municipal_framework import housing_demand

                        compatibility = housing_demand._housing_demography_compatibility(
                            executed,
                            selected["demography"],
                            selected["demography"]["municipality"]["code"],
                            selected["demography"]["opening_year"],
                        )
                        executed = copy.copy(executed)
                        executed["coverage_compatibility"] = compatibility
                    if kind == "rud" and "fiscal" in closure:
                        from municipal_framework import fiscal_scenarios

                        aligned = fiscal_scenarios._rud_aligned_period(
                            executed, selected["demography"]["opening_year"] + 1
                        )
                        executed = copy.copy(executed)
                        executed["baseline_period"] = aligned
                    executed_priority, executed_scope = scope_priority(
                        kind, role, executed, selected
                    )
                    if executed_priority > best[0]:
                        selected[kind] = executed
                        execution_domains[kind] = execution_info
                        decisions[kind]["selection"] = "executed"
                        decisions[kind]["selected"] = dependencies.candidate_summary(
                            executed
                        )
                        decisions[kind]["execution"] = execution_info
                        decisions[kind]["acquisition_attempt"] = (
                            "completed_requested_scope_preferred_over_partial_fallback"
                        )
                    else:
                        decisions[kind]["acquisition_attempt"] = (
                            "completed_run_did_not_improve_requested_scope; validated "
                            "fallback retained"
                        )
                        decisions[kind]["acquisition_execution"] = execution_info
                except Exception as error:
                    decisions[kind]["acquisition_attempt"] = {
                        "code": "execution_failed",
                        "diagnostic": _sanitize_reason(str(error), runs_root),
                    }
            continue
        if not options.get("execute_missing"):
            diagnostic = (
                "automatic dependency execution is disabled ("
                + ("offline mode" if options.get("offline") else "disabled")
                + ")"
            )
            incompatible_reasons = sorted(
                {
                    reason
                    for item in incompatible
                    for reason in item.get("reasons", [])
                }
            )
            reason = "no validated compatible run available for requested scope"
            if incompatible_reasons:
                reason += ": " + "; ".join(incompatible_reasons[:5])
            fail(
                kind,
                "no_compatible_run",
                reason,
                diagnostic=diagnostic,
            )
            continue
        try:
            LOG.info("Composing domain %s: executing missing/incompatible run", kind)
            executed, execution_info = _execute_domain(
                kind, query, district, options, selected, runs_root
            )
            reasons = _compatibility(kind, executed, selected, options, requested_to)
            if reasons:
                raise ValueError(
                    "executed run is incompatible with composition scope: " + "; ".join(reasons)
                )
            if kind == "housing":
                from municipal_framework import housing_demand

                compatibility = housing_demand._housing_demography_compatibility(
                    executed,
                    selected["demography"],
                    selected["demography"]["municipality"]["code"],
                    selected["demography"]["opening_year"],
                )
                executed = copy.copy(executed)
                executed["coverage_compatibility"] = compatibility
            if kind == "rud" and "fiscal" in closure:
                from municipal_framework import fiscal_scenarios

                aligned = fiscal_scenarios._rud_aligned_period(
                    executed, selected["demography"]["opening_year"] + 1
                )
                executed = copy.copy(executed)
                executed["baseline_period"] = aligned
            selected[kind] = executed
            execution_domains[kind] = execution_info
            decisions[kind] = {
                "selection": "executed",
                "selected": dependencies.candidate_summary(executed),
                "alternatives_considered": [],
                "execution": execution_info,
                "selection_rule": (
                    "standard domain workflow executed because no compatible reusable run "
                    "was available; shared verified source caches reused"
                ),
            }
        except Exception as error:
            fail(
                kind,
                "execution_failed",
                "standard domain workflow execution failed; see execution metadata",
                diagnostic=_sanitize_reason(str(error), runs_root),
            )
    selected_by_request = {
        kind: kind in selected for kind in topological
    }
    try:
        _, nested_after = dependencies.discover_run_directories(runs_root)
    except OSError:
        nested_after = []
    nested_all = sorted(
        {path.resolve() for path in [*nested, *nested_after]},
        key=lambda item: item.as_posix(),
    )
    return selected, decisions, failures, execution_domains, nested_all, selected_by_request


# ---------------------------------------------------------------------------
# Cross-domain consistency and summaries
# ---------------------------------------------------------------------------


def _check(
    check_id,
    domains,
    comparison,
    status,
    *,
    is_contradiction=False,
    reference_dates="",
    checked_years=None,
    comparable_years=None,
    skipped_years=None,
    mismatch_count=0,
    policy="",
    detail=None,
):
    return {
        "check_id": check_id,
        "domains": list(domains),
        "comparison": comparison,
        "status": status,
        "is_contradiction": bool(is_contradiction),
        "reference_dates": reference_dates,
        "checked_years": sorted(checked_years or []),
        "comparable_years": sorted(comparable_years or []),
        "skipped_years": skipped_years or [],
        "mismatch_count": int(mismatch_count),
        "policy": policy,
        "detail": detail if detail is not None else {},
    }


def _load_demography_demographics(candidate):
    annual_rows = read_csv(candidate["result_dir"] / "annual.csv")
    annual = {}
    breaks = {"territorial": [], "census": []}
    for row in annual_rows:
        year = _int(row.get("year"))
        if year is None:
            continue
        population = _float(row.get("population"))
        if population is not None:
            annual[year] = {
                "population": population,
                "territorial_break": _is_true(row.get("territorial_break")),
                "census_break": _is_true(row.get("census_break")),
                "rate_population": _float(row.get("rate_population")),
                "denominator_basis": row.get("denominator_basis"),
            }
        if _is_true(row.get("territorial_break")):
            breaks["territorial"].append(year)
        if _is_true(row.get("census_break")):
            breaks["census"].append(year)
    projection = {}
    scenarios = set()
    for row in _read_csv_optional(candidate["result_dir"] / "projection.csv"):
        scenario = row.get("scenario")
        reference = str(row.get("reference_date") or "")
        year = _int(reference[:4])
        opening = _float(row.get("opening_population"))
        closing = _float(row.get("closing_population"))
        if not scenario or year is None:
            continue
        if opening is not None and closing is not None:
            projection[(scenario, year)] = {
                "opening_population": opening,
                "closing_population": closing,
                "reference_date": reference,
                "status": row.get("status"),
            }
        scenarios.add(scenario)
    opening_year = candidate.get("opening_year")
    end_year = candidate.get("end_year")
    projection_available = bool(candidate.get("projection_available", True))
    return {
        "annual": annual,
        "projection": projection,
        "scenarios": sorted(scenarios) if projection_available else [],
        "opening_year": opening_year,
        "end_year": end_year,
        "projection_available": projection_available,
        "request_first": candidate.get("request_first"),
        "request_last": candidate.get("request_last"),
        "breaks": {key: sorted(set(value)) for key, value in breaks.items()},
        "observed_years": [year for year in sorted(annual) if year <= opening_year]
        if opening_year is not None
        else sorted(annual),
    }


def _load_housing_data(candidate, code):
    annual_rows = read_csv(candidate["result_dir"] / "annual_construction.csv")
    by_year = {}
    method_break_years = set()
    territorial_break_years = set()
    for row in annual_rows:
        if str(row.get("municipality_code")) != str(code):
            continue
        year = _int(row.get("year"))
        if year is None:
            continue
        by_year[year] = row
        if _is_true(row.get("housing_method_break")):
            method_break_years.add(year)
        if _is_true(row.get("territorial_break")):
            territorial_break_years.add(year)
    population = {}
    skipped = {}
    for year, row in by_year.items():
        raw = row.get("population")
        status = row.get("population_status") or row.get("status")
        accepted = (
            raw not in (None, "")
            and status in {"verified", "limited", "observed"}
            and row.get("status") != "rejected"
        )
        value = _float(raw) if accepted else None
        if value is not None:
            if _is_true(row.get("territorial_break")):
                skipped[year] = "territorial_break_reference_not_comparable"
            else:
                population[year] = value
    return {
        "by_year": by_year,
        "population": population,
        "skipped": skipped,
        "method_break_years": sorted(method_break_years),
        "territorial_break_years": sorted(territorial_break_years),
    }


def _load_finance_data(candidate):
    rows = read_csv(candidate["result_dir"] / "annual.csv")
    actual = {}
    for row in rows:
        if row.get("budget_stage") != "actual":
            continue
        year = _int(row.get("year"))
        if year is None:
            continue
        if (
            row.get("tax_revenue_czk_nominal") in (None, "")
            and row.get("total_revenue_czk_nominal") in (None, "")
        ):
            continue
        actual[year] = row
    parameters = candidate.get("parameters") or {}
    validation = candidate.get("validation") or {}
    exposure = {}
    exposure_basis = None
    by_year = parameters.get("population_exposure_by_year")
    if isinstance(by_year, dict) and by_year:
        for year_key, value in by_year.items():
            year_value = _int(year_key)
            number = _float(value)
            if year_value is not None and number is not None:
                exposure[year_value] = number
        exposure_basis = "same_year_year_end_closing_population"
    elif isinstance((validation.get("population_exposure") or {}).get("by_year"), dict):
        for year_key, value in validation["population_exposure"]["by_year"].items():
            year_value = _int(year_key)
            number = _float(value)
            if year_value is not None and number is not None:
                exposure[year_value] = number
        exposure_basis = "same_year_year_end_closing_population"
    else:
        for entity in parameters.get("accounting_entities", []) or []:
            year = _int(entity.get("year"))
            value = _float(entity.get("population_exposure"))
            if year is not None and value is not None:
                exposure[year] = value
        if exposure:
            exposure_basis = "legacy_undated_exposure_compared_to_prior_year_end"
    reference_date = (
        (validation.get("population_exposure") or {}).get("reference_date")
        if isinstance(validation.get("population_exposure"), dict)
        else None
    )
    annual_exposure = {}
    for year_value, row in actual.items():
        value = _float(row.get("population_exposure"))
        if value is not None:
            annual_exposure[year_value] = value
    return {
        "actual": actual,
        "exposure": exposure,
        "exposure_basis": exposure_basis,
        "exposure_reference_date": reference_date,
        "annual_exposure": annual_exposure,
    }


def _load_rud_data(candidate):
    periods = read_csv(candidate["result_dir"] / "periods.csv")
    model_basis = read_csv(candidate["result_dir"] / "model_basis.csv")
    observed = _read_csv_optional(candidate["result_dir"] / "observed_annual.csv")
    return {"periods": periods, "model_basis": model_basis, "observed": observed}


def _load_fiscal_data(candidate):
    annual = read_csv(candidate["result_dir"] / "annual.csv")
    horizon = read_csv(candidate["result_dir"] / "horizon_summary.csv")
    by_scenario_year = {}
    scenarios = set()
    for row in annual:
        scenario = row.get("scenario")
        year = _int(row.get("year"))
        if scenario is None or year is None:
            continue
        scenarios.add(scenario)
        by_scenario_year[(scenario, year)] = row
    horizon_by_scenario = {row.get("scenario"): row for row in horizon}
    return {
        "annual": annual,
        "horizon": horizon,
        "by_scenario_year": by_scenario_year,
        "horizon_by_scenario": horizon_by_scenario,
        "scenarios": sorted(scenarios),
    }


def _load_housing_demand_data(candidate):
    annual = read_csv(candidate["result_dir"] / "demand_scenarios_annual.csv")
    horizon = read_csv(candidate["result_dir"] / "horizon_summary.csv")
    population = {}
    population_conflicts = []
    for row in annual:
        if row.get("status") != "conditional_scenario":
            continue
        scenario = row.get("demographic_scenario")
        year = _int(row.get("year"))
        value = _float(row.get("population"))
        if scenario is None or year is None or value is None:
            continue
        key = (scenario, year)
        if key in population and not _close(population[key], value):
            population_conflicts.append(
                {
                    "scenario": scenario,
                    "year": year,
                    "first": population[key],
                    "conflicting": value,
                }
            )
        else:
            population[key] = value
    horizon_by_id = {row.get("scenario_id"): row for row in horizon}
    return {
        "annual": annual,
        "horizon": horizon,
        "population": population,
        "population_conflicts": population_conflicts,
        "horizon_by_id": horizon_by_id,
    }


def _load_domain_data(selected, code):
    loaded = {}
    if "demography" in selected:
        loaded["demography"] = _load_demography_demographics(selected["demography"])
    if "finance" in selected:
        loaded["finance"] = _load_finance_data(selected["finance"])
    if "rud" in selected:
        loaded["rud"] = _load_rud_data(selected["rud"])
    if "housing" in selected:
        loaded["housing"] = _load_housing_data(selected["housing"], code)
    if "fiscal" in selected:
        loaded["fiscal"] = _load_fiscal_data(selected["fiscal"])
    if "housing-demand" in selected:
        loaded["housing-demand"] = _load_housing_demand_data(selected["housing-demand"])
    return loaded


def _build_consistency(
    selected, data, requested_to, closure, requested, failures
):
    checks = []
    present = set(selected)

    # 1. Municipality identity and territorial validity.
    municipalities = {
        kind: candidate["municipality"] for kind, candidate in selected.items()
    }
    codes = {str(item.get("code")) for item in municipalities.values()}
    valid_code = all(bool(re.fullmatch(r"[0-9]{6}", code or "")) for code in codes)
    names = {dependencies.normalized(item.get("name")) for item in municipalities.values()}
    districts = {
        dependencies.normalized(item.get("district"))
        for item in municipalities.values()
        if item.get("district")
    }
    identity_status = (
        "consistent"
        if selected
        and len(codes) == 1
        and valid_code
        and len(names - {""}) <= 1
        and len(districts) <= 1
        else "mismatch"
        if selected
        else "unavailable"
    )
    checks.append(
        _check(
            "municipality_identity",
            sorted(selected),
            "official municipality code, name and district consistency across selected domains",
            identity_status,
            is_contradiction=identity_status == "mismatch",
            mismatch_count=0 if identity_status == "consistent" else 1,
            policy="all domains must identify the same official municipality before evidence is combined",
            detail={
                "codes": sorted(codes),
                "names": sorted(names),
                "districts": sorted(districts),
                "municipalities": municipalities,
            },
        )
    )

    # 2. Dependency graph and contract versions.
    graph_check = dependencies.validate_dependency_graph()
    contract_versions = {kind: _domain_contract_version(candidate) for kind, candidate in selected.items()}
    supported_versions = {
        kind: dependencies.DOMAIN_CONTRACTS[kind]["analytical_contract_version"]
        for kind in selected
    }
    graph_ok = graph_check["status"] == "passed" and all(
        contract_versions[kind] == supported_versions[kind] for kind in selected
    )
    checks.append(
        _check(
            "dependency_graph_and_contracts",
            sorted(selected),
            "acyclic dependency graph, requested dependency closure and supported analytical contract versions",
            "consistent" if graph_ok else "mismatch",
            is_contradiction=not graph_ok,
            mismatch_count=0 if graph_ok else 1,
            policy="required dependencies are included automatically; unsupported or cyclic contracts are rejected",
            detail={
                "closure": list(closure),
                "contract_versions": contract_versions,
                "supported_versions": supported_versions,
                "graph_errors": graph_check["errors"],
            },
        )
    )

    # 3. Requested scope completeness (partial failure is explicit, not silent reduction).
    scope_ok = all(kind in selected for kind in closure)
    checks.append(
        _check(
            "domain_scope_completeness",
            list(requested),
            "requested domains and their recursive analytical dependencies are available",
            "consistent" if scope_ok else "unavailable",
            mismatch_count=0,
            policy="missing or failed domains remain explicit unavailable areas; successful independent domains are preserved without substituting zero",
            detail={
                "requested_domains": list(requested),
                "required_domains": list(closure),
                "selected_domains": sorted(selected),
                "failed_domains": failures,
            },
        )
    )

    # 4. Demography/housing same-date annual population overlap.
    if {"demography", "housing"} <= present:
        from municipal_framework import housing_demand

        compatibility = housing_demand._housing_demography_compatibility(
            selected["housing"],
            selected["demography"],
            selected["demography"]["municipality"]["code"],
            selected["demography"]["opening_year"],
        )
        mismatches = compatibility["mismatches"]
        status = (
            "mismatch"
            if mismatches
            else "limited"
            if compatibility.get("skipped_years") or compatibility["status"] == "unavailable"
            else "consistent"
        )
        checks.append(
            _check(
                "population_demography_housing_same_date",
                ["demography", "housing"],
                "same-date year-end annual population accepted by demography and housing",
                status,
                is_contradiction=bool(mismatches),
                reference_dates="31 December annual population in both domains; March census is not compared to year-end annual stock",
                comparable_years=compatibility["comparable_years"],
                skipped_years=compatibility.get("skipped_years", []),
                mismatch_count=len(mismatches),
                policy="same-date accepted population values must agree; territorial-break years are skipped rather than forced equal",
                detail=compatibility,
            )
        )
    # 5. Finance population exposure (dated 1 January Y) versus demography 31 December Y-1.
    if {"finance", "demography"} <= present:
        annual = data["demography"]["annual"]
        exposure = data["finance"]["exposure"]
        basis = data["finance"].get("exposure_basis")
        same_year = basis == "same_year_year_end_closing_population"
        comparable, skipped, mismatches = [], [], []
        for year, value in sorted(exposure.items()):
            source_year = year if same_year else year - 1
            source = annual.get(source_year)
            if source is None:
                skipped.append({"year": year, "reference_year": source_year, "reason": "demography_population_unavailable"})
                continue
            if source["territorial_break"]:
                skipped.append({"year": year, "reference_year": source_year, "reason": "territorial_break_reference_not_comparable"})
                continue
            comparable.append(year)
            if not _close(value, source["population"]):
                mismatches.append(
                    {
                        "finance_year": year,
                        "demography_reference_year": source_year,
                        "finance_population_exposure": value,
                        "demography_population": source["population"],
                        "difference": value - source["population"],
                    }
                )
        status = (
            "mismatch"
            if mismatches
            else "limited"
            if skipped
            else "consistent"
            if comparable
            else "unavailable"
        )
        reference_note = (
            "finance dated year-end population exposure at 31 December Y versus demography year-end population at 31 December Y"
            if same_year
            else "legacy finance accounting-entity exposure for finance year Y compared to demography year-end population at 31 December Y-1 (1 January Y reference)"
        )
        checks.append(
            _check(
                "population_finance_exposure_same_reference_date",
                ["finance", "demography"],
                "finance dated population exposure versus demography annual population at the same reference date",
                status,
                is_contradiction=bool(mismatches),
                reference_dates=reference_note,
                checked_years=[item["year"] for item in skipped if isinstance(item, dict)] + comparable,
                comparable_years=comparable,
                skipped_years=skipped,
                mismatch_count=len(mismatches),
                policy="official dated population exposure is distinct from mid-year rate denominators; same reference-date values are reconciled and territorial breaks skipped",
                detail={
                    "mismatches": mismatches,
                    "exposure_series": exposure,
                    "exposure_basis": basis,
                    "exposure_reference_date": data["finance"].get("exposure_reference_date"),
                    "demography_rate_population_basis": {
                        year: {
                            "rate_population": item.get("rate_population"),
                            "denominator_basis": item.get("denominator_basis"),
                        }
                        for year, item in sorted(annual.items())
                        if year in exposure
                    },
                },
            )
        )

    # 6. Fiscal population inputs versus demography projection scenarios.
    if {"fiscal", "demography"} <= present:
        projection = data["demography"]["projection"]
        opening_year = data["demography"]["opening_year"]
        comparable, skipped, mismatches = [], [], []
        for (scenario, year), row in sorted(data["fiscal"]["by_scenario_year"].items()):
            if scenario == "constant_population_baseline":
                continue
            value = _float(row.get("population_input"))
            if value is None:
                skipped.append({"scenario": scenario, "year": year, "reason": "fiscal_population_input_unavailable"})
                continue
            reference_year = year - 1
            if year == opening_year + 1:
                source = projection.get((scenario, year))
                expected = source["opening_population"] if source else None
                source_year = opening_year
            else:
                source = projection.get((scenario, reference_year))
                expected = source["closing_population"] if source else None
                source_year = reference_year
            if expected is None:
                skipped.append({"scenario": scenario, "year": year, "reason": "demography_projection_row_unavailable"})
                continue
            comparable.append(year)
            if not _close(value, expected):
                mismatches.append(
                    {
                        "scenario": scenario,
                        "fiscal_year": year,
                        "demography_reference_year": source_year,
                        "fiscal_population_input": value,
                        "demography_population": expected,
                        "difference": value - expected,
                    }
                )
        status = "mismatch" if mismatches else "limited" if skipped else "consistent" if comparable else "unavailable"
        checks.append(
            _check(
                "population_fiscal_demography_scenarios",
                ["fiscal", "demography"],
                "fiscal scenario population_input versus demography projection opening/closing population at the same 1 January reference instant",
                status,
                is_contradiction=bool(mismatches),
                reference_dates="fiscal year Y population_input dated Y-01-01 equals demography projection closing population for Y-1 (or opening population for first fiscal year)",
                checked_years=sorted({row["year"] for row in data["fiscal"]["by_scenario_year"].values()}),
                comparable_years=comparable,
                skipped_years=skipped,
                mismatch_count=len(mismatches),
                policy="fiscal scenario populations must trace to the selected demographic scenario projection, not an independent population assumption",
                detail={"mismatches": mismatches},
            )
        )

    # 7. Housing-demand scenario population versus demography projection.
    if {"housing-demand", "demography"} <= present:
        projection = data["demography"]["projection"]
        annual = data["demography"]["annual"]
        opening_year = data["demography"]["opening_year"]
        opening_population = None
        if opening_year in annual:
            opening_population = annual[opening_year]["population"]
        comparable, skipped, mismatches = [], [], []
        for (scenario, year), value in sorted(data["housing-demand"]["population"].items()):
            if scenario == "constant_population":
                expected = opening_population
                source_year = opening_year
            else:
                row = projection.get((scenario, year))
                expected = row["closing_population"] if row else None
                source_year = year
            if expected is None:
                skipped.append({"scenario": scenario, "year": year, "reason": "demography_projection_row_unavailable"})
                continue
            comparable.append(year)
            if not _close(value, expected):
                mismatches.append(
                    {
                        "scenario": scenario,
                        "year": year,
                        "housing_demand_population": value,
                        "demography_population": expected,
                        "difference": value - expected,
                    }
                )
        conflicts = data["housing-demand"]["population_conflicts"]
        if conflicts:
            mismatches.extend(
                {"scenario": item["scenario"], "year": item["year"], "reason": "housing_demand_combination_population_conflict", "detail": item}
                for item in conflicts
            )
        status = "mismatch" if mismatches else "limited" if skipped else "consistent" if comparable else "unavailable"
        checks.append(
            _check(
                "population_housing_demand_demography_scenarios",
                ["housing-demand", "demography"],
                "housing-demand scenario population versus demography projection closing population for the same calendar year",
                status,
                is_contradiction=bool(mismatches),
                reference_dates="housing-demand year Y population uses demography projection 31 December Y closing population; constant_population baseline equals observed opening population",
                checked_years=sorted({key[1] for key in data["housing-demand"]["population"]}),
                comparable_years=comparable,
                skipped_years=skipped,
                mismatch_count=len(mismatches),
                policy="conditional household/dwelling scenarios must use the validated demographic population path without fabricating or double-counting migration",
                detail={"mismatches": mismatches[:50], "mismatch_count": len(mismatches), "source_years": [source_year]},
            )
        )

    # 8. Fiscal and housing-demand scenario population inputs at overlapping reference dates.
    if {"fiscal", "housing-demand"} <= present:
        fiscal_rows = data["fiscal"]["by_scenario_year"]
        hd_population = data["housing-demand"]["population"]
        first_fiscal_year = selected["fiscal"]["first_fiscal_year"]
        comparable, skipped, mismatches = [], [], []
        for (scenario, year), row in sorted(fiscal_rows.items()):
            if scenario == "constant_population_baseline":
                continue
            value = _float(row.get("population_input"))
            if value is None or year <= first_fiscal_year:
                continue
            reference_population = hd_population.get((scenario, year - 1))
            if reference_population is None:
                skipped.append({"scenario": scenario, "fiscal_year": year, "housing_demand_reference_year": year - 1, "reason": "housing_demand_previous_year_population_unavailable"})
                continue
            comparable.append(year)
            if not _close(value, reference_population):
                mismatches.append(
                    {
                        "scenario": scenario,
                        "fiscal_year": year,
                        "housing_demand_reference_year": year - 1,
                        "fiscal_population_input": value,
                        "housing_demand_population": reference_population,
                        "difference": value - reference_population,
                    }
                )
        status = "mismatch" if mismatches else "limited" if skipped else "consistent" if comparable else "unavailable"
        checks.append(
            _check(
                "population_fiscal_housing_demand_scenario_inputs",
                ["fiscal", "housing-demand"],
                "fiscal year Y population_input versus housing-demand year Y-1 population for the same demographic scenario",
                status,
                is_contradiction=bool(mismatches),
                reference_dates="fiscal year Y input is dated Y-01-01; housing-demand year Y-1 population is the 31 December Y-1 closing stock",
                checked_years=sorted({item[1] for item in fiscal_rows}),
                comparable_years=comparable,
                skipped_years=skipped,
                mismatch_count=len(mismatches),
                policy="both conditional domains must use the same validated demographic scenario population path at matching dates",
                detail={"mismatches": mismatches},
            )
        )

    # 9. Scenario identity sets and 10. horizons.
    demography_scenarios = set(data["demography"]["scenarios"]) if "demography" in data else None
    fiscal_scenarios = (
        set(data["fiscal"]["scenarios"]) - {"constant_population_baseline"}
        if "fiscal" in data
        else None
    )
    hd_scenarios = None
    hd_available_scenarios = None
    hd_unavailable_scenarios = set()
    if "housing-demand" in selected:
        hd_params = selected["housing-demand"].get("parameters") or {}
        hd_scenario_map = hd_params.get("demographic_scenarios") or {}
        hd_scenarios = set(hd_scenario_map.keys())
        hd_available_scenarios = {
            name
            for name, info in hd_scenario_map.items()
            if str((info or {}).get("status") or "").startswith("available")
        }
        hd_unavailable_scenarios = hd_scenarios - hd_available_scenarios
    if {"demography", "fiscal"} <= present:
        missing = sorted(demography_scenarios - fiscal_scenarios)
        extra = sorted(fiscal_scenarios - demography_scenarios)
        status = "consistent" if not missing and not extra else "mismatch"
        checks.append(
            _check(
                "scenario_identities_demography_fiscal",
                ["demography", "fiscal"],
                "demographic scenario identities present in both projection and conditional fiscal outputs",
                status,
                is_contradiction=status == "mismatch",
                mismatch_count=len(missing) + len(extra),
                policy="fiscal conditional scenarios retain the validated demographic scenario identities and do not invent equivalent scenarios",
                detail={
                    "demography_scenarios": sorted(demography_scenarios),
                    "fiscal_scenarios": sorted(fiscal_scenarios),
                    "missing_from_fiscal": missing,
                    "extra_in_fiscal": extra,
                },
            )
        )
    if {"demography", "housing-demand"} <= present:
        expected = demography_scenarios | {"constant_population"}
        missing = sorted(expected - hd_scenarios)
        extra_available = sorted(hd_available_scenarios - expected)
        extra_unavailable = sorted(hd_unavailable_scenarios - expected)
        contradiction = bool(missing or extra_available)
        status = (
            "mismatch"
            if contradiction
            else "limited"
            if extra_unavailable
            else "consistent"
        )
        checks.append(
            _check(
                "scenario_identities_demography_housing_demand",
                ["demography", "housing-demand"],
                "demographic scenario identities in housing-demand, including the explicit constant-population baseline",
                status,
                is_contradiction=contradiction,
                mismatch_count=len(missing) + len(extra_available),
                policy="available housing-demand scenarios correspond to validated demography scenarios plus an explicit constant-population baseline; explicitly unavailable scenario records remain isolated",
                detail={
                    "demography_scenarios": sorted(demography_scenarios),
                    "housing_demand_scenarios": sorted(hd_scenarios),
                    "housing_demand_available_scenarios": sorted(hd_available_scenarios),
                    "housing_demand_unavailable_scenarios": sorted(hd_unavailable_scenarios),
                    "missing_from_housing_demand": missing,
                    "extra_available_in_housing_demand": extra_available,
                    "extra_unavailable_in_housing_demand": extra_unavailable,
                },
            )
        )
    horizon_mismatches = []
    if "demography" in selected:
        demography = selected["demography"]
        opening_year = demography["opening_year"]
        effective_horizon = _effective_horizon(selected, requested_to)
        if "fiscal" in selected:
            fiscal = selected["fiscal"]
            if fiscal["first_fiscal_year"] != opening_year + 1:
                horizon_mismatches.append(
                    {
                        "domain": "fiscal",
                        "field": "first_fiscal_year",
                        "expected": opening_year + 1,
                        "observed": fiscal["first_fiscal_year"],
                    }
                )
            if fiscal["last_fiscal_year"] != effective_horizon:
                if not (
                    requested_to is not None
                    and effective_horizon is not None
                    and fiscal["last_fiscal_year"] > effective_horizon
                ):
                    horizon_mismatches.append(
                        {
                            "domain": "fiscal",
                            "field": "last_fiscal_year",
                            "expected": effective_horizon,
                            "observed": fiscal["last_fiscal_year"],
                        }
                    )
            if "fiscal" in data:
                fiscal_years = {
                    year
                    for scenario, year in data["fiscal"]["by_scenario_year"]
                    if scenario != "constant_population_baseline"
                }
                expected_years = set(
                    range(
                        fiscal["first_fiscal_year"],
                        (effective_horizon or fiscal["last_fiscal_year"]) + 1,
                    )
                )
                if fiscal_years and fiscal_years != expected_years:
                    horizon_mismatches.append(
                        {
                            "domain": "fiscal",
                            "field": "annual.csv_year_coverage",
                            "expected": sorted(expected_years),
                            "observed": sorted(fiscal_years),
                        }
                    )
        if "housing-demand" in selected:
            hd = selected["housing-demand"]
            if hd["opening_year"] != opening_year:
                horizon_mismatches.append(
                    {
                        "domain": "housing-demand",
                        "field": "opening_year",
                        "expected": opening_year,
                        "observed": hd["opening_year"],
                    }
                )
            if hd["horizon_year"] != effective_horizon:
                if not (
                    requested_to is not None
                    and effective_horizon is not None
                    and hd["horizon_year"] > effective_horizon
                ):
                    horizon_mismatches.append(
                        {
                            "domain": "housing-demand",
                            "field": "horizon_year",
                            "expected": effective_horizon,
                            "observed": hd["horizon_year"],
                        }
                    )
            if "housing-demand" in data:
                hd_years = {key[1] for key in data["housing-demand"]["population"]}
                expected_years = set(
                    range(
                        hd["opening_year"] + 1,
                        (effective_horizon or hd["horizon_year"]) + 1,
                    )
                )
                if hd_years and hd_years != expected_years:
                    horizon_mismatches.append(
                        {
                            "domain": "housing-demand",
                            "field": "demand_scenarios_annual.csv_year_coverage",
                            "expected": sorted(expected_years),
                            "observed": sorted(hd_years),
                        }
                    )
        if "housing" in selected and selected["housing"]["last_year"] < opening_year:
            horizon_mismatches.append(
                {
                    "domain": "housing",
                    "field": "last_year",
                    "expected": f">={opening_year}",
                    "observed": selected["housing"]["last_year"],
                }
            )
    elif {"fiscal", "housing-demand"} <= present:
        # Without demography in the selected set this should not occur under the
        # contract graph; retain a defensive inconsistency record.
        horizon_mismatches.append(
            {
                "domain": "fiscal/housing-demand",
                "field": "demography_dependency",
                "expected": "selected",
                "observed": None,
            }
        )
    if {"demography", "fiscal"} <= present or {"demography", "housing-demand"} <= present or {"demography", "housing"} <= present:
        checks.append(
            _check(
                "scenario_horizons",
                [kind for kind in ("demography", "housing", "fiscal", "housing-demand") if kind in present],
                "opening year, first projected year and effective final horizon across scenario domains",
                "consistent" if not horizon_mismatches else "mismatch",
                is_contradiction=bool(horizon_mismatches),
                mismatch_count=len(horizon_mismatches),
                policy="conditional scenarios must share a compatible opening year and requested horizon; missing dependencies never silently reduce scope",
                detail={
                    "requested_to": requested_to,
                    "effective_horizon": _effective_horizon(selected, requested_to),
                    "clipped_upstream_horizons": {
                        kind: {
                            "upstream_horizon": (
                                selected[kind].get("last_fiscal_year")
                                if kind == "fiscal"
                                else selected[kind].get("horizon_year")
                            ),
                            "effective_horizon": _effective_horizon(
                                selected, requested_to
                            ),
                        }
                        for kind in ("fiscal", "housing-demand")
                        if kind in selected
                        and _effective_horizon(selected, requested_to) is not None
                        and (
                            selected[kind].get("last_fiscal_year")
                            if kind == "fiscal"
                            else selected[kind].get("horizon_year")
                        )
                        > _effective_horizon(selected, requested_to)
                    },
                    "mismatches": horizon_mismatches,
                },
            )
        )

    # 11. Baseline population consistency.
    baseline_mismatches = []
    baseline_values = {}
    if {"demography", "fiscal"} <= present:
        annual = data["demography"]["annual"]
        opening_year = data["demography"]["opening_year"]
        observed_opening = annual.get(opening_year, {}).get("population")
        fiscal_baseline = _float((selected["fiscal"].get("parameters") or {}).get("baseline_population"))
        baseline_values["demography_opening_population"] = observed_opening
        baseline_values["fiscal_baseline_population"] = fiscal_baseline
        if observed_opening is None or fiscal_baseline is None or not _close(observed_opening, fiscal_baseline):
            baseline_mismatches.append(
                {
                    "field": "fiscal_baseline_population",
                    "demography_opening_population": observed_opening,
                    "fiscal_baseline_population": fiscal_baseline,
                }
            )
        first_fiscal_year = selected["fiscal"]["first_fiscal_year"]
        first_rows = [
            row
            for (scenario, year), row in data["fiscal"]["by_scenario_year"].items()
            if year == first_fiscal_year
        ]
        for row in first_rows:
            value = _float(row.get("population_input"))
            if value is not None and observed_opening is not None and not _close(value, observed_opening):
                baseline_mismatches.append(
                    {
                        "field": "first_fiscal_year_population_input",
                        "scenario": row.get("scenario"),
                        "expected": observed_opening,
                        "observed": value,
                    }
                )
        projection = data["demography"]["projection"]
        first_year = opening_year + 1
        for scenario in sorted(data["demography"]["scenarios"]):
            row = projection.get((scenario, first_year))
            if row and observed_opening is not None and not _close(row["opening_population"], observed_opening):
                baseline_mismatches.append(
                    {
                        "field": "projection_opening_population",
                        "scenario": scenario,
                        "expected": observed_opening,
                        "observed": row["opening_population"],
                    }
                )
    if baseline_values:
        checks.append(
            _check(
                "scenario_population_baseline",
                ["demography", "fiscal"],
                "observed opening population, projected scenario opening populations and fiscal baseline population agree",
                "consistent" if not baseline_mismatches else "mismatch",
                is_contradiction=bool(baseline_mismatches),
                mismatch_count=len(baseline_mismatches),
                policy="all conditional scenarios start from the same validated observed opening population",
                detail={"values": baseline_values, "mismatches": baseline_mismatches},
            )
        )

    # 12. Units and distinct statistical concepts.
    unit_mismatches = []
    unit_detail = {}
    if "housing-demand" in selected:
        params = selected["housing-demand"].get("parameters") or {}
        baseline = params.get("baseline_observed") or {}
        validation_baseline = ((selected["housing-demand"].get("validation") or {}).get("baseline") or {})
        unit_detail = {
            "baseline_observed": baseline,
            "units": validation_baseline.get("units"),
            "stock_flow_identities": (selected["housing-demand"].get("validation") or {}).get("stock_flow_identities"),
        }
        occupied = _float(baseline.get("dwellings_occupied"))
        unoccupied = _float(baseline.get("dwellings_unoccupied"))
        total = _float(baseline.get("dwellings_total"))
        if None not in (occupied, unoccupied, total) and not _close(occupied + unoccupied, total):
            unit_mismatches.append(
                {
                    "field": "census_dwellings_total_identity",
                    "occupied": occupied,
                    "unoccupied": unoccupied,
                    "total": total,
                }
            )
        units = validation_baseline.get("units") or {}
        expected_units = {
            "population": "persons",
            "households": "households",
            "dwellings": "dwellings",
        }
        for field, label in expected_units.items():
            if units.get(field) != label:
                unit_mismatches.append(
                    {"field": f"units.{field}", "expected": label, "observed": units.get(field)}
                )
        for field in (
            "households_total",
            "dwellings_occupied",
            "dwellings_total",
            "residents_in_dwellings",
            "population_2021",
            "household_members",
        ):
            value = _float(baseline.get(field))
            if value is not None and value < 0:
                unit_mismatches.append({"field": field, "reason": "negative_count", "value": value})
        stock_flow = (selected["housing-demand"].get("validation") or {}).get("stock_flow_identities") or {}
        if stock_flow and stock_flow.get("status") != "passed":
            unit_mismatches.append(
                {"field": "stock_flow_identities", "status": stock_flow.get("status")}
            )
    if "housing" in selected:
        code = selected["housing"]["municipality"]["code"]
        dwelling_rows = [
            row
            for row in _read_csv_optional(selected["housing"]["result_dir"] / "census_dwellings.csv")
            if str(row.get("municipality_code")) == str(code)
            and row.get("status") not in {"rejected", "unavailable"}
        ]
        categories = {}
        for row in dwelling_rows:
            if row.get("metric") != "dwelling_occupancy":
                continue
            try:
                codes = json.loads(row.get("dimension_codes") or "{}")
            except ValueError:
                codes = {}
            category = str(codes.get("category", ""))
            value = _float(row.get("value"))
            if value is not None:
                categories[category] = value
        unit_detail["housing_census_dwellings"] = categories
        if {"", "1", "52"} <= set(categories) and not _close(
            categories["1"] + categories["52"], categories[""]
        ):
            unit_mismatches.append(
                {
                    "field": "housing_census_dwellings_total_identity",
                    "occupied": categories["1"],
                    "unoccupied": categories["52"],
                    "total": categories[""],
                }
            )
    if {"housing", "housing-demand"} <= present:
        housing_demand_units = unit_detail.get("units") or {}
        if housing_demand_units and housing_demand_units.get("dwellings") != "dwellings":
            unit_mismatches.append({"field": "cross_domain_dwelling_unit", "value": housing_demand_units})
    if "housing-demand" in selected and unit_detail.get("units"):
        population_unit = str((unit_detail.get("units") or {}).get("population", ""))
        if population_unit and population_unit != "persons":
            unit_mismatches.append(
                {"field": "population_population_unit", "observed": population_unit}
            )
    if "housing-demand" in selected or "housing" in selected:
        checks.append(
            _check(
                "statistical_units_and_denominators",
                [kind for kind in ("housing", "housing-demand", "demography", "fiscal") if kind in present],
                "resident, household, occupied-dwelling and total-dwelling units kept distinct; counts additive",
                "consistent" if not unit_mismatches else "mismatch",
                is_contradiction=bool(unit_mismatches),
                mismatch_count=len(unit_mismatches),
                policy="households, occupied dwellings, total dwellings and residents are distinct units; one household is never equated with one dwelling",
                detail={**unit_detail, "mismatches": unit_mismatches},
            )
        )

    # 13. Census returns versus annual December stock.
    if {"housing-demand", "demography"} <= present:
        baseline = (selected["housing-demand"].get("parameters") or {}).get("baseline_observed") or {}
        census_population = _float(baseline.get("population_2021"))
        annual = data["demography"]["annual"]
        annual_2021 = annual.get(2021, {}).get("population")
        detail = {
            "census_population_2021": census_population,
            "census_reference_date": "2021-03-26",
            "demography_annual_2021_population": annual_2021,
            "demography_annual_reference_date": "2021-12-31",
            "difference": (
                census_population - annual_2021
                if census_population is not None and annual_2021 is not None
                else None
            ),
            "equality_not_required": True,
        }
        status = (
            "legitimate_methodological_difference"
            if census_population is not None and annual_2021 is not None
            else "unavailable"
        )
        checks.append(
            _check(
                "census_vs_annual_reference_dates",
                ["housing-demand", "demography"],
                "Census 2021 usual-residence stock at 26 March 2021 versus annual year-end population at 31 December 2021",
                status,
                reference_dates="census 2021-03-26; annual population 2021-12-31",
                mismatch_count=0,
                policy="different reference dates and census definitions are legitimate methodological differences and are never forced to agree",
                detail=detail,
            )
        )

    # 14. Historical breaks, method changes and limited comparisons.
    if "housing" in selected or "demography" in selected or "housing-demand" in selected:
        break_detail = {
            "demography_territorial_break_years": data.get("demography", {}).get("breaks", {}).get("territorial", []),
            "demography_census_break_years": data.get("demography", {}).get("breaks", {}).get("census", []),
            "housing_housing_method_break_years": data.get("housing", {}).get("method_break_years", []),
            "housing_territorial_break_years": data.get("housing", {}).get("territorial_break_years", []),
        }
        if "housing-demand" in selected:
            baseline_validation = ((selected["housing-demand"].get("validation") or {}).get("baseline") or {})
            break_detail["housing_demand_opening_bridge_breaks"] = baseline_validation.get(
                "opening_stock_bridge_breaks"
            )
            break_detail["housing_demand_historical_coverage"] = baseline_validation.get(
                "historical_coverage"
            )
            break_detail["housing_demand_population_reference_check"] = baseline_validation.get(
                "cross_domain_population_reconciliation"
            )
        has_breaks = any(
            value
            for key, value in break_detail.items()
            if key in {
                "demography_territorial_break_years",
                "demography_census_break_years",
                "housing_housing_method_break_years",
                "housing_territorial_break_years",
            }
        )
        checks.append(
            _check(
                "historical_breaks_and_methodology",
                [kind for kind in ("demography", "housing", "housing-demand") if kind in present],
                "territorial, census and housing-method breaks and historical comparison limitations",
                "limited" if has_breaks else "consistent",
                mismatch_count=0,
                policy="breaks limit like-for-like comparison; they are disclosed and never converted into artificial equality or silent period merging",
                detail=break_detail,
            )
        )

    # 15. Price base and monetary assumptions.
    if "finance" in selected or "fiscal" in selected:
        price_mismatches = []
        finance_price = ((selected["finance"].get("validation") or {}).get("price_index") or {}) if "finance" in selected else {}
        finance_request = ((selected["finance"].get("identity") or {}).get("request") or {}) if "finance" in selected else {}
        fiscal_validation = (selected["fiscal"].get("validation") or {}) if "fiscal" in selected else {}
        fiscal_finance_price = (fiscal_validation.get("finance_baseline") or {}).get("price_index") or {}
        fiscal_params = (selected["fiscal"].get("parameters") or {}) if "fiscal" in selected else {}
        tax_base_year = fiscal_params.get("tax_base_year")
        annual_tax_years = set()
        if "fiscal" in data:
            for row in data["fiscal"]["annual"]:
                year_value = _int(row.get("tax_base_year"))
                if year_value is not None:
                    annual_tax_years.add(year_value)
        if "finance" in selected:
            if finance_request.get("price_base_year") is not None and finance_price.get("base_year") is not None and int(finance_request["price_base_year"]) != int(finance_price["base_year"]):
                price_mismatches.append(
                    {
                        "field": "finance_price_base_year",
                        "request": finance_request.get("price_base_year"),
                        "validation": finance_price.get("base_year"),
                    }
                )
        if {"finance", "fiscal"} <= present:
            if int(finance_price.get("base_year") or -1) != int(fiscal_finance_price.get("base_year") or -2):
                price_mismatches.append(
                    {
                        "field": "fiscal_finance_price_base_year",
                        "finance": finance_price.get("base_year"),
                        "fiscal_finance_baseline": fiscal_finance_price.get("base_year"),
                    }
                )
        if "fiscal" in selected:
            if tax_base_year is not None and annual_tax_years and {int(tax_base_year)} != annual_tax_years:
                price_mismatches.append(
                    {
                        "field": "fiscal_constant_real_tax_base_year",
                        "parameter_tax_base_year": tax_base_year,
                        "annual_tax_base_years": sorted(annual_tax_years),
                    }
                )
        price_detail = {
            "finance_price_index": finance_price,
            "fiscal_finance_baseline_price_index": fiscal_finance_price,
            "fiscal_tax_base_year": tax_base_year,
            "fiscal_annual_tax_base_years": sorted(annual_tax_years),
            "monetary_note": "finance historical values are nominal and constant-price values use the named CPI base year; fiscal conditional tax base is held constant in real CZK of the complete statutory tax-base year unless an explicit real-growth sensitivity is selected",
        }
        checks.append(
            _check(
                "monetary_price_base_assumptions",
                [kind for kind in ("finance", "fiscal") if kind in present],
                "CPI price-base year and constant-real tax-base year consistency across historical finance and conditional fiscal outputs",
                "consistent" if not price_mismatches else "mismatch",
                is_contradiction=bool(price_mismatches),
                mismatch_count=len(price_mismatches),
                policy="nominal and real values name their price base; conditional fiscal real tax base uses the complete statutory year and never mixes price bases silently",
                detail={**price_detail, "mismatches": price_mismatches},
            )
        )

    # 16. Legislative assumptions and RUD period alignment.
    if "fiscal" in selected:
        fiscal_validation = selected["fiscal"].get("validation") or {}
        legislation = fiscal_validation.get("legislation") or {}
        selected_regime = legislation.get("selected_regime_id")
        rud_regimes = set()
        if "rud" in selected:
            rud_periods = data["rud"]["periods"]
            rud_regimes = {row.get("regime_id") for row in rud_periods}
        assumption_statuses = sorted(
            {
                str(row.get("legislative_assumption_status"))
                for row in data["fiscal"]["annual"]
                if row.get("legislative_assumption_status")
            }
        )
        assumption_mismatches = []
        if "rud" in selected and selected_regime and selected_regime not in rud_regimes:
            assumption_mismatches.append(
                {
                    "field": "selected_regime_id",
                    "fiscal_regime": selected_regime,
                    "rud_period_regimes": sorted(rud_regimes),
                }
            )
        if any("hypothetical" not in status for status in assumption_statuses):
            assumption_mismatches.append(
                {
                    "field": "legislative_assumption_status",
                    "statuses": assumption_statuses,
                    "expected": "hypothetical_not_guaranteed_future_law",
                }
            )
        if not assumption_statuses:
            assumption_mismatches.append(
                {"field": "legislative_assumption_status", "statuses": [], "reason": "missing"
                 , "expected": "hypothetical_not_guaranteed_future_law"}
            )
        checks.append(
            _check(
                "legislative_and_future_law_assumptions",
                [kind for kind in ("rud", "fiscal") if kind in present],
                "fiscal selected legislative regime exists in selected RUD periods and future-law assumptions are explicitly hypothetical",
                "consistent" if not assumption_mismatches else "mismatch",
                is_contradiction=bool(assumption_mismatches),
                mismatch_count=len(assumption_mismatches),
                policy="future legislation is a conditional assumption, never a guaranteed legal regime; current parameters are not extrapolated as observed future law",
                detail={
                    "selected_regime_id": selected_regime,
                    "rud_regime_ids": sorted(rud_regimes),
                    "legislative_assumption_statuses": assumption_statuses,
                    "legislation": legislation,
                    "mismatches": assumption_mismatches,
                },
            )
        )

    # 17. Dependency identity compatibility (exact fingerprints vs reconciled housing dependency).
    dependency_mismatches = []
    dependency_detail = {}
    for kind in ("fiscal", "housing-demand"):
        if kind not in selected:
            continue
        recorded = _recorded_dependency_fingerprints(selected[kind])
        dependency_detail[kind] = {
            "recorded": recorded,
            "selected": {
                dependency: selected[dependency]["fingerprint"]
                for dependency in dependencies.DOMAIN_CONTRACTS[kind]["dependencies"]
                if dependency in selected
            },
        }
        for dependency in dependencies.DOMAIN_CONTRACTS[kind]["dependencies"]:
            if dependency not in selected:
                continue
            expected = selected[dependency]["fingerprint"]
            if recorded.get(dependency) != expected:
                dependency_mismatches.append(
                    {
                        "domain": kind,
                        "dependency": dependency,
                        "recorded": recorded.get(dependency),
                        "selected": expected,
                    }
                )
    if "housing" in selected and "demography" in selected:
        housing_recorded = _recorded_dependency_fingerprints(selected["housing"])
        dependency_detail["housing"] = {
            "recorded_demography_dependency": housing_recorded.get("demography"),
            "selected_demography": selected["demography"]["fingerprint"],
            "relation": "reconciled_by_same_date_population_overlap_not_identical_run",
        }
    if dependency_detail:
        checks.append(
            _check(
                "dependency_identity_compatibility",
                sorted(selected),
                "composite domains record the selected upstream analytical fingerprints; housing's internal demography is reconciled by same-date population overlap",
                "consistent" if not dependency_mismatches else "mismatch",
                is_contradiction=bool(dependency_mismatches),
                mismatch_count=len(dependency_mismatches),
                policy="exact upstream analytical identities are required for fiscal and housing-demand; housing does not require its internal observation-only demography run to be byte-identical to a projection run when same-date accepted population overlaps agree",
                detail={**dependency_detail, "mismatches": dependency_mismatches},
            )
        )

    # 18. Missing, rejected and limited observations propagation.
    rejected_counts = {}
    unavailable_counts = {}
    limited_counts = {}
    propagation_errors = []
    for kind, candidate in selected.items():
        evidence = candidate.get("evidence") or {}
        findings = evidence.get("findings") or []
        counts = {"rejected": 0, "unavailable": 0, "limited": 0}
        for finding in findings:
            if not isinstance(finding, dict):
                continue
            status = str(finding.get("status") or "").casefold()
            if status in {"rejected", "invalid"}:
                counts["rejected"] += 1
            elif status in {"unavailable", "unsupported"}:
                counts["unavailable"] += 1
            elif status in {"limited", "validated_with_limitations"}:
                counts["limited"] += 1
        rejected_counts[kind] = counts["rejected"]
        unavailable_counts[kind] = counts["unavailable"]
        limited_counts[kind] = counts["limited"]
        validation = candidate.get("validation") or {}
        if validation.get("status") == "validation_failed" or candidate.get("state") == "validation_failed":
            propagation_errors.append({"domain": kind, "reason": "validation_failed"})
    has_isolated = any(rejected_counts.values()) or any(unavailable_counts.values())
    checks.append(
        _check(
            "missing_rejected_limited_observations",
            sorted(selected),
            "upstream missing, rejected and limited observation statuses remain isolated and are not converted to observed zeros",
            "mismatch" if propagation_errors else "limited" if has_isolated else "consistent",
            is_contradiction=bool(propagation_errors),
            mismatch_count=len(propagation_errors),
            policy="rejected and unavailable observations never become usable evidence through composition; zero is never substituted for an unknown value",
            detail={
                "rejected_findings_by_domain": rejected_counts,
                "unavailable_findings_by_domain": unavailable_counts,
                "limited_findings_by_domain": limited_counts,
                "propagation_errors": propagation_errors,
            },
        )
    )

    return checks


def _status_entry(gated):
    return {
        "status": gated["status"],
        "consumption_status": gated["consumption_status"],
        "usable": gated["usable"],
        "evidence_id": gated["evidence_id"],
        "reason": gated.get("reason"),
    }


def _set_gated(container, statuses, key, gated):
    container[key] = gated["value"]
    statuses[key] = _status_entry(gated)


def _find_housing_census_finding(policy, field, category):
    wanted = str(category)
    candidates = []
    for finding in policy["by_key"].values():
        if finding.get("domain") != "housing":
            continue
        if finding.get("field") != field:
            continue
        dimension_codes = finding.get("dimension_codes") or {}
        if not isinstance(dimension_codes, dict):
            continue
        if str(dimension_codes.get("category", "")) != wanted:
            continue
        candidates.append(finding)
    if not candidates:
        return None
    preferred = [
        item
        for item in candidates
        if any(
            str(source_id).startswith("sldb21_byty_obydlenost")
            and "druhdomu" not in str(source_id)
            for source_id in (item.get("source_ids") or [])
        )
    ]
    pool = preferred or candidates
    usable = [item for item in pool if item.get("usable")]
    return usable[0] if usable else pool[0]


def _scenario_linkage(
    selected, data, requested_to, policy, scope_plans, effective_horizon
):
    """Build conditional cross-domain scenario linkage without causal claims."""
    if "demography" not in selected:
        return []
    demography_scope = scope_plans.get("demography", {})
    if not demography_scope.get("composition_scope", {}).get(
        "projection_available", True
    ):
        return []
    demography = data.get("demography", {})
    projection = demography.get("projection", {})
    annual = demography.get("annual", {})
    opening_year = demography.get("opening_year")
    horizon = effective_horizon
    if horizon is None or opening_year is None:
        return []
    opening_gate = _gate_value(
        policy,
        "demography",
        annual.get(opening_year, {}).get("population"),
        original_id="POP-END",
    )
    opening_population = opening_gate["value"]
    fiscal = data.get("fiscal", {})
    hd = data.get("housing-demand", {})
    fiscal_horizon = (
        {
            row.get("scenario"): row
            for row in _fiscal_rows_at_effective_horizon(
                data, selected["fiscal"], horizon
            )
        }
        if fiscal and "fiscal" in selected
        else {}
    )
    hd_params = (
        (selected.get("housing-demand", {}).get("parameters") or {})
        if "housing-demand" in selected
        else {}
    )
    hd_baseline_profile = hd_params.get("baseline_profile", "reference")
    hd_baseline_stock = hd_params.get("baseline_stock_scenario", "reference")
    hd_effective_rows = (
        {
            str(row.get("scenario_id")): row
            for row in _hd_rows_at_effective_horizon(
                data,
                selected["housing-demand"],
                hd_baseline_profile,
                hd_baseline_stock,
                horizon,
            )
        }
        if hd and "housing-demand" in selected
        else {}
    )
    demography_scenarios = demography.get("scenarios", [])
    fiscal_scenarios = sorted(
        set(fiscal.get("scenarios", [])) - {"constant_population_baseline"}
    ) if fiscal else []
    scenarios = sorted(set(demography_scenarios) | set(fiscal_scenarios))
    rows = []
    for scenario in scenarios:
        row = {
            "scenario": scenario,
            "opening_year": opening_year,
            "horizon_year": horizon,
            "demography_opening_population": opening_population,
            "conditionality": (
                "conditional_scenario_linkage_not_causality_not_net_fiscal_benefit_not_market_demand"
            ),
            "interpretation_boundary": (
                "Demographic, fiscal and housing-demand results share a scenario identity but remain "
                "separate conditional outputs; additional RUD revenue is not net municipal fiscal "
                "benefit and housing requirements are not market demand or legally available capacity."
            ),
        }
        demography_finding_id = _scoped_finding_id(
            policy, "demography", f"SCENARIO-{scenario.upper()}", horizon
        )
        projection_horizon = projection.get((scenario, horizon))
        if projection_horizon is None:
            demography_gate = _gate_value(
                policy,
                "demography",
                None,
                original_id=demography_finding_id,
                raw_status="unavailable",
                default_consumption="conditional",
            )
            demography_gate["reason"] = demography_gate.get("reason") or (
                "missing_requested_projection_endpoint"
            )
        else:
            demography_gate = _gate_value(
                policy,
                "demography",
                projection_horizon.get("closing_population"),
                original_id=demography_finding_id,
                raw_status=projection_horizon.get("status") or "conditional_scenario",
                default_consumption="conditional",
                default_status="conditional_scenario",
            )
        row["demography_horizon_population"] = demography_gate["value"]
        row["demography_horizon_status"] = demography_gate["status"]
        row["demography_consumption_status"] = demography_gate["consumption_status"]
        row["demography_usable"] = demography_gate["usable"]
        row["demography_evidence_id"] = demography_gate["evidence_id"]
        fiscal_row = fiscal_horizon.get(scenario) if scenario in fiscal_scenarios else None
        if fiscal_row:
            fiscal_finding_id = _scoped_finding_id(
                policy,
                "fiscal",
                f"FISCAL-DEMOGRAPHIC-CUMULATIVE-{scenario}",
                horizon,
            )
            row_horizon = _int(fiscal_row.get("last_year"))
            raw_status = (
                fiscal_row.get("status") if row_horizon == horizon else "unavailable"
            )
            population_gate = _gate_value(
                policy,
                "fiscal",
                fiscal_row.get("final_population_input")
                if row_horizon == horizon
                else None,
                original_id=fiscal_finding_id,
                raw_status=raw_status,
                default_consumption="conditional",
                default_status="conditional_scenario",
            )
            effect_gate = _gate_value(
                policy,
                "fiscal",
                fiscal_row.get("cumulative_demographic_effect_czk")
                if row_horizon == horizon
                else None,
                original_id=fiscal_finding_id,
                raw_status=raw_status,
                default_consumption="conditional",
                default_status="conditional_scenario",
            )
            lower_gate = _gate_value(
                policy,
                "fiscal",
                fiscal_row.get("cumulative_demographic_effect_lower_czk")
                if row_horizon == horizon
                else None,
                original_id=fiscal_finding_id,
                raw_status=raw_status,
                default_consumption="conditional",
                default_status="conditional_scenario",
            )
            upper_gate = _gate_value(
                policy,
                "fiscal",
                fiscal_row.get("cumulative_demographic_effect_upper_czk")
                if row_horizon == horizon
                else None,
                original_id=fiscal_finding_id,
                raw_status=raw_status,
                default_consumption="conditional",
                default_status="conditional_scenario",
            )
            row.update(
                {
                    "fiscal_population_input": population_gate["value"],
                    "fiscal_tax_base_year": _float(
                        (data.get("fiscal", {}).get("annual") or [{}])[0].get(
                            "tax_base_year"
                        )
                    )
                    if data.get("fiscal", {}).get("annual")
                    else None,
                    "fiscal_cumulative_demographic_effect_czk": effect_gate["value"],
                    "fiscal_cumulative_effect_lower_czk": lower_gate["value"],
                    "fiscal_cumulative_effect_upper_czk": upper_gate["value"],
                    "fiscal_summary_status": effect_gate["status"],
                    "fiscal_consumption_status": effect_gate["consumption_status"],
                    "fiscal_usable": effect_gate["usable"],
                    "fiscal_evidence_id": effect_gate["evidence_id"],
                }
            )
        if hd:
            scenario_id = f"{scenario}|{hd_baseline_profile}|{hd_baseline_stock}"
            hd_row = hd_effective_rows.get(scenario_id)
            if hd_row:
                hd_horizon = _int(hd_row.get("horizon_year"))
                raw_status = (
                    hd_row.get("status") if hd_horizon == horizon else "unavailable"
                )
                finding_prefix = (
                    "HDB-SCENARIO-"
                    + re.sub(r"[^A-Za-z0-9_]+", "_", scenario_id)
                    + "-HORIZON-"
                )
                population_gate = _gate_value(
                    policy,
                    "housing-demand",
                    hd_row.get("horizon_population"),
                    original_id=_scoped_finding_id(
                        policy,
                        "housing-demand",
                        finding_prefix + "POPULATION",
                        horizon,
                    ),
                    raw_status=raw_status,
                    default_consumption="conditional",
                    default_status="conditional_scenario",
                )
                households_gate = _gate_value(
                    policy,
                    "housing-demand",
                    hd_row.get("horizon_households"),
                    original_id=_scoped_finding_id(
                        policy,
                        "housing-demand",
                        finding_prefix + "POPULATION",
                        horizon,
                    ),
                    raw_status=raw_status,
                    default_consumption="conditional",
                    default_status="conditional_scenario",
                )
                occupied_gate = _gate_value(
                    policy,
                    "housing-demand",
                    hd_row.get("horizon_occupied_dwellings"),
                    original_id=_scoped_finding_id(
                        policy,
                        "housing-demand",
                        finding_prefix + "OCCUPIED-DWELLINGS",
                        horizon,
                    ),
                    raw_status=raw_status,
                    default_consumption="conditional",
                    default_status="conditional_scenario",
                )
                requirement_gate = _gate_value(
                    policy,
                    "housing-demand",
                    hd_row.get("additional_occupied_requirement"),
                    original_id=_scoped_finding_id(
                        policy,
                        "housing-demand",
                        finding_prefix + "OCCUPIED-DWELLINGS",
                        horizon,
                    ),
                    raw_status=raw_status,
                    default_consumption="conditional",
                    default_status="conditional_scenario",
                )
                gross_gate = _gate_value(
                    policy,
                    "housing-demand",
                    hd_row.get("cumulative_gross_new_construction"),
                    original_id=_scoped_finding_id(
                        policy,
                        "housing-demand",
                        finding_prefix + "GROSS-CONSTRUCTION",
                        horizon,
                    ),
                    raw_status=raw_status,
                    default_consumption="conditional",
                    default_status="conditional_scenario",
                )
                if not gross_gate["usable"] and requirement_gate["usable"]:
                    requirement_gate = {
                        **gross_gate,
                        "value": None,
                    }
                required_avg_gate = _gate_value(
                    policy,
                    "housing-demand",
                    hd_row.get("required_average_annual_construction"),
                    original_id=_scoped_finding_id(
                        policy,
                        "housing-demand",
                        finding_prefix + "GROSS-CONSTRUCTION",
                        horizon,
                    ),
                    raw_status=raw_status,
                    default_consumption="conditional",
                    default_status="conditional_scenario",
                )
                intensity_gate = _gate_value(
                    policy,
                    "housing-demand",
                    hd_row.get(
                        "required_average_annual_intensity_per_1000_population"
                    ),
                    original_id=_scoped_finding_id(
                        policy,
                        "housing-demand",
                        finding_prefix + "GROSS-CONSTRUCTION",
                        horizon,
                    ),
                    raw_status=raw_status,
                    default_consumption="conditional",
                    default_status="conditional_scenario",
                )
                historical_completions_gate = _gate_value(
                    policy,
                    "housing-demand",
                    hd_row.get("historical_mean_annual_completions"),
                    original_id=None,
                    raw_status=raw_status,
                    default_consumption="conditional",
                    default_status="conditional_scenario",
                )
                historical_intensity_gate = _gate_value(
                    policy,
                    "housing-demand",
                    hd_row.get("historical_mean_intensity_per_1000"),
                    original_id=None,
                    raw_status=raw_status,
                    default_consumption="conditional",
                    default_status="conditional_scenario",
                )
                row.update(
                    {
                        "housing_demand_baseline_scenario_id": scenario_id,
                        "housing_demand_horizon_population": population_gate["value"],
                        "housing_demand_horizon_households": households_gate["value"],
                        "housing_demand_horizon_occupied_dwellings": occupied_gate["value"],
                        "housing_demand_additional_occupied_requirement": requirement_gate[
                            "value"
                        ],
                        "housing_demand_cumulative_gross_new_construction": gross_gate[
                            "value"
                        ],
                        "housing_demand_required_average_annual_construction": required_avg_gate[
                            "value"
                        ],
                        "housing_demand_required_average_annual_intensity_per_1000_population": intensity_gate[
                            "value"
                        ],
                        "housing_demand_historical_mean_annual_completions": historical_completions_gate[
                            "value"
                        ],
                        "housing_demand_historical_mean_intensity_per_1000": historical_intensity_gate[
                            "value"
                        ],
                        "housing_demand_summary_status": gross_gate["status"],
                        "housing_demand_consumption_status": gross_gate[
                            "consumption_status"
                        ],
                        "housing_demand_usable": bool(
                            population_gate["usable"]
                            and occupied_gate["usable"]
                            and gross_gate["usable"]
                        ),
                        "housing_demand_finding_id": (
                            "housing-demand:" + finding_prefix + "GROSS-CONSTRUCTION"
                        )
                        if "housing-demand" in selected
                        else None,
                    }
                )
        rows.append(row)
    return rows


def _domain_highlights(
    kind, candidate, data, policy, scope_plan, effective_horizon
):
    result_dir = candidate["result_dir"]
    statuses = {}
    if kind == "demography":
        dem = data["demography"]
        observations = dem["annual"]
        requested_window = scope_plan.get("requested_scope", {}).get(
            "observation_window", {}
        )
        window_first = requested_window.get("first")
        window_through = requested_window.get("through")
        observed_years = [
            year
            for year in sorted(observations)
            if year <= (dem["opening_year"] or year)
            and (window_first is None or year >= window_first)
            and (window_through is None or year <= window_through)
        ]
        if not observed_years:
            observed_years = [
                year for year in sorted(observations) if year <= (dem["opening_year"] or year)
            ]
        start = observed_years[0] if observed_years else None
        end = observed_years[-1] if observed_years else None
        highlight = {
            "observed_start_year": start,
            "observed_end_year": end,
            "opening_year": dem["opening_year"],
            "breaks": dem["breaks"],
        }
        start_gate = _gate_value(
            policy,
            "demography",
            observations.get(start, {}).get("population"),
            original_id="POP-START",
        )
        end_gate = _gate_value(
            policy,
            "demography",
            observations.get(end, {}).get("population"),
            original_id="POP-END",
        )
        _set_gated(highlight, statuses, "observed_start_population", start_gate)
        _set_gated(highlight, statuses, "observed_end_population", end_gate)
        change_value = (
            end_gate["value"] - start_gate["value"]
            if start_gate["usable"]
            and end_gate["usable"]
            and start_gate["value"] is not None
            and end_gate["value"] is not None
            else None
        )
        change_gate = _gate_value(
            policy,
            "demography",
            change_value,
            original_id="POP-CHANGE",
            raw_status=None if change_value is not None else "unavailable",
        )
        _set_gated(highlight, statuses, "observed_population_change", change_gate)
        projection_available = bool(dem.get("projection_available", True))
        highlight["projection_available"] = projection_available
        highlight["upstream_projection_end_year"] = dem.get("end_year")
        highlight["horizon_year"] = effective_horizon
        if projection_available:
            scenario_horizons = {}
            missing_scenarios = []
            for scenario in dem["scenarios"]:
                endpoint = dem["projection"].get((scenario, effective_horizon))
                finding_id = _scoped_finding_id(
                    policy,
                    "demography",
                    f"SCENARIO-{scenario.upper()}",
                    effective_horizon,
                )
                if endpoint is None:
                    missing_scenarios.append(scenario)
                    gate = _gate_value(
                        policy,
                        "demography",
                        None,
                        original_id=finding_id,
                        raw_status="unavailable",
                        default_consumption="conditional",
                    )
                    gate["reason"] = gate.get("reason") or (
                        "missing_requested_projection_endpoint"
                    )
                else:
                    gate = _gate_value(
                        policy,
                        "demography",
                        endpoint.get("closing_population"),
                        original_id=finding_id,
                        raw_status=endpoint.get("status") or "conditional_scenario",
                        default_consumption="conditional",
                        default_status="conditional_scenario",
                    )
                scenario_horizons[scenario] = {
                    "year": effective_horizon,
                    "closing_population": gate["value"],
                    "status": gate["status"],
                    "consumption_status": gate["consumption_status"],
                    "usable": gate["usable"],
                    "evidence_id": gate["evidence_id"],
                }
                statuses[f"scenario:{scenario}"] = _status_entry(gate)
            highlight["scenarios"] = scenario_horizons
            highlight["projection_status"] = (
                "complete_at_effective_horizon"
                if not missing_scenarios
                else "missing_requested_endpoint_scenarios"
            )
            highlight["missing_scenarios_at_horizon"] = missing_scenarios
            highlight["upstream_projection_end_year"] = dem.get("end_year")
        else:
            highlight["scenarios"] = {}
            highlight["projection_status"] = "history_only_not_available"
            highlight["missing_scenarios_at_horizon"] = []
            highlight["projection_available"] = False
        highlight["metric_status"] = statuses
        return highlight
    if kind == "finance":
        validation = candidate.get("validation") or {}
        evidence = candidate.get("evidence") or {}
        actual = data["finance"]["actual"]
        latest_year = max(actual) if actual else None
        latest = actual.get(latest_year, {})
        highlight = {"latest_actual_year": latest_year}
        metric_map = {
            "latest_actual_population_exposure": (
                "population_exposure",
                None,
            ),
            "latest_actual_total_revenue_czk_nominal": (
                "total_revenue_czk_nominal",
                f"FIN-REVENUE-{latest_year}",
            ),
            "latest_actual_total_expenditure_czk_nominal": (
                "total_expenditure_czk_nominal",
                f"FIN-EXPENDITURE-{latest_year}",
            ),
            "latest_actual_operating_balance_czk_nominal": (
                "operating_balance_czk_nominal",
                f"FIN-OPERATING-BALANCE-{latest_year}",
            ),
            "latest_actual_debt_balance_czk_nominal": (
                "debt_balance_czk_nominal",
                f"FIN-DEBT-{latest_year}",
            ),
        }
        for key, (field, original_id) in metric_map.items():
            gate = _gate_value(
                policy,
                "finance",
                _float(latest.get(field)),
                original_id=original_id,
            )
            _set_gated(highlight, statuses, key, gate)
        peer_scope = (scope_plan.get("coverage") or {}).get("peers") or {}
        peer_meta = (
            evidence.get("peer_comparison")
            or validation.get("peer_comparison")
            or {}
        )
        peer_rows_path = result_dir / "peer_comparison.csv"
        requested_peers = scope_plan.get("requested_scope", {}).get("peers") or {}
        peer_summary = {
            "available": False,
            "requested_mode": requested_peers.get("mode"),
            "actual_mode": peer_scope.get("actual_mode"),
            "scope_status": peer_scope.get("status"),
            "selection_status": peer_meta.get("selection_status"),
            "method": peer_meta.get("method"),
            "primary_cohort": peer_meta.get("primary_cohort"),
            "focus_population": peer_meta.get("focus_population"),
            "band_source": peer_meta.get("band_source"),
            "interpretation": "descriptive_peer_context_not_causal_controls",
        }
        peer_benchmarks = []
        if peer_scope.get("peer_outputs_in_composition_scope") and peer_rows_path.is_file():
            peer_summary["available"] = True
            peer_rows = _read_csv_optional(peer_rows_path)
            peer_summary["rows"] = len(peer_rows)
            numeric_years = [_int(row.get("year")) for row in peer_rows]
            numeric_years = [year for year in numeric_years if year is not None]
            if numeric_years:
                latest_peer_year = max(numeric_years)
                peer_summary["latest_year"] = latest_peer_year
                primary_cohort = peer_meta.get("primary_cohort") or "fixed"
                selected_benchmarks = [
                    row
                    for row in peer_rows
                    if _int(row.get("year")) == latest_peer_year
                    and (row.get("cohort") or primary_cohort) == primary_cohort
                    and row.get("metric")
                    in {
                        "total_revenue_per_capita_real",
                        "operating_balance_per_capita_real",
                        "debt_pct_current_revenue",
                        "capital_expenditure_per_capita_real",
                    }
                ]
                for row in selected_benchmarks:
                    cohort = row.get("cohort") or primary_cohort
                    metric = row.get("metric") or ""
                    year = _int(row.get("year"))
                    peer_finding_id = (
                        f"FIN-PEER-MEDIAN-{cohort.upper()}-"
                        + metric.upper().replace("_", "-")
                        + f"-{year}"
                    )
                    median_gate = _gate_value(
                        policy,
                        "finance",
                        _float(row.get("peer_median")),
                        original_id=peer_finding_id,
                    )
                    focus_gate = _gate_value(
                        policy,
                        "finance",
                        _float(row.get("focus_value")),
                        original_id=peer_finding_id,
                    )
                    peer_benchmarks.append(
                        {
                            "year": year,
                            "cohort": cohort,
                            "metric": metric,
                            "label_cs": row.get("label_cs"),
                            "unit": row.get("unit"),
                            "focus_value": focus_gate["value"],
                            "focus_status": focus_gate["status"],
                            "peer_median": median_gate["value"],
                            "peer_median_status": median_gate["status"],
                            "usable": bool(focus_gate["usable"] and median_gate["usable"]),
                            "evidence_id": median_gate["evidence_id"],
                            "peer_count_observed": _int(row.get("peer_count_observed")),
                            "peer_count_eligible": _int(row.get("peer_count_eligible")),
                        }
                    )
        elif peer_scope.get("status") not in {
            "not_required_for_dependency_role",
            "satisfied_disabled_by_requested_scope",
        }:
            peer_summary["status"] = "omitted_requested_peer_coverage"
            peer_summary["reason"] = peer_scope.get("reason")
        peer_summary["benchmarks"] = peer_benchmarks
        highlight.update(
            {
                "price_index": validation.get("price_index"),
                "classification": validation.get("classification"),
                "peer_comparison": peer_summary,
                "functional_reconciliation": validation.get(
                    "functional_reconciliation_coverage"
                )
                or validation.get("functional_reconciliation"),
                "financial_scope_kind": scope_plan.get("financial_scope_kind"),
                "metric_status": statuses,
            }
        )
        return highlight
    if kind == "rud":
        periods = data["rud"]["periods"]
        latest = max(
            periods,
            key=lambda row: (
                int(row.get("allocation_year") or 0),
                row.get("period_end") or "",
                row.get("period_id") or "",
            ),
        ) if periods else {}
        parameters = candidate.get("parameters") or {}
        legal = parameters.get("legal_framework") or {}
        period_id = latest.get("period_id")
        latest_scope = {
            "period_id": period_id,
            "allocation_year": _int(latest.get("allocation_year")),
            "period_start": latest.get("period_start"),
            "period_end": latest.get("period_end"),
            "regime_id": latest.get("regime_id"),
            "decree_number": latest.get("decree_number"),
            "population": _float(latest.get("population")),
        }
        share_gates = {
            "published_share_main_pct": _gate_value(
                policy,
                "rud",
                _float(latest.get("published_share_main_pct")),
                original_id=f"RUD-PUBLISHED-SHARE-{period_id}" if period_id else None,
            ),
            "recomputed_share_main_pct": _gate_value(
                policy,
                "rud",
                _float(latest.get("recomputed_share_main_pct")),
                original_id=f"RUD-STATUTORY-SHARE-{period_id}" if period_id else None,
            ),
            "modelled_total_shared_tax_revenue_czk": _gate_value(
                policy,
                "rud",
                _float(latest.get("modelled_total_shared_tax_revenue_czk")),
                original_id=f"RUD-MODELLED-MAIN-{period_id}" if period_id else None,
                raw_status=latest.get("modelled_total_shared_tax_revenue_status"),
            ),
        }
        for key, gate in share_gates.items():
            _set_gated(latest_scope, statuses, key, gate)
        raw_revenue_status = latest.get("modelled_total_shared_tax_revenue_status")
        if not share_gates["modelled_total_shared_tax_revenue_czk"]["usable"]:
            latest_scope["modelled_total_shared_tax_revenue_status"] = (
                share_gates["modelled_total_shared_tax_revenue_czk"]["consumption_status"]
            )
        else:
            latest_scope["modelled_total_shared_tax_revenue_status"] = raw_revenue_status
        return {
            "period_count": len(periods),
            "latest_period": latest_scope,
            "legal_framework": legal.get("title") or legal.get("act") or legal.get("id"),
            "observed_annual_statuses": {
                str(row.get("year")): {
                    "observed_shared_tax_revenue_status": row.get(
                        "observed_shared_tax_revenue_status"
                    ),
                    "observed_total_tax_revenue_status": row.get(
                        "observed_total_tax_revenue_status"
                    ),
                }
                for row in data["rud"]["observed"]
            },
            "verification_status": candidate.get("verification_status"),
            "metric_status": statuses,
        }
    if kind == "fiscal":
        validation = candidate.get("validation") or {}
        parameters = candidate.get("parameters") or {}
        horizon_rows = []
        for row in _fiscal_rows_at_effective_horizon(
            data, candidate, effective_horizon
        ):
            scenario = row.get("scenario")
            original_id = _scoped_finding_id(
                policy,
                "fiscal",
                "FISCAL-CONSTANT-POPULATION-BASELINE-HORIZON"
                if scenario == "constant_population_baseline"
                else f"FISCAL-DEMOGRAPHIC-CUMULATIVE-{scenario}",
                effective_horizon,
            )
            raw_status = row.get("status")
            row_horizon = _int(row.get("last_year"))
            if row_horizon != effective_horizon:
                raw_status = "unavailable"
            gated_row = {
                "scenario": scenario,
                "first_year": _int(row.get("first_year")),
                "last_year": row_horizon,
                "legislative_assumption_status": row.get(
                    "legislative_assumption_status"
                ),
            }
            field_map = {
                "baseline_population": _float(row.get("baseline_population")),
                "final_population_input": _float(row.get("final_population_input")),
                "cumulative_revenue_czk": _float(row.get("cumulative_revenue_czk")),
                "cumulative_constant_population_baseline_revenue_czk": _float(
                    row.get("cumulative_constant_population_baseline_revenue_czk")
                ),
                "cumulative_demographic_effect_czk": _float(
                    row.get("cumulative_demographic_effect_czk")
                ),
                "cumulative_demographic_effect_lower_czk": _float(
                    row.get("cumulative_demographic_effect_lower_czk")
                ),
                "cumulative_demographic_effect_upper_czk": _float(
                    row.get("cumulative_demographic_effect_upper_czk")
                ),
            }
            row_statuses = {}
            for key, value in field_map.items():
                gate = _gate_value(
                    policy,
                    "fiscal",
                    value if row_horizon == effective_horizon else None,
                    original_id=original_id,
                    raw_status=raw_status,
                    default_consumption="conditional",
                    default_status="conditional_scenario",
                )
                _set_gated(gated_row, row_statuses, key, gate)
            primary_gate = _gate_value(
                policy,
                "fiscal",
                field_map["cumulative_demographic_effect_czk"]
                if row_horizon == effective_horizon
                else None,
                original_id=original_id,
                raw_status=raw_status,
                default_consumption="conditional",
                default_status="conditional_scenario",
            )
            gated_row["status"] = primary_gate["status"]
            gated_row["consumption_status"] = primary_gate["consumption_status"]
            gated_row["usable"] = primary_gate["usable"]
            gated_row["evidence_id"] = primary_gate["evidence_id"]
            gated_row["metric_status"] = row_statuses
            horizon_rows.append(gated_row)
        return {
            "first_fiscal_year": candidate["first_fiscal_year"],
            "last_fiscal_year": candidate["last_fiscal_year"],
            "upstream_source_horizon": candidate["last_fiscal_year"],
            "clipped_to_effective_horizon": bool(
                candidate["last_fiscal_year"] != effective_horizon
            ),
            "tax_base_year": candidate["tax_base_year"],
            "effective_horizon": effective_horizon,
            "baseline_population": _float(parameters.get("baseline_population")),
            "legislation": validation.get("legislation"),
            "finance_baseline": validation.get("finance_baseline"),
            "horizon_summary": horizon_rows,
            "interpretation_boundary": (
                "conditional RUD revenue implications only; not net municipal fiscal benefit, "
                "budget forecast, legal entitlement or guaranteed future legislation"
            ),
        }
    if kind == "housing":
        code = str(candidate["municipality"]["code"])
        census_rows = _read_csv_optional(result_dir / "census_dwellings.csv")
        dwellings = {}
        dwelling_status = {}
        for row in census_rows:
            if str(row.get("municipality_code")) != code:
                continue
            if row.get("metric") != "dwelling_occupancy":
                continue
            try:
                dimension_codes = json.loads(row.get("dimension_codes") or "{}")
            except ValueError:
                dimension_codes = {}
            category = str(dimension_codes.get("category", ""))
            raw_status = row.get("status")
            consumption, display, error = _classify_metric_status(
                raw_status, default_consumption="validated"
            )
            if error or consumption in {"rejected", "unavailable"}:
                dwelling_status[category] = {
                    "status": consumption if consumption in {"rejected", "unavailable"} else "unavailable",
                    "usable": False,
                    "reason": error or "metric_status_not_usable",
                }
                continue
            if category in dwellings:
                continue
            value = _float(row.get("value"))
            finding = _find_housing_census_finding(
                policy, "dwelling_occupancy", category
            )
            gate = _gate_value(
                policy,
                "housing",
                value,
                original_id=finding.get("original_id") if finding else None,
                raw_status=raw_status,
            )
            dwellings[category] = gate["value"]
            dwelling_status[category] = _status_entry(gate)
        house_rows = _read_csv_optional(result_dir / "census_buildings.csv")
        houses_total = None
        houses_status = None
        for row in house_rows:
            if str(row.get("municipality_code")) != code:
                continue
            if row.get("metric") != "house_occupancy_by_building_type":
                continue
            try:
                dimensions = json.loads(row.get("dimensions") or "{}")
            except ValueError:
                dimensions = {}
            if dimensions.get("building_type") == "total" and dimensions.get("occupancy") == "total":
                gate = _gate_value(
                    policy,
                    "housing",
                    _float(row.get("value")),
                    raw_status=row.get("status"),
                )
                houses_total = gate["value"]
                houses_status = _status_entry(gate)
                break
        historical = _read_csv_optional(result_dir / "historical_census.csv")
        historical_values = {}
        for row in historical:
            if str(row.get("municipality_code")) != code:
                continue
            consumption, display, error = _classify_metric_status(
                row.get("status"), default_consumption="validated"
            )
            if error or consumption in {"rejected", "unavailable"}:
                continue
            key = f"{row.get('indicator')}_{row.get('census_year')}"
            historical_values[key] = {
                "value": _float(row.get("value")),
                "reference_date": row.get("reference_date"),
                "definition": row.get("definition"),
                "status": display or consumption,
            }
        annual = data["housing"]["by_year"]
        latest_year = max(annual) if annual else None
        latest = annual.get(latest_year, {}) if latest_year is not None else {}
        validation = candidate.get("validation") or {}
        latest_gate = _gate_value(
            policy,
            "housing",
            _float(latest.get("completed_dwellings")),
            original_id=f"HOUSING-ANNUAL-COMPLETED_DWELLINGS-{latest_year}"
            if latest_year is not None
            else None,
            raw_status=latest.get("completion_status"),
        )
        return {
            "census_2021_dwellings_total": dwellings.get(""),
            "census_2021_dwellings_occupied": dwellings.get("1"),
            "census_2021_dwellings_unoccupied": dwellings.get("52"),
            "census_2021_houses_total": houses_total,
            "census_reference_date": "2021-03-26",
            "historical_census": historical_values,
            "latest_annual_construction_year": latest_year,
            "latest_annual_completed_dwellings": latest_gate["value"],
            "latest_annual_completion_status": latest_gate["status"],
            "housing_method_break_years": data["housing"]["method_break_years"],
            "territorial_break_years": data["housing"]["territorial_break_years"],
            "validation_issue_count": len(validation.get("issues") or []),
            "metric_status": {
                "census_dwellings_total": dwelling_status.get("", {}),
                "census_dwellings_occupied": dwelling_status.get("1", {}),
                "census_dwellings_unoccupied": dwelling_status.get("52", {}),
                "census_houses_total": houses_status or {},
                "latest_annual_completed_dwellings": _status_entry(latest_gate),
            },
            "interpretation_boundary": (
                "historical housing stock and construction are observed census/MOS/BVZ statistics; "
                "building age is contextual and unoccupied dwellings are not automatically available"
            ),
        }
    if kind == "housing-demand":
        parameters = candidate.get("parameters") or {}
        validation = candidate.get("validation") or {}
        baseline_observed = parameters.get("baseline_observed") or {}
        baseline_validation = validation.get("baseline") or {}
        baseline_row = None
        preferred = parameters.get("preferred_demographic_scenario")
        profile = parameters.get("baseline_profile", "reference")
        stock = parameters.get("baseline_stock_scenario", "reference")
        scenario_id = f"{preferred}|{profile}|{stock}" if preferred else None
        if scenario_id:
            baseline_row = data["housing-demand"]["horizon_by_id"].get(scenario_id)
        baseline_field_findings = {
            "dwellings_occupied": "HDB-BASELINE-census_2021-census_dwellings_occupied",
            "dwellings_total": "HDB-BASELINE-census_2021-census_dwellings_total",
            "dwellings_unoccupied": "HDB-BASELINE-census_2021-census_dwellings_unoccupied",
            "household_members": "HDB-BASELINE-census_2021-census_household_members",
            "households_single_person": "HDB-BASELINE-census_2021-census_households_single_person",
            "households_total": "HDB-BASELINE-census_2021-census_households_total",
            "mean_household_size": "HDB-BASELINE-census_2021-census_mean_household_size",
            "mean_residents_per_occupied_dwelling": "HDB-BASELINE-census_2021-census_mean_residents_per_occupied_dwelling",
            "population_2021": "HDB-BASELINE-census_2021-census_population_2021",
            "residents_in_dwellings": "HDB-BASELINE-census_2021-census_residents_in_dwellings",
        }
        baseline_statuses_raw = parameters.get("baseline_statuses") or {}
        gated_baseline = {}
        baseline_status = {}
        for field, original_id in baseline_field_findings.items():
            gate = _gate_value(
                policy,
                "housing-demand",
                _float(baseline_observed.get(field)),
                original_id=original_id,
                raw_status=baseline_statuses_raw.get(field),
            )
            gated_baseline[field] = gate["value"]
            baseline_status[field] = _status_entry(gate)
        reference_horizon_rows = []
        for row in _hd_rows_at_effective_horizon(
            data, candidate, profile, stock, effective_horizon
        ):
            if row.get("assumption_profile") != profile or row.get("stock_scenario") != stock:
                continue
            row_scenario_id = str(row.get("scenario_id") or "")
            row_horizon = _int(row.get("horizon_year"))
            raw_status = (
                row.get("status") if row_horizon == effective_horizon else "unavailable"
            )
            finding_prefix = (
                "HDB-SCENARIO-"
                + re.sub(r"[^A-Za-z0-9_]+", "_", row_scenario_id)
                + "-HORIZON-"
            )
            gated_row = {
                "scenario_id": row_scenario_id,
                "demographic_scenario": row.get("demographic_scenario"),
                "horizon_year": row_horizon,
            }
            row_statuses = {}
            field_defs = [
                ("horizon_population", "POPULATION"),
                ("horizon_households", "POPULATION"),
                ("horizon_occupied_dwellings", "OCCUPIED-DWELLINGS"),
                ("additional_occupied_requirement", "OCCUPIED-DWELLINGS"),
                ("cumulative_gross_new_construction", "GROSS-CONSTRUCTION"),
                ("required_average_annual_construction", "GROSS-CONSTRUCTION"),
                (
                    "required_average_annual_intensity_per_1000_population",
                    "GROSS-CONSTRUCTION",
                ),
            ]
            for field, suffix in field_defs:
                gate = _gate_value(
                    policy,
                    "housing-demand",
                    _float(row.get(field)) if row_horizon == effective_horizon else None,
                    original_id=_scoped_finding_id(
                        policy,
                        "housing-demand",
                        finding_prefix + suffix,
                        effective_horizon,
                    ),
                    raw_status=raw_status,
                    default_consumption="conditional",
                    default_status="conditional_scenario",
                )
                _set_gated(gated_row, row_statuses, field, gate)
            gross_gate = _gate_value(
                policy,
                "housing-demand",
                _float(row.get("cumulative_gross_new_construction"))
                if row_horizon == effective_horizon
                else None,
                original_id=_scoped_finding_id(
                        policy,
                        "housing-demand",
                        finding_prefix + "GROSS-CONSTRUCTION",
                        effective_horizon,
                    ),
                raw_status=raw_status,
                default_consumption="conditional",
                default_status="conditional_scenario",
            )
            occupied_gate = _gate_value(
                policy,
                "housing-demand",
                _float(row.get("horizon_occupied_dwellings"))
                if row_horizon == effective_horizon
                else None,
                original_id=_scoped_finding_id(
                        policy,
                        "housing-demand",
                        finding_prefix + "OCCUPIED-DWELLINGS",
                        effective_horizon,
                    ),
                raw_status=raw_status,
                default_consumption="conditional",
                default_status="conditional_scenario",
            )
            gated_row["status"] = (
                gross_gate["status"]
                if gross_gate["usable"]
                else occupied_gate["status"]
            )
            gated_row["consumption_status"] = (
                gross_gate["consumption_status"]
                if gross_gate["usable"]
                else occupied_gate["consumption_status"]
            )
            gated_row["usable"] = bool(gross_gate["usable"] and occupied_gate["usable"])
            gated_row["metric_status"] = row_statuses
            reference_horizon_rows.append(gated_row)
        baseline_reference_horizon = None
        if baseline_row is not None:
            baseline_reference_horizon = next(
                (
                    row
                    for row in reference_horizon_rows
                    if row.get("scenario_id") == baseline_row.get("scenario_id")
                ),
                None,
            )
        if baseline_reference_horizon is None and preferred:
            baseline_reference_horizon = next(
                (
                    row
                    for row in reference_horizon_rows
                    if row.get("demographic_scenario") == preferred
                ),
                None,
            )
        return {
            "opening_year": candidate["opening_year"],
            "horizon_year": candidate["horizon_year"],
            "upstream_source_horizon": candidate["horizon_year"],
            "clipped_to_effective_horizon": bool(
                candidate["horizon_year"] != effective_horizon
            ),
            "effective_horizon": effective_horizon,
            "preferred_demographic_scenario": preferred,
            "baseline_profile": profile,
            "baseline_stock_scenario": stock,
            "baseline_observed": gated_baseline,
            "baseline_observed_status": baseline_status,
            "opening_stock_bridge": parameters.get("opening_stock_bridge"),
            "historical_construction_intensity": parameters.get(
                "historical_construction_intensity"
            ),
            "baseline_reference_horizon": baseline_reference_horizon,
            "reference_profile_horizon_summary": reference_horizon_rows,
            "cross_domain_population_reconciliation": baseline_validation.get(
                "cross_domain_population_reconciliation"
            ),
            "stock_flow_identities": validation.get("stock_flow_identities"),
            "metric_status": baseline_status,
            "interpretation_boundary": (
                "conditional housing requirements are not market demand, financially feasible "
                "construction, legal development capacity or unoccupied-dwelling availability"
            ),
        }
    return {}


def _collect_limitations(kind, candidate):
    validation = candidate.get("validation") or {}
    parameters = candidate.get("parameters") or {}
    evidence = candidate.get("evidence") or {}
    items = []
    for container, keys in (
        (validation, ("limitations", "projection_limitations")),
        (parameters, ("limitations", "declared_limitations")),
        (evidence, ("limitations",)),
    ):
        for key in keys:
            value = container.get(key)
            if isinstance(value, list):
                for item in value:
                    if isinstance(item, str) and item:
                        items.append(item)
                    elif isinstance(item, dict):
                        items.append(json.dumps(item, ensure_ascii=False, sort_keys=True))
            elif isinstance(value, str) and value:
                items.append(value)
    if candidate.get("state") not in (None, "complete"):
        items.append(str(candidate.get("state")))
    return sorted(set(items))


def _collect_unavailable_areas(kind, candidate):
    validation = candidate.get("validation") or {}
    sources = candidate.get("sources") or {}
    unavailable = []
    for key in ("unavailable_sources", "missing_sources"):
        value = validation.get(key)
        if isinstance(value, dict):
            unavailable.extend(f"source:{name}" for name in sorted(value))
        elif isinstance(value, list):
            unavailable.extend(
                f"source:{item}" if not isinstance(item, str) else f"source:{item}"
                for item in value
            )
    source_unavailable = sources.get("unavailable")
    if isinstance(source_unavailable, dict):
        unavailable.extend(f"source:{name}" for name in sorted(source_unavailable))
    elif isinstance(source_unavailable, list):
        unavailable.extend(f"source:{item}" for item in source_unavailable)
    for issue in validation.get("issues") or []:
        if not isinstance(issue, dict):
            continue
        status = str(issue.get("status") or issue.get("check") or "")
        if "rejected" in status or "unavailable" in status or issue.get("check") in {
            "observed_series_missing",
        }:
            unavailable.append(
                str(issue.get("check") or issue.get("reason") or "validation_issue")
            )
    return sorted(set(unavailable))


EVIDENCE_STATUS_MAP = {
    "validated": ("validated", "validated"),
    "observed": ("validated", "observed"),
    "calculated": ("validated", "calculated"),
    "derived": ("validated", "derived"),
    "supported": ("validated", "validated"),
    "validated_with_limitations": ("limited", "validated_with_limitations"),
    "derived_with_limitations": ("limited", "validated_with_limitations"),
    "limited": ("limited", "limited"),
    "conditional_scenario": ("conditional", "conditional_scenario"),
    "conditional_assumption": ("conditional", "conditional_assumption"),
    "conditional": ("conditional", "conditional"),
    "conditional_user_definition": ("conditional", "conditional_user_definition"),
    "modelled": ("conditional", "modelled"),
    "exact": ("conditional", "exact"),
    "bounded": ("bounded", "bounded"),
    "bounded_estimate": ("bounded", "bounded"),
    "uncertain_raw_area": ("bounded", "bounded"),
    "contextual": ("contextual", "contextual"),
    "contextual_only": ("contextual", "contextual"),
    "rejected": ("rejected", "rejected"),
    "invalid": ("rejected", "rejected"),
    "failed": ("rejected", "rejected"),
    "unavailable": ("unavailable", "unavailable"),
    "unsupported": ("unavailable", "unavailable"),
    "missing": ("unavailable", "unavailable"),
}
DOMAIN_NULL_STATUS_ALLOWED = {"demography", "finance"}


def _classify_finding_status(domain, finding, domain_state):
    raw_status = finding.get("status")
    numeric_status = finding.get("numeric_status")
    kind = str(finding.get("kind") or "").strip().casefold()
    if domain_state == "validation_failed":
        return "rejected", "validation_failed"
    for field, value in (("status", raw_status), ("numeric_status", numeric_status)):
        if value is None or str(value).strip() == "":
            continue
        key = str(value).strip().casefold()
        mapped = EVIDENCE_STATUS_MAP.get(key)
        if mapped is None:
            return "unavailable", f"unrecognized_{field}:{value}"
        consumption, _display = mapped
        if consumption in {"rejected", "unavailable"}:
            return consumption, None
    if raw_status is None or str(raw_status).strip() == "":
        if domain not in DOMAIN_NULL_STATUS_ALLOWED:
            return "unavailable", "missing_contract_evidence_status"
    consumption = "validated"
    if raw_status is not None and str(raw_status).strip():
        consumption = EVIDENCE_STATUS_MAP[str(raw_status).strip().casefold()][0]
    elif numeric_status is not None and str(numeric_status).strip():
        consumption = EVIDENCE_STATUS_MAP[str(numeric_status).strip().casefold()][0]
    if (
        kind in {"conditional_scenario", "conditional_assumption", "modelled"}
        or "conditional" in kind
    ) and consumption not in {"rejected", "unavailable", "bounded"}:
        consumption = "conditional"
    if consumption == "validated" and "context" in kind:
        consumption = "contextual"
    return consumption, None


def _finding_consumption_status(finding, domain_state, domain="demography"):
    consumption, error = _classify_finding_status(domain, finding, domain_state)
    finding["_classification_error"] = error
    return consumption


def _usage_scope(status):
    if status in {"rejected", "unavailable"}:
        return "none_not_usable"
    if status == "conditional":
        return "conditional_scenario_assumptions_only_not_observed_statistic"
    if status == "bounded":
        return "bounded_conditional_not_exact"
    if status == "contextual":
        return "contextual_context_only"
    if status == "limited":
        return "validated_with_documented_limitations"
    return "observed_or_calculated_evidence"


def _classify_metric_status(raw_status, *, default_consumption="validated"):
    if raw_status is None or str(raw_status).strip() == "":
        return default_consumption, None, None
    key = str(raw_status).strip().casefold()
    mapped = EVIDENCE_STATUS_MAP.get(key)
    if mapped is not None:
        consumption, display = mapped
        return consumption, display, None
    known_limited = {
        "incomparable_method_break",
        "incomplete_not_final",
        "partial",
    }
    if key in known_limited:
        return "limited", str(raw_status).strip(), None
    return "unavailable", "unavailable", f"unrecognized_metric_status:{raw_status}"


def _build_evidence_policy(findings, *, terminal=False):
    by_key = {}
    by_id = {}
    unclassified = []
    for finding in findings:
        domain = finding.get("domain")
        original_id = finding.get("original_id")
        if original_id is not None:
            by_key[(domain, original_id)] = finding
        by_id[finding.get("id")] = finding
        error = finding.get("classification_error")
        if error:
            unclassified.append(
                {
                    "evidence_id": finding.get("id"),
                    "domain": domain,
                    "error": error,
                }
            )
    return {
        "by_key": by_key,
        "by_id": by_id,
        "unclassified": unclassified,
        "terminal": bool(terminal),
    }


def _gate_value(
    policy,
    domain,
    value,
    *,
    original_id=None,
    raw_status=None,
    default_consumption="validated",
    default_status="validated",
):
    finding = policy["by_key"].get((domain, original_id)) if original_id else None
    result = {
        "value": value,
        "status": default_status,
        "consumption_status": default_consumption,
        "usable": True,
        "evidence_id": finding.get("id") if finding else None,
        "reason": None,
    }
    if policy.get("terminal"):
        finding_status = finding.get("consumption_status") if finding else None
        status = (
            finding_status
            if finding_status in {"rejected", "unavailable"}
            else "validation_failed"
        )
        return {
            "value": None,
            "status": status,
            "consumption_status": "rejected",
            "usable": False,
            "evidence_id": finding.get("id") if finding else None,
            "reason": "composition_validation_failed",
        }
    raw_consumption, raw_display, raw_error = _classify_metric_status(
        raw_status, default_consumption=default_consumption
    )
    if raw_error:
        return {
            "value": None,
            "status": "unavailable",
            "consumption_status": "unavailable",
            "usable": False,
            "evidence_id": finding.get("id") if finding else None,
            "reason": raw_error,
        }
    if raw_consumption in {"rejected", "unavailable"}:
        return {
            "value": None,
            "status": raw_consumption,
            "consumption_status": raw_consumption,
            "usable": False,
            "evidence_id": finding.get("id") if finding else None,
            "reason": "metric_status_not_usable",
        }
    if finding is not None and not finding.get("usable"):
        consumption = finding.get("consumption_status") or "unavailable"
        return {
            "value": None,
            "status": consumption,
            "consumption_status": consumption,
            "usable": False,
            "evidence_id": finding.get("id"),
            "reason": finding.get("classification_error")
            or finding.get("rejection_reason")
            or "evidence_not_usable",
        }
    if value is None:
        return {
            "value": None,
            "status": "unavailable",
            "consumption_status": "unavailable",
            "usable": False,
            "evidence_id": finding.get("id") if finding else None,
            "reason": "missing_metric_value_or_endpoint",
        }
    consumption = raw_consumption
    display = raw_display or default_status
    if finding is not None:
        finding_consumption = finding.get("consumption_status")
        priority = ["bounded", "conditional", "limited", "contextual"]
        candidates = [
            item
            for item in (raw_consumption, finding_consumption)
            if item in priority
        ]
        if candidates:
            consumption = min(candidates, key=priority.index)
        if finding_consumption in {"rejected", "unavailable"}:
            return {
                "value": None,
                "status": finding_consumption,
                "consumption_status": finding_consumption,
                "usable": False,
                "evidence_id": finding.get("id"),
                "reason": "evidence_not_usable",
            }
        if finding_consumption == "bounded":
            display = "bounded"
        elif (
            finding_consumption in {"conditional", "limited"}
            and raw_consumption == "validated"
        ):
            display = (
                str(finding.get("original_status"))
                if finding.get("original_status")
                else consumption
            )
        elif raw_status in (None, "") and finding.get("original_status"):
            display = str(finding.get("original_status"))
        elif raw_status in (None, ""):
            display = consumption
    if consumption in {"validated", "conditional", "bounded", "limited", "contextual"}:
        result.update(
            value=value,
            status=display or consumption,
            consumption_status=consumption,
            usable=True,
            evidence_id=finding.get("id") if finding else None,
        )
    return result


def _collect_source_refs(finding):
    refs = set()
    for key, value in finding.items():
        if key in {
            "source_id",
            "source_ids",
            "direct_source_ids",
            "opening_source_ids",
            "closing_source_ids",
            "denominator_source_ids",
            "selection_source_ids",
            "demography_dependency_ids",
        }:
            if isinstance(value, str):
                for token in re.split(r"[;,]", value):
                    token = token.strip()
                    if token:
                        refs.add(token)
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, str) and item.strip():
                        refs.add(item.strip())
    return sorted(refs)


def _assemble_sources(selected, dependency_recorded):
    """Deduplicate physical source objects and build complete lineage."""
    # Gather metadata pool from direct verified_objects and fiscal used hashes.
    metadata_pool = {}
    direct_records = {}
    for kind in dependencies.DOMAIN_ORDER:
        if kind not in selected:
            continue
        candidate = selected[kind]
        sources = candidate.get("sources") or {}
        verified = sources.get("verified_objects") if isinstance(sources, dict) else {}
        records = {}
        if isinstance(verified, dict):
            for key, entry in verified.items():
                if isinstance(entry, dict):
                    records[key] = entry
                    metadata_pool.setdefault(key, entry)
        if kind == "fiscal":
            used = sources.get("source_objects_used") or {}
            if isinstance(used, dict):
                for key, digest in used.items():
                    entry = dict(metadata_pool.get(key) or {})
                    entry.setdefault("sha256", digest)
                    records[key] = entry
        direct_records[kind] = records
    # Normalize records, stripping transient acquisition metadata.
    transient = {
        "downloaded_at",
        "resolved_url",
        "path",
        "local_path",
        "cache",
        "request_id",
        "acquisition_error",
        "error",
    }
    normalized_direct = {}
    for kind, records in direct_records.items():
        normalized = {}
        for key, entry in records.items():
            clean = {
                field: value
                for field, value in entry.items()
                if field not in transient and value is not None
            }
            normalized[key] = clean
        normalized_direct[kind] = normalized
    # Deduplicate physical objects by (sha256, url) where possible.
    objects = {}
    alias = {}
    by_url_sha = {}
    domain_source_map = {}
    direct_domain_ids = defaultdict(set)
    for kind in dependencies.DOMAIN_ORDER:
        if kind not in normalized_direct:
            continue
        domain_source_map[kind] = {}
        for key in sorted(normalized_direct[kind]):
            entry = normalized_direct[kind][key]
            sha = entry.get("sha256")
            url = entry.get("url")
            identity = (sha, url) if sha and url else None
            canonical = None
            if identity is not None and identity in by_url_sha:
                canonical = by_url_sha[identity]
            elif key in objects and objects[key].get("sha256") == sha:
                canonical = key
            elif key not in objects:
                canonical = key
            else:
                canonical = f"{key}@{str(sha or 'unknown')[:12]}"
            if canonical not in objects:
                objects[canonical] = {
                    "id": canonical,
                    "object_type": "verified_source",
                    "source_ids": [],
                    "sha256": sha,
                    "aliases": [],
                    "direct_domains": [],
                }
                by_url_sha[identity] = canonical
            obj = objects[canonical]
            for field, value in entry.items():
                if field == "sha256":
                    continue
                if field not in obj:
                    obj[field] = value
            if key not in obj["source_ids"]:
                obj["source_ids"].append(key)
            if key != canonical and key not in obj["aliases"]:
                obj["aliases"].append(key)
            if kind not in obj["direct_domains"]:
                obj["direct_domains"].append(kind)
            alias[key] = canonical
            domain_source_map[kind][key] = canonical
            direct_domain_ids[canonical].add(kind)
    # If the same sha appears in distinct keyed objects with no URL, merge them.
    sha_merge = {}
    for source_id in list(objects):
        obj = objects[source_id]
        sha = obj.get("sha256")
        if not sha:
            continue
        if sha in sha_merge:
            target = sha_merge[sha]
            if target == source_id:
                continue
            primary = objects[target]
            primary["source_ids"] = sorted(set(primary["source_ids"]) | set(obj["source_ids"]))
            primary["aliases"] = sorted(
                (set(primary["aliases"]) | set(obj["aliases"]) | {source_id})
                - {target}
            )
            primary["direct_domains"] = sorted(
                set(primary["direct_domains"]) | set(obj["direct_domains"])
            )
            for old_key in obj["source_ids"]:
                alias[old_key] = target
                for domain, mapping in domain_source_map.items():
                    if mapping.get(old_key) == source_id:
                        mapping[old_key] = target
            for kind in obj["direct_domains"]:
                direct_domain_ids[target].add(kind)
            del objects[source_id]
        else:
            sha_merge[sha] = source_id
    # Finalize aliases and direct domains.
    for source_id, obj in objects.items():
        obj["source_ids"] = sorted(set(obj["source_ids"]) | set(obj["aliases"]) | {source_id})
        obj["aliases"] = sorted(
            alias_entry for alias_entry in obj["aliases"] if alias_entry != source_id
        )
        obj["direct_domains"] = sorted(set(obj["direct_domains"]))
    alias = {}
    for source_id, obj in objects.items():
        for source_key in obj["source_ids"]:
            alias[source_key] = source_id
    # Dependency references: selected upstream reference plus embedded housing
    # observation-only demography references.
    dependency_refs = {}
    embedded_refs = []
    for kind in dependencies.DOMAIN_ORDER:
        if kind not in selected:
            continue
        candidate = selected[kind]
        for dependency in dependencies.DOMAIN_CONTRACTS[kind]["dependencies"]:
            if dependency not in selected:
                continue
            selected_fp = selected[dependency]["fingerprint"]
            reference = f"{dependency}:{selected_fp}"
            if reference not in dependency_refs:
                dependency_refs[reference] = {
                    "id": reference,
                    "object_type": "dependency_reference",
                    "domain": dependency,
                    "analytical_fingerprint": selected_fp,
                    "analytical_files_sha256": _inventory_digest(
                        selected[dependency]["analytical_files"]
                    ),
                    "referenced_by": [],
                    "resolution": "selected_dependency_analytical_run",
                }
            if kind not in dependency_refs[reference]["referenced_by"]:
                dependency_refs[reference]["referenced_by"].append(kind)
            recorded = _recorded_dependency_fingerprints(candidate)
            recorded_fp = recorded.get(dependency)
            if recorded_fp and recorded_fp != selected_fp:
                embedded = f"{dependency}:{recorded_fp}"
                embedded_record = {
                    "id": embedded,
                    "object_type": "dependency_reference",
                    "domain": dependency,
                    "analytical_fingerprint": recorded_fp,
                    "embedded_in": kind,
                    "resolved_to": reference,
                    "resolution": (
                        "reconciled_by_same_date_population_overlap_not_identical_run"
                        if kind == "housing"
                        else "recorded_dependency_mismatch_requires_validation_failure"
                    ),
                }
                dependency_refs[embedded] = embedded_record
                embedded_refs.append(embedded_record)
    # Complete lineage chains.
    line = {}
    for kind in dependencies.DOMAIN_ORDER:
        if kind not in selected:
            continue
        chain = []
        seen = set()

        def add_chain(node):
            if node in seen:
                return
            seen.add(node)
            candidate = selected[node]
            chain.append(
                {
                    "domain": node,
                    "analytical_fingerprint": candidate["fingerprint"],
                    "contract_version": _domain_contract_version(candidate),
                    "analytical_files_sha256": _inventory_digest(candidate["analytical_files"]),
                }
            )
            for dependency in dependencies.DOMAIN_CONTRACTS[node]["dependencies"]:
                if dependency in selected:
                    add_chain(dependency)

        add_chain(kind)
        direct_ids = sorted(
            set(domain_source_map.get(kind, {}).values())
        )
        inherited_ids = set()
        for entry in chain:
            inherited_ids.update(
                canonical
                for canonical in domain_source_map.get(entry["domain"], {}).values()
            )
        dep_refs = []
        for dependency in dependencies.DOMAIN_CONTRACTS[kind]["dependencies"]:
            if dependency in selected:
                dep_refs.append(f"{dependency}:{selected[dependency]['fingerprint']}")
        recorded = _recorded_dependency_fingerprints(selected[kind])
        embedded_for_kind = [
            item["id"]
            for item in embedded_refs
            if item.get("embedded_in") == kind
        ]
        line[kind] = {
            "analytical_fingerprint": selected[kind]["fingerprint"],
            "contract_version": _domain_contract_version(selected[kind]),
            "depends_on": dep_refs,
            "embedded_dependency_references": embedded_for_kind,
            "source_map": domain_source_map.get(kind, {}),
            "direct_source_ids": direct_ids,
            "inherited_source_ids": sorted(inherited_ids),
            "dependency_reference_ids": dep_refs,
            "complete_source_dependency_chain": chain,
            "recorded_dependency_fingerprints": recorded,
        }
    # Transitive descriptors: used_by includes direct domain owners and all
    # domains whose recursive dependency chain includes that domain.
    dependents = defaultdict(set)
    for kind in selected:
        for dependency in dependencies.DOMAIN_CONTRACTS[kind]["dependencies"]:
            if dependency in selected:
                dependents[dependency].add(kind)
        for entry in line[kind]["complete_source_dependency_chain"]:
            if entry["domain"] != kind:
                dependents[entry["domain"]].add(kind)
    for source_id, obj in objects.items():
        used = set(obj["direct_domains"])
        for owner in list(obj["direct_domains"]):
            used.update(dependents.get(owner, set()))
        obj["used_by"] = sorted(used)
    return objects, dependency_refs, alias, line, embedded_refs, domain_source_map


def _assemble_evidence(
    selected,
    source_registry,
    domain_source_map,
    dependency_refs,
    line,
    effective_horizon=None,
):
    findings = []
    unresolved = []
    duplicates = []
    seen_ids = set()
    per_domain_counts = {}
    for kind in dependencies.DOMAIN_ORDER:
        if kind not in selected:
            continue
        candidate = selected[kind]
        evidence = candidate.get("evidence") or {}
        domain_findings = evidence.get("findings")
        if not isinstance(domain_findings, list):
            domain_findings = []
        domain_state = candidate.get("validation_status") or candidate.get("state")
        allowed_sources = dict(domain_source_map.get(kind, {}))
        for entry in line[kind]["complete_source_dependency_chain"]:
            allowed_sources.update(domain_source_map.get(entry["domain"], {}))
        allowed_deps = set(dependency_refs) | {
            value for value in line[kind]["dependency_reference_ids"]
        } | set(line[kind]["embedded_dependency_references"])
        counts = defaultdict(int)
        for index, finding in enumerate(domain_findings):
            if not isinstance(finding, dict):
                continue
            original_id = finding.get("id")
            if not original_id:
                original_id = f"unnamed-{index + 1}"
            namespaced = f"{kind}:{original_id}"
            if namespaced in seen_ids:
                duplicates.append(namespaced)
                continue
            seen_ids.add(namespaced)
            original_refs = _collect_source_refs(finding)
            resolved_refs = []
            embedded_used = []
            for ref in original_refs:
                if ref in allowed_sources:
                    resolved_refs.append(allowed_sources[ref])
                elif ref in allowed_deps:
                    # Map embedded dependency references to the selected dependency
                    # reference while retaining the original reference below.
                    if ref in dependency_refs and dependency_refs[ref].get("resolved_to"):
                        resolved_refs.append(dependency_refs[ref]["resolved_to"])
                        embedded_used.append(ref)
                    else:
                        resolved_refs.append(ref)
                else:
                    unresolved.append({"evidence_id": namespaced, "source_id": ref})
            resolved_refs = sorted(set(resolved_refs))
            consumption = _finding_consumption_status(finding, domain_state, kind)
            classification_error = finding.pop("_classification_error", None)
            out_of_scope = _finding_exceeds_effective_horizon(
                kind, finding, effective_horizon
            )
            if out_of_scope:
                consumption = "unavailable"
                classification_error = None
            usable = consumption not in {"rejected", "unavailable"}
            output = dict(finding)
            output["id"] = namespaced
            output["original_id"] = original_id
            output["domain"] = kind
            output["original_status"] = finding.get("status")
            output["domain_validation_status"] = domain_state
            output["consumption_status"] = consumption
            output["usable"] = usable
            output["usage_scope"] = _usage_scope(consumption)
            if classification_error:
                output["classification_error"] = classification_error
            if out_of_scope:
                output["composition_scope_status"] = (
                    "excluded_upstream_beyond_effective_horizon"
                )
                output["scope_exclusion_reason"] = (
                    "Upstream scenario finding refers to a horizon beyond the effective "
                    "composition horizon; retained only as labelled upstream source scope "
                    "diagnostic and not usable in composition evidence."
                )
            output["original_source_ids"] = original_refs
            output["source_ids"] = resolved_refs
            output["resolved_source_ids"] = resolved_refs
            if embedded_used:
                output["embedded_dependency_references"] = sorted(embedded_used)
            output["source_run_fingerprint"] = candidate["fingerprint"]
            output["source_lineage_domains"] = [
                {
                    "domain": entry["domain"],
                    "analytical_fingerprint": entry["analytical_fingerprint"],
                }
                for entry in line[kind]["complete_source_dependency_chain"]
            ]
            findings.append(output)
            counts[consumption] += 1
            if not usable:
                # Rejected/unavailable findings must never expose a numeric value as usable.
                output["value"] = None
        per_domain_counts[kind] = dict(counts)
    return findings, unresolved, duplicates, per_domain_counts


def _cross_domain_findings(
    selected,
    consistency_checks,
    scenario_linkage,
    data,
    municipality,
    source_registry,
    dependency_refs,
):
    findings = []
    failed_consistency = {
        check["check_id"] for check in consistency_checks if check["is_contradiction"]
    }
    for check in consistency_checks:
        if check["check_id"] in {
            "municipality_identity",
            "population_demography_housing_same_date",
            "population_finance_exposure_same_reference_date",
            "population_fiscal_demography_scenarios",
            "population_housing_demand_demography_scenarios",
            "population_fiscal_housing_demand_scenario_inputs",
            "scenario_horizons",
            "scenario_population_baseline",
            "dependency_identity_compatibility",
        }:
            finding_id = f"cross-domain:XD-{re.sub(r'[^A-Za-z0-9]+', '-', check['check_id']).upper()}"
            if check["is_contradiction"]:
                status = "rejected"
                consumption_status = "rejected"
                usable = False
            elif check["status"] == "unavailable":
                status = "unavailable"
                consumption_status = "unavailable"
                usable = False
            elif check["status"] in {
                "limited",
                "legitimate_methodological_difference",
            }:
                status = "validated_with_limitations"
                consumption_status = "limited"
                usable = True
            else:
                status = "validated"
                consumption_status = "validated"
                usable = True
            findings.append(
                {
                    "id": finding_id,
                    "original_id": finding_id.split(":", 1)[1],
                    "domain": "cross-domain",
                    "kind": "cross_domain_consistency",
                    "status": status,
                    "consumption_status": consumption_status,
                    "usable": usable,
                    "usage_scope": "consistency_assertion_not_causal_claim"
                    if usable
                    else "none_not_usable",
                    "check_id": check["check_id"],
                    "domains": check["domains"],
                    "value": None,
                    "unit": "consistency_status",
                    "detail": check["detail"],
                    "source_ids": sorted(dependency_refs),
                }
            )
    # Explicit conditional population linkage findings per scenario.
    for row in scenario_linkage:
        scenario = row["scenario"]
        safe = re.sub(r"[^A-Za-z0-9]+", "-", scenario).strip("-").upper()
        finding_id = f"cross-domain:XD-LINK-{safe}"
        findings.append(
            {
                "id": finding_id,
                "original_id": finding_id.split(":", 1)[1],
                "domain": "cross-domain",
                "kind": "cross_domain_conditional_scenario_linkage",
                "scenario": scenario,
                "year": row.get("horizon_year"),
                "status": "conditional_scenario",
                "consumption_status": "conditional",
                "usable": True,
                "usage_scope": "conditional_scenario_assumptions_only_not_observed_statistic",
                "value": None,
                "unit": "mixed_units_linked_by_scenario_identity",
                "fields": {
                    key: value
                    for key, value in row.items()
                    if key
                    in {
                        "demography_opening_population",
                        "demography_horizon_population",
                        "fiscal_population_input",
                        "fiscal_cumulative_demographic_effect_czk",
                        "fiscal_summary_status",
                        "housing_demand_horizon_population",
                        "housing_demand_additional_occupied_requirement",
                        "housing_demand_cumulative_gross_new_construction",
                        "housing_demand_summary_status",
                    }
                },
                "interpretation_boundary": row.get("interpretation_boundary"),
                "source_ids": sorted(dependency_refs),
            }
        )
    # Definitions/guardrails as explicit findings.
    if "fiscal" in selected or "rud" in selected:
        finding_id = "cross-domain:XD-RUD-REVENUE-NOT-NET-FISCAL-BENEFIT"
        findings.append(
            {
                "id": finding_id,
                "original_id": finding_id.split(":", 1)[1],
                "domain": "cross-domain",
                "kind": "cross_domain_interpretation_boundary",
                "status": "validated",
                "consumption_status": "validated",
                "usable": True,
                "usage_scope": "definition_boundary",
                "value": None,
                "unit": "definition",
                "statement_code": "additional_rud_revenue_is_not_net_municipal_fiscal_benefit",
                "source_ids": sorted(dependency_refs),
            }
        )
    if "housing-demand" in selected or "housing" in selected:
        finding_id = "cross-domain:XD-HOUSING-CONDITIONAL-NOT-MARKET-DEMAND"
        findings.append(
            {
                "id": finding_id,
                "original_id": finding_id.split(":", 1)[1],
                "domain": "cross-domain",
                "kind": "cross_domain_interpretation_boundary",
                "status": "validated",
                "consumption_status": "validated",
                "usable": True,
                "usage_scope": "definition_boundary",
                "value": None,
                "unit": "definition",
                "statement_code": "conditional_housing_requirements_are_not_market_demand_or_legal_capacity",
                "source_ids": sorted(dependency_refs),
            }
        )
    return findings, failed_consistency


def _integrated_indicators(selected, highlights, findings_by_original):
    rows = []

    def add(
        domain,
        metric,
        value,
        unit,
        *,
        year=None,
        scenario=None,
        reference_file=None,
        original_id=None,
        status=None,
        consumption_status=None,
        usable=None,
        metric_status_key=None,
    ):
        finding = findings_by_original.get((domain, original_id)) if original_id else None
        status_info = (highlights.get(domain, {}).get("metric_status") or {}).get(
            metric_status_key or metric
        )
        if finding is not None:
            if usable is None:
                usable = finding.get("usable")
            if consumption_status is None:
                consumption_status = finding.get("consumption_status")
            if not finding.get("usable"):
                value = None
                status = finding.get("consumption_status") or "unavailable"
        if status_info:
            info_usable = status_info.get("usable")
            if info_usable is False:
                value = None
                usable = False
                status = status_info.get("status") or status or "unavailable"
                consumption_status = (
                    status_info.get("consumption_status")
                    or consumption_status
                    or status
                )
            else:
                if usable is None:
                    usable = True
                if status is None or status in {"validated", "observed"}:
                    status = status_info.get("status") or status
                if consumption_status is None:
                    consumption_status = status_info.get("consumption_status")
            if finding is None and status_info.get("evidence_id"):
                finding = {"id": status_info.get("evidence_id")}
        if status in {"rejected", "unavailable", "validation_failed"}:
            value = None
            usable = False
            consumption_status = (
                "rejected" if status in {"rejected", "validation_failed"} else "unavailable"
            )
        if usable is None:
            usable = status not in {"rejected", "unavailable", "validation_failed"}
        if value is None and status is None:
            return
        if value is None and status in {"validated", "observed"} and usable:
            return
        if consumption_status is None:
            if status in {"conditional_scenario", "exact", "conditional_assumption", "modelled", "conditional"}:
                consumption_status = "conditional"
            elif status in {"bounded", "bounded_estimate", "uncertain_raw_area"}:
                consumption_status = "bounded"
            elif status and "limit" in str(status):
                consumption_status = "limited"
            elif status in {"rejected", "validation_failed"}:
                consumption_status = "rejected"
            elif status == "unavailable":
                consumption_status = "unavailable"
            else:
                consumption_status = "validated"
        rows.append(
            {
                "indicator_id": f"{domain}:{metric}:{year or ''}:{scenario or ''}".strip(":"),
                "domain": domain,
                "metric": metric,
                "year": year,
                "scenario": scenario,
                "value": value,
                "unit": unit,
                "status": status or consumption_status,
                "consumption_status": consumption_status,
                "usable": bool(usable),
                "evidence_id": finding.get("id") if finding else None,
                "reference_file": reference_file,
                "reference_run_fingerprint": selected[domain].get("fingerprint"),
            }
        )

    if "demography" in highlights:
        h = highlights["demography"]
        add(
            "demography",
            "population",
            h.get("observed_start_population"),
            "people",
            year=h.get("observed_start_year"),
            reference_file="annual.csv",
            original_id="POP-START",
            metric_status_key="observed_start_population",
        )
        add(
            "demography",
            "population",
            h.get("observed_end_population"),
            "people",
            year=h.get("observed_end_year"),
            reference_file="annual.csv",
            original_id="POP-END",
            metric_status_key="observed_end_population",
        )
        for scenario, info in sorted((h.get("scenarios") or {}).items()):
            add(
                "demography",
                "projected_population",
                info.get("closing_population"),
                "people",
                year=info.get("year"),
                scenario=scenario,
                reference_file="projection.csv",
                original_id=f"SCENARIO-{scenario.upper()}",
                status=info.get("status") or "conditional_scenario",
                consumption_status=info.get("consumption_status"),
                usable=info.get("usable"),
                metric_status_key=f"scenario:{scenario}",
            )
    if "finance" in highlights:
        h = highlights["finance"]
        year = h.get("latest_actual_year")
        add(
            "finance",
            "total_revenue_czk_nominal",
            h.get("latest_actual_total_revenue_czk_nominal"),
            "CZK",
            year=year,
            reference_file="annual.csv",
            original_id=f"FIN-REVENUE-{year}",
            metric_status_key="latest_actual_total_revenue_czk_nominal",
        )
        add(
            "finance",
            "total_expenditure_czk_nominal",
            h.get("latest_actual_total_expenditure_czk_nominal"),
            "CZK",
            year=year,
            reference_file="annual.csv",
            original_id=f"FIN-EXPENDITURE-{year}",
            metric_status_key="latest_actual_total_expenditure_czk_nominal",
        )
        add(
            "finance",
            "operating_balance_czk_nominal",
            h.get("latest_actual_operating_balance_czk_nominal"),
            "CZK",
            year=year,
            reference_file="annual.csv",
            original_id=f"FIN-OPERATING-BALANCE-{year}",
            metric_status_key="latest_actual_operating_balance_czk_nominal",
        )
        add(
            "finance",
            "debt_balance_czk_nominal",
            h.get("latest_actual_debt_balance_czk_nominal"),
            "CZK",
            year=year,
            reference_file="annual.csv",
            original_id=f"FIN-DEBT-{year}",
            metric_status_key="latest_actual_debt_balance_czk_nominal",
        )
    if "rud" in highlights:
        latest = highlights["rud"].get("latest_period") or {}
        period_id = latest.get("period_id")
        add(
            "rud",
            "recomputed_share_main_pct",
            latest.get("recomputed_share_main_pct"),
            "percent",
            year=latest.get("allocation_year"),
            scenario=period_id,
            reference_file="periods.csv",
            original_id=f"RUD-STATUTORY-SHARE-{period_id}" if period_id else None,
            metric_status_key="recomputed_share_main_pct",
        )
        add(
            "rud",
            "modelled_total_shared_tax_revenue_czk",
            latest.get("modelled_total_shared_tax_revenue_czk"),
            "CZK",
            year=latest.get("allocation_year"),
            scenario=period_id,
            reference_file="periods.csv",
            original_id=f"RUD-MODELLED-MAIN-{period_id}" if period_id else None,
            status=latest.get("modelled_total_shared_tax_revenue_status"),
            metric_status_key="modelled_total_shared_tax_revenue_czk",
        )
    if "fiscal" in highlights:
        h = highlights["fiscal"]
        for row in h.get("horizon_summary") or []:
            scenario = row.get("scenario")
            original_id = (
                "FISCAL-CONSTANT-POPULATION-BASELINE-HORIZON"
                if scenario == "constant_population_baseline"
                else f"FISCAL-DEMOGRAPHIC-CUMULATIVE-{scenario}"
            )
            add(
                "fiscal",
                "cumulative_demographic_effect_czk",
                row.get("cumulative_demographic_effect_czk"),
                "CZK",
                year=row.get("last_year"),
                scenario=scenario,
                reference_file="horizon_summary.csv",
                original_id=original_id,
                status=row.get("status") or "conditional_scenario",
                consumption_status=row.get("consumption_status"),
                usable=row.get("usable"),
                metric_status_key="cumulative_demographic_effect_czk",
            )
            add(
                "fiscal",
                "cumulative_revenue_czk",
                row.get("cumulative_revenue_czk"),
                "CZK",
                year=row.get("last_year"),
                scenario=scenario,
                reference_file="horizon_summary.csv",
                original_id=original_id,
                status=row.get("status") or "conditional_scenario",
                consumption_status=row.get("consumption_status"),
                usable=row.get("usable"),
                metric_status_key="cumulative_revenue_czk",
            )
    if "housing" in highlights:
        h = highlights["housing"]
        add(
            "housing",
            "census_dwellings_total",
            h.get("census_2021_dwellings_total"),
            "dwellings",
            year=2021,
            reference_file="census_dwellings.csv",
            metric_status_key="census_dwellings_total",
        )
        add(
            "housing",
            "census_dwellings_occupied",
            h.get("census_2021_dwellings_occupied"),
            "dwellings",
            year=2021,
            reference_file="census_dwellings.csv",
            metric_status_key="census_dwellings_occupied",
        )
        add(
            "housing",
            "census_dwellings_unoccupied",
            h.get("census_2021_dwellings_unoccupied"),
            "dwellings",
            year=2021,
            reference_file="census_dwellings.csv",
            metric_status_key="census_dwellings_unoccupied",
        )
        add(
            "housing",
            "latest_annual_completed_dwellings",
            h.get("latest_annual_completed_dwellings"),
            "dwellings",
            year=h.get("latest_annual_construction_year"),
            reference_file="annual_construction.csv",
            original_id=(
                f"HOUSING-ANNUAL-COMPLETED_DWELLINGS-{h.get('latest_annual_construction_year')}"
                if h.get("latest_annual_construction_year") is not None
                else None
            ),
            metric_status_key="latest_annual_completed_dwellings",
        )
    if "housing-demand" in highlights:
        h = highlights["housing-demand"]
        baseline = h.get("baseline_observed") or {}
        add(
            "housing-demand",
            "census_households_total",
            baseline.get("households_total"),
            "households",
            year=2021,
            reference_file="baseline_stock.csv",
            original_id="HDB-BASELINE-census_2021-census_households_total",
            metric_status_key="households_total",
        )
        add(
            "housing-demand",
            "census_dwellings_occupied",
            baseline.get("dwellings_occupied"),
            "dwellings",
            year=2021,
            reference_file="baseline_stock.csv",
            original_id="HDB-BASELINE-census_2021-census_dwellings_occupied",
            metric_status_key="dwellings_occupied",
        )
        for row in h.get("reference_profile_horizon_summary") or []:
            scenario = row.get("demographic_scenario")
            scenario_id = row.get("scenario_id") or ""
            finding_prefix = (
                "HDB-SCENARIO-"
                + re.sub(r"[^A-Za-z0-9_]+", "_", scenario_id)
                + "-HORIZON-"
            )
            add(
                "housing-demand",
                "additional_occupied_requirement",
                row.get("additional_occupied_requirement"),
                "dwellings",
                year=row.get("horizon_year"),
                scenario=scenario,
                reference_file="horizon_summary.csv",
                original_id=finding_prefix + "OCCUPIED-DWELLINGS",
                status=row.get("status") or "conditional_scenario",
                consumption_status=row.get("consumption_status"),
                usable=row.get("usable"),
                metric_status_key="additional_occupied_requirement",
            )
            add(
                "housing-demand",
                "cumulative_gross_new_construction",
                row.get("cumulative_gross_new_construction"),
                "dwellings",
                year=row.get("horizon_year"),
                scenario=scenario,
                reference_file="horizon_summary.csv",
                original_id=finding_prefix + "GROSS-CONSTRUCTION",
                status=row.get("status") or "conditional_scenario",
                consumption_status=row.get("consumption_status"),
                usable=row.get("usable"),
                metric_status_key="cumulative_gross_new_construction",
            )
    return rows


def _write_report(
    destination,
    municipality,
    requested,
    closure,
    failures,
    validation_status,
    selected,
    decisions,
    highlights,
    consistency_checks,
    scenario_linkage,
    evidence_findings,
    sources,
    validation,
):
    def fmt(value, decimals=0):
        number = _float(value)
        if number is None:
            return "—"
        if decimals == 0:
            return f"{number:,.0f}".replace(",", " ")
        return f"{number:,.{decimals}f}".replace(",", " ")

    lines = [
        f"# Souhrnná mezidoménová analýza obce {municipality.get('name')} ({municipality.get('code')})",
        "",
        f"- Stav složení: **{validation_status}**",
        f"- Požadované domény: {', '.join(requested)}",
        f"- Zahrnuté domény včetně závislostí: {', '.join(sorted(selected)) if selected else 'žádné'}",
        f"- Okres: {municipality.get('district') or 'neuvedeno'}; ORP: {municipality.get('orp_name') or 'neuvedeno'}",
        "- Schválení zveřejnění: **čeká na lidské schválení**; webová publikace není součástí tohoto výstupu.",
        "- Tento dokument je deterministický souhrn validovaných doménových výstupů. Není strategickým doporučením ani kauzálním modelem.",
        "",
        "## Rozsah a metodika složení",
        "",
        "Analýza skládá nezávisle spustitelné domény (demografie, historické finance, RUD, historické bydlení, podmíněné fiskální scénáře a podmíněné požadavky na bydlení). Chybějící analytické závislosti se dohledávají automaticky v rámci uzavření grafu závislostí; požadovaný rozsah se nikdy tiše nezmenšuje. Selhání jedné domény ponechá úspěšné nezávislé domény dostupné a ostatní označí jako nedostupné.",
        "",
    ]
    if failures:
        lines.append("### Neúplný rozsah (částečné selhání)")
        lines.append("")
        for kind, failure in sorted(failures.items()):
            lines.append(
                f"- **{kind}** (`{failure.get('code')}`): {failure.get('reason')}"
            )
        lines.append("")
    lines.append("### Řešení závislostí")
    lines.append("")
    for kind in sorted(decisions):
        decision = decisions[kind]
        selected_info = decision.get("selected") or {}
        lines.append(
            f"- **{kind}**: analytický otisk "
            f"`{selected_info.get('analytical_fingerprint') or '—'}`; "
            f"stav `{selected_info.get('state') or 'nedostupné'}`"
        )
    lines.append("")
    lines.append("## Rozsah požadovaný a skutečný")
    lines.append("")
    scope_plans = validation.get("scope_coverage") or {}
    if scope_plans:
        lines.append(
            "| Doména | Role | Požadovaný rozsah / možnosti | Skutečné pokrytí | Stav | Omezení a poznámky |"
        )
        lines.append("| --- | --- | --- | --- | --- | --- |")
        for kind in dependencies.DOMAIN_ORDER:
            plan = scope_plans.get(kind)
            if not plan:
                continue
            requested = plan.get("requested_scope") or {}
            actual = plan.get("actual_scope") or {}
            coverage = plan.get("coverage") or {}
            window = requested.get("observation_window") or {}
            requested_parts = []
            if window:
                requested_parts.append(
                    f"roky {window.get('first')}–{window.get('through')} ({window.get('basis')})"
                )
            if requested.get("peers") is not None:
                requested_parts.append(
                    "vrstevníci "
                    + json.dumps(
                        _json_ready(requested["peers"]),
                        ensure_ascii=False,
                        sort_keys=True,
                    )
                )
            if requested.get("as_of") is not None:
                requested_parts.append(f"as-of {requested.get('as_of')}")
            if requested.get("projection_horizon") is not None:
                requested_parts.append(f"horizont {requested.get('projection_horizon')}")
            if requested.get("horizon") is not None:
                requested_parts.append(f"horizont {requested.get('horizon')}")
            if requested.get("population_targets") is not None:
                requested_parts.append(
                    "populační cíle "
                    + json.dumps(
                        _json_ready(requested["population_targets"]),
                        ensure_ascii=False,
                        sort_keys=True,
                    )
                )
            actual_parts = []
            if actual.get("observation_years") is not None:
                years = actual.get("observation_years") or []
                actual_parts.append(
                    "skutečné roky " + (", ".join(map(str, years)) if years else "žádné")
                )
            if actual.get("as_of") is not None:
                actual_parts.append(f"skutečné as-of {actual.get('as_of')}")
            if actual.get("upstream_projection_end_year") is not None:
                actual_parts.append(
                    f"upstream horizont {actual.get('upstream_projection_end_year')}"
                )
            if actual.get("horizon") is not None:
                actual_parts.append(f"skutečný horizont {actual.get('horizon')}")
            composition_scope = plan.get("composition_scope") or {}
            if composition_scope.get("effective_horizon") is not None:
                actual_parts.append(
                    f"efektivní horizont složení {composition_scope.get('effective_horizon')}"
                )
            if actual.get("upstream_projection_end_year") is None and kind == "demography":
                actual_parts.append("pouze historická řada bez projekce")
            detail_parts = []
            if coverage.get("omitted_requested_years"):
                detail_parts.append(
                    "vynechané požadované roky: "
                    + ",".join(map(str, coverage["omitted_requested_years"]))
                )
            if coverage.get("unsupported_requested_years"):
                detail_parts.append(
                    "roky před podporou domény: "
                    + ",".join(map(str, coverage["unsupported_requested_years"]))
                )
            if coverage.get("issues"):
                detail_parts.append("problémy: " + ",".join(coverage["issues"]))
            peer_coverage = coverage.get("peers") or {}
            if peer_coverage:
                detail_parts.append(
                    "vrstevníci: požadováno="
                    + str((peer_coverage.get("requested") or {}).get("mode"))
                    + ", skutečně="
                    + str(peer_coverage.get("actual_mode"))
                    + ", stav="
                    + str(peer_coverage.get("status"))
                )
            if plan.get("financial_scope_kind"):
                detail_parts.append(
                    "finanční typ rozsahu: " + str(plan.get("financial_scope_kind"))
                )
            if plan.get("financial_scope_kind_note"):
                detail_parts.append(plan["financial_scope_kind_note"])
            lines.append(
                f"| {kind} | {plan.get('role')} | {'; '.join(requested_parts) or '—'} | "
                f"{'; '.join(actual_parts) or '—'} | {coverage.get('status') or '—'} | "
                f"{'; '.join(detail_parts).replace('|', '/') or '—'} |"
            )
        lines.append("")
        lines.append(
            "Požadovaný rozsah je hodnocen odděleně od minimálního rozsahu závislostí. "
            "Kratší ověřený běh může být použit jako výslovně označený omezený fallback, "
            "nikdy však není vydáván za úplné pokrytí požadovaného historického období."
        )
    else:
        lines.append("Rozsah požadovaných a skutečných dat nebyl k dispozici.")
    lines.append("")
    lines.append("## Hlavní výsledky podle domén")
    lines.append("")
    if validation_status == "validation_failed":
        lines.extend(
            [
                "**Validace složení selhala: všechny konsolidované důkazní položky jsou odmítnuté "
                "a nepoužitelné. Následující diagnostické hodnoty nesmějí být použity ani publikovány.**",
                "",
            ]
        )
    if "demography" in highlights:
        h = highlights["demography"]
        lines.append("### Demografie")
        lines.append("")
        lines.append(
            f"Historický vývoj populace je k dispozici pro roky {h.get('observed_start_year')}–"
            f"{h.get('observed_end_year')}: {fmt(h.get('observed_start_population'))} → "
            f"{fmt(h.get('observed_end_population'))} obyvatel (změna "
            f"{fmt(h.get('observed_population_change'))})."
        )
        lines.append("")
        if not h.get("projection_available", True):
            lines.append(
                "Tato složka je pouze historická (history-only): projekce nebyly vyžádány "
                "ani nejsou součástí zvoleného běhu; v reportu nejsou uvedeny žádné scénářové hodnoty."
            )
            lines.append("")
        else:
            lines.append("| Scénář | Koncový rok | Projektovaná populace | Stav |")
            lines.append("| --- | ---: | ---: | --- |")
            for scenario, info in sorted((h.get("scenarios") or {}).items()):
                lines.append(
                    f"| {scenario} | {info.get('year')} | {fmt(info.get('closing_population'), 1)} | "
                    f"{info.get('status') or '—'} |"
                )
            lines.append("")
            if (
                h.get("upstream_projection_end_year") is not None
                and h.get("horizon_year") is not None
                and h.get("upstream_projection_end_year") != h.get("horizon_year")
            ):
                lines.append(
                    f"Zdrojová upstream projekce sahá do roku {h.get('upstream_projection_end_year')}; "
                    f"toto složení používá jednotný efektivní horizont {h.get('horizon_year')}."
                )
                lines.append("")
            lines.append("Projekce jsou podmíněné demografické scénáře, nikoli předpovědi ani právní nároky.")
            lines.append("")
    if "finance" in highlights:
        h = highlights["finance"]
        lines.append("### Historické municipalní finance")
        lines.append("")
        year = h.get("latest_actual_year")
        latest_metrics = {
            "total_revenue_czk_nominal": h.get("latest_actual_total_revenue_czk_nominal"),
            "total_expenditure_czk_nominal": h.get("latest_actual_total_expenditure_czk_nominal"),
            "operating_balance_czk_nominal": h.get("latest_actual_operating_balance_czk_nominal"),
            "debt_balance_czk_nominal": h.get("latest_actual_debt_balance_czk_nominal"),
        }
        finance_status = h.get("metric_status") or {}
        unusable_metrics = [
            key
            for key in latest_metrics
            if (finance_status.get(f"latest_actual_{key}") or {}).get("usable") is False
        ]
        if all(value is None for value in latest_metrics.values()):
            lines.append(
                f"Pro nejnovější použitý skutečný rozpočtový rok {year} nejsou použité "
                "finanční hodnoty dostupné: odpovídající konsolidovaná evidence je odmítnutá "
                "nebo nedostupná a hodnoty nesmějí být použity."
            )
        else:
            lines.append(
                f"Nejnovější použitý skutečný rozpočtový rok je {year}. Celkové příjmy "
                f"{fmt(h.get('latest_actual_total_revenue_czk_nominal'))} Kč, celkové výdaje "
                f"{fmt(h.get('latest_actual_total_expenditure_czk_nominal'))} Kč, provozní saldo "
                f"{fmt(h.get('latest_actual_operating_balance_czk_nominal'))} Kč a vybraný dluh "
                f"{fmt(h.get('latest_actual_debt_balance_czk_nominal'))} Kč."
            )
        if unusable_metrics:
            lines.append(
                "Nepoužitelné/odmítnuté finanční ukazatele: "
                + ", ".join(sorted(unusable_metrics))
                + " (hodnoty jsou v konsolidovaných výstupech odstraněny)."
            )
        finance_scope = (validation.get("scope_coverage") or {}).get("finance", {})
        if finance_scope:
            lines.append(
                "Typ finančního rozsahu: "
                + str(
                    finance_scope.get("financial_scope_kind")
                    or finance_scope.get("coverage", {}).get("status")
                )
            )
            finance_coverage = finance_scope.get("coverage") or {}
            if finance_coverage.get("omitted_requested_years"):
                lines.append(
                    "Vynechané požadované historické roky financí: "
                    + ",".join(map(str, finance_coverage["omitted_requested_years"]))
                    + "."
                )
            if finance_scope.get("financial_scope_kind_note"):
                lines.append(finance_scope["financial_scope_kind_note"])
            peer_scope = finance_coverage.get("peers") or {}
            if not peer_scope.get("satisfied", True):
                lines.append(
                    "Požadované srovnání s vrstevníky nebylo v použitém běhu k dispozici: "
                    + str(peer_scope.get("status"))
                    + "."
                )
        price = h.get("price_index") or {}
        if price:
            lines.append(
                f"Cenový index pro reálné hodnoty: {price.get('name')}, základní rok {price.get('base_year')}."
            )
        peer = h.get("peer_comparison") or {}
        if peer.get("available"):
            lines.append(
                f"Srovnání s vrstevníky je popisný kontext (metoda: {peer.get('method')}, "
                f"stav výběru: {peer.get('selection_status')}, primární kohorta: "
                f"{peer.get('primary_cohort')}); nejde o kauzální kontrolní skupinu."
            )
            benchmarks = peer.get("benchmarks") or []
            if benchmarks:
                lines.append("")
                lines.append("| Rok | Metrika | Jednotka | Obec | Medián vrstevníků | Pozorovaných vrstevníků |")
                lines.append("| ---: | --- | --- | ---: | ---: | ---: |")
                for item in benchmarks:
                    lines.append(
                        f"| {item.get('year')} | {item.get('metric')} | {item.get('unit') or '—'} | "
                        f"{fmt(item.get('focus_value'), 2)} | {fmt(item.get('peer_median'), 2)} | "
                        f"{fmt(item.get('peer_count_observed'))} |"
                    )
        lines.append("")
    if "rud" in highlights:
        h = highlights["rud"]
        latest = h.get("latest_period") or {}
        lines.append("### Rozpočtové určení daní (RUD)")
        lines.append("")
        lines.append(
            f"Ověřené období: {latest.get('period_id')} (vyhláška {latest.get('decree_number')}). "
            f"Přepočtený hlavní podíl {fmt(latest.get('recomputed_share_main_pct'), 6)} %, "
            f"zveřejněný podíl {fmt(latest.get('published_share_main_pct'), 6)} %, modelovaná "
            f"celková sdílená daňová příjmy ve stavu {latest.get('modelled_total_shared_tax_revenue_status')}."
        )
        lines.append("")
    if "fiscal" in highlights:
        h = highlights["fiscal"]
        lines.append("### Podmíněné fiskální scénáře")
        lines.append("")
        lines.append(
            f"Fiskální horizont {h.get('first_fiscal_year')}–{h.get('last_fiscal_year')}, "
            f"rozhodný daňový základ {h.get('tax_base_year')}. Budoucí legislativa je "
            "podmíněný předpoklad, nikoli zaručený právní stav."
        )
        lines.append("")
        lines.append("| Scénář | Kumulativní rozdíl příjmů RUD vs konstantní populace (Kč) | Stav |")
        lines.append("| --- | ---: | --- |")
        for row in h.get("horizon_summary") or []:
            lines.append(
                f"| {row.get('scenario')} | {fmt(row.get('cumulative_demographic_effect_czk'))} | "
                f"{row.get('status')} |"
            )
        lines.append("")
        lines.append(
            "Dodatečné příjmy RUD nejsou čistým přínosem pro municipalní rozpočet: nezahrnují "
            "ostatní příjmy, výdaje, úroky ani budoucí legislativní změny."
        )
        lines.append("")
    if "housing" in highlights:
        h = highlights["housing"]
        lines.append("### Historické bydlení a bytová výstavba")
        lines.append("")
        lines.append(
            f"Census 2021 (26. 3. 2021): celkem {fmt(h.get('census_2021_dwellings_total'))} bytů, "
            f"z toho {fmt(h.get('census_2021_dwellings_occupied'))} obvykle obydlených a "
            f"{fmt(h.get('census_2021_dwellings_unoccupied'))} obvykle neobydlených; domů celkem "
            f"{fmt(h.get('census_2021_houses_total'))}. Poslední roční dokončené byty: "
            f"{fmt(h.get('latest_annual_completed_dwellings'))} ({h.get('latest_annual_construction_year')}, "
            f"stav {h.get('latest_annual_completion_status')})."
        )
        if h.get("housing_method_break_years") or h.get("territorial_break_years"):
            lines.append(
                f"Metodické zlomy výstavby: {h.get('housing_method_break_years')}; územní zlomy: "
                f"{h.get('territorial_break_years')}. Tyto roky nejsou slučovány do srovnatelných období."
            )
        lines.append("")
    if "housing-demand" in highlights:
        h = highlights["housing-demand"]
        lines.append("### Podmíněné požadavky na bydlení")
        lines.append("")
        observed = h.get("baseline_observed") or {}
        lines.append(
            f"Východiska (Census 2021, 26. 3. 2021): {fmt(observed.get('households_total'))} domácností, "
            f"{fmt(observed.get('dwellings_occupied'))} obydlených bytů a "
            f"{fmt(observed.get('residents_in_dwellings'))} osob žijících v bytech. Domácnosti, byty "
            "a obyvatelé jsou odlišné statistické jednotky."
        )
        reference = h.get("baseline_reference_horizon") or {}
        if reference:
            lines.append(
                f"Referenční kombinace `{reference.get('scenario_id')}`: horizont {reference.get('horizon_year')} "
                f"— {fmt(reference.get('additional_occupied_requirement'), 1)} dodatečných obydlených bytů, "
                f"kumulativní hrubá nová výstavba {fmt(reference.get('cumulative_gross_new_construction'), 1)} bytů, "
                f"požadovaná průměrná intenzita {fmt(reference.get('required_average_annual_construction'), 1)} bytů/rok."
            )
        lines.append("")
        lines.append(
            "Tyto hodnoty jsou podmíněné požadavky modelu za explicitních předpokladů; nejsou tržní "
            "poptávkou, finančně proveditelnou výstavbou ani právně dostupnou rozvojovou kapacitou. "
            "Statisticky neobydlené byty se nepovažují automaticky za volné."
        )
        lines.append("")
    if not highlights:
        lines.append("Nebyly získány žádné použitelné doménové výsledky.")
        lines.append("")

    lines.append("## Mezidoménové kontroly konzistence")
    lines.append("")
    lines.append("| Kontrola | Domény | Stav | Rozpor | Vysvětlení / politika |")
    lines.append("| --- | --- | --- | --- | --- |")
    for check in consistency_checks:
        detail = check.get("detail") or {}
        if check["status"] == "mismatch":
            note = json.dumps(_json_ready(detail), ensure_ascii=False)[:500]
        else:
            note = check.get("policy") or ""
        lines.append(
            f"| {check['check_id']} | {', '.join(check['domains'])} | {check['status']} | "
            f"{'ano' if check['is_contradiction'] else 'ne'} | {note.replace('|', '/')} |"
        )
    lines.append("")
    lines.append(
        "Kontroly rozlišují skutečné rozpory (např. rozdílná populace ke stejnému datu) od legitimních "
        "metodických rozdílů (březnové census versus prosincový roční stav, územní a metodické zlomy, "
        "nominální a reálné cenové báze). Neshody se nevynucují umělým sjednocením."
    )
    lines.append("")
    if scenario_linkage:
        lines.append("## Provázání scénářů mezi demografií, fiskem a bydlením")
        lines.append("")
        lines.append(
            "| Scénář | Horizont | Demografie populace | Fiskální kumulativní efekt (Kč) | "
            "Stav fiskálního scénáře | Bydlení: dodatečné obydlené byty | Stav bydlení |"
        )
        lines.append("| --- | ---: | ---: | ---: | --- | ---: | --- |")
        for row in scenario_linkage:
            lines.append(
                f"| {row.get('scenario')} | {row.get('horizon_year')} | "
                f"{fmt(row.get('demography_horizon_population'), 1)} | "
                f"{fmt(row.get('fiscal_cumulative_demographic_effect_czk'))} | "
                f"{row.get('fiscal_summary_status') or '—'} | "
                f"{fmt(row.get('housing_demand_additional_occupied_requirement'), 1)} | "
                f"{row.get('housing_demand_summary_status') or '—'} |"
            )
        lines.append("")
        lines.append(
            "Scénáře jsou propojeny shodným identifikátorem demografického scénáře. Toto propojení "
            "nevyjadřuje kauzalitu ani strategické doporučení; fiskální a bytové hodnoty zůstávají "
            "oddělenými podmíněnými výstupy s vlastními předpoklady a nejistotami."
        )
        lines.append("")

    unusable_notes = []
    for kind, highlight in sorted(highlights.items()):
        for field, info in sorted((highlight.get("metric_status") or {}).items()):
            if info.get("usable") is False:
                unusable_notes.append(
                    f"- {kind}.{field}: {info.get('status')} ({info.get('reason') or 'not usable'})"
                )
        for field, info in sorted((highlight.get("baseline_observed_status") or {}).items()):
            if info.get("usable") is False:
                unusable_notes.append(
                    f"- {kind}.baseline.{field}: {info.get('status')} ({info.get('reason') or 'not usable'})"
                )
        for list_key in ("horizon_summary", "reference_profile_horizon_summary"):
            for row in highlight.get(list_key) or []:
                if row.get("usable") is False:
                    scap = row.get("scenario") or row.get("scenario_id") or "scenario"
                    unusable_notes.append(
                        f"- {kind}.{list_key}.{scap}: {row.get('status')} "
                        f"(conditional/derived values unavailable or rejected)"
                    )
    if unusable_notes:
        lines.append("## Nepoužitelné nebo odmítnuté ukazatele")
        lines.append("")
        lines.extend(unusable_notes[:60])
        if len(unusable_notes) > 60:
            lines.append(f"- … a dalších {len(unusable_notes) - 60} položek.")
        lines.append("")
    lines.append("## Limity, chybějící a odmítnutá pozorování")
    lines.append("")
    lines.append(
        f"Celkový počet konsolidovaných důkazních zjištění: {len(evidence_findings)}; "
        f"odmítnutých nebo nedostupných (nepoužitelných): "
        f"{sum(1 for item in evidence_findings if not item.get('usable'))}; "
        f"podmíněných: {sum(1 for item in evidence_findings if item.get('consumption_status') == 'conditional')}."
    )
    lines.append("")
    limitations = validation.get("limitations") or []
    if limitations:
        lines.append("### Uvedená omezení")
        lines.append("")
        for item in limitations[:80]:
            lines.append(f"- {item}")
        if len(limitations) > 80:
            lines.append(f"- … a dalších {len(limitations) - 80} omezení v `manifest.json`.")
        lines.append("")
    unavailable = validation.get("unavailable_areas") or []
    if unavailable:
        lines.append("### Nedostupné oblasti")
        lines.append("")
        for item in unavailable[:80]:
            if isinstance(item, dict):
                lines.append(f"- {item.get('domain')}: {item.get('area')} ({item.get('reason') or ''})")
            else:
                lines.append(f"- {item}")
        lines.append("")
    lines.append("### Závazná pravidla použití")
    lines.append("")
    lines.append(
        "- Odmítnutá a nedostupná zjištění (`consumption_status` = `rejected`/`unavailable`, "
        "`usable` = false) nelze použít ani po složení; jejich hodnota je odstraněna."
    )
    lines.append(
        "- Podmíněné scénáře nejsou pozorovanou statistikou, prognózou ani právním nárokem. "
        "Dodatečné příjmy RUD nejsou čistým fiskálním přínosem obce."
    )
    lines.append(
        "- Podmíněné požadavky na bydlení nejsou tržní poptávkou, finančně proveditelnou výstavbou "
        "ani právně dostupnou kapacitou; neobydlené byty nejsou automaticky dostupné."
    )
    lines.append(
        "- Srovnání s vrstevníky je popisné; mezidoménové vztahy nejsou kauzální. "
        "Budoucí legislativa je podmíněný předpoklad."
    )
    lines.append("")
    lines.append("## Zdroje, identita a reprodukovatelnost")
    lines.append("")
    lines.append(
        f"Konsolidovaný registr obsahuje {len(sources.get('sources') or {})} jedinečných fyzických "
        f"zdrojových objektů a {len(sources.get('dependency_references') or {})} odkazů na analytické "
        "závislosti bez duplikace identických objektů. Úplné řetězce zdrojových závislostí jsou v "
        "`sources.json`; původní i namespacované identifikátory zjištění jsou v `evidence.json`."
    )
    lines.append("")
    lines.append(
        f"Analytický otisk složení: `{validation.get('analytical_fingerprint')}`. "
        "Analytická identita nezávisí na umístění pracovního prostoru, režimu spuštění, cestách "
        "objevení závislostí ani metadatech spuštění upstream běhů; `execution.json` odděluje "
        "provenienci vyvolání a lze jej ověřit offline opakováním se stejnými validovanými vstupy."
    )
    lines.append("")
    lines.append(
        "Publikace ani externí sdílení nejsou tímto výstupem schváleny. Lidské schválení zůstává "
        "odděleným krokem."
    )
    lines.append("")
    (destination / "report.md").write_text("\n".join(lines), encoding="utf-8")


def _fingerprint(parameters_identity, domain_identities):
    package = Path(__file__).parent
    code = {
        path.relative_to(package).as_posix(): sha256(path)
        for path in sorted(
            [
                *package.rglob("*.py"),
                *package.glob("schemas/*.json"),
                *package.glob("config/*.yaml"),
            ]
        )
    }
    inputs = _json_ready(
        {
            "contract": COMPOSITION_CONTRACT,
            "parameters": parameters_identity,
            "domains": domain_identities,
            "code": code,
            "runtime": {
                "python": platform.python_version(),
                **{
                    name: version(name)
                    for name in (
                        "duckdb",
                        "polars",
                        "PyYAML",
                        "jsonschema",
                        "xlrd",
                        "pypdf",
                        "municipal-development-framework",
                    )
                },
            },
        }
    )
    digest = hashlib.sha256(
        json.dumps(inputs, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return digest, inputs


def _identity_contract():
    return {
        "analytical_fingerprint": (
            "Stable identity of normalized municipality, requested domain scope, selected "
            "upstream analytical fingerprints and normalized analytical file inventories, "
            "composition contract version, code and runtime."
        ),
        "artifact_fingerprint": "Hash of the complete emitted file inventory including execution.json.",
        "execution_metadata_file": EXECUTION_METADATA_FILE,
        "rule": (
            "Workspace location, invocation paths, execution mode, discovery/rejection records, "
            "automatic execution details and absolute upstream execution metadata are stored "
            "only in execution.json. Upstream analytical inventory excludes execution metadata."
        ),
    }


def _reusable_checkpoint(checkpoint, digest, destination):
    if checkpoint.get("fingerprint") != digest:
        return False
    if checkpoint.get("state") not in ACCEPTED_COMPOSITION_STATES:
        return False
    analytical_files = checkpoint.get("analytical_files")
    if not isinstance(analytical_files, dict):
        return False
    if set(analytical_files) != ANALYTICAL_OUTPUT_FILES:
        return False
    allowed = ANALYTICAL_OUTPUT_FILES | {EXECUTION_METADATA_FILE}
    actual = {path.name for path in destination.iterdir() if path.is_file()} if destination.is_dir() else set()
    if not (ANALYTICAL_OUTPUT_FILES <= actual <= allowed):
        return False
    if not all(
        (destination / name).is_file() and sha256(destination / name) == expected
        for name, expected in analytical_files.items()
    ):
        return False
    validation_path = destination / "validation.json"
    if not validation_path.is_file():
        return False
    validation = read_json(validation_path)
    return validation.get("status") == checkpoint.get("state")


def run(
    query,
    *,
    district=None,
    domains=None,
    runs_root=Path("runs"),
    out=Path("runs/composition"),
    to=None,
    first=None,
    through=None,
    overrides=None,
    offline=False,
    refresh=False,
    execute_missing=True,
    assumptions=None,
    population_targets=None,
    as_of=None,
    cache=None,
    demography_cache=None,
    finance_cache=None,
    housing_cache=None,
    peers="auto",
    peer_min=None,
    peer_max=None,
):
    runs_root = Path(runs_root)
    out = Path(out)
    requested = dependencies.normalize_domains(domains)
    closure = dependencies.dependency_closure(requested)
    topological = dependencies.topological_order(closure)
    requested_to = None
    if to is not None:
        try:
            requested_to = int(to)
        except (TypeError, ValueError) as error:
            raise ValueError(f"Requested horizon --to must be an integer year: {to!r}") from error
    first_year = None
    through_year = None
    if first is not None:
        try:
            first_year = int(first)
        except (TypeError, ValueError) as error:
            raise ValueError(f"Requested --from must be an integer year: {first!r}") from error
    if through is not None:
        try:
            through_year = int(through)
        except (TypeError, ValueError) as error:
            raise ValueError(f"Requested --through must be an integer year: {through!r}") from error
    if first_year is not None and through_year is not None and first_year > through_year:
        raise ValueError("Requested --from year exceeds --through year")
    if requested_to is not None and through_year is not None and requested_to < through_year:
        raise ValueError("Requested horizon --to precedes requested --through observation year")
    normalized_overrides = {}
    for key, value in (overrides or {}).items():
        kind = dependencies.normalize_domain_name(key)
        if kind not in dependencies.DOMAIN_CONTRACTS:
            raise ValueError(f"Unsupported explicit override domain: {key!r}")
        if value is not None:
            normalized_overrides[kind] = Path(value)
    cache_root = Path(cache) if cache is not None else Path(".municipal-cache")
    requested_as_of = _normalized_date_text(as_of)
    normalized_targets = _normalize_population_targets(population_targets)
    options = {
        "requested_to": requested_to,
        "first": first_year,
        "through": through_year,
        "requested": set(requested),
        "refresh": bool(refresh),
        "offline": bool(offline),
        "closure": closure,
        "assumptions": copy.deepcopy(assumptions or {}),
        "population_targets": copy.deepcopy(population_targets),
        "normalized_population_targets": normalized_targets,
        "demography_cache": Path(demography_cache)
        if demography_cache is not None
        else cache_root / "cz-demography",
        "finance_cache": Path(finance_cache)
        if finance_cache is not None
        else cache_root / "cz-finance",
        "housing_cache": Path(housing_cache)
        if housing_cache is not None
        else cache_root / "cz-housing",
        "as_of": requested_as_of,
        "requested_as_of": requested_as_of,
        "peers": peers,
        "peer_min": peer_min,
        "peer_max": peer_max,
        "peer_request": _normalized_peer_request(
            {"peers": peers, "peer_min": peer_min, "peer_max": peer_max}
        ),
        "execute_missing": bool(execute_missing) and not bool(offline),
    }
    rejected_candidates = []
    selected, decisions, failures, execution_domains, nested_internal, _ = _resolve_domains(
        query,
        district,
        requested,
        closure,
        topological,
        runs_root,
        normalized_overrides,
        options,
        rejected_candidates,
    )
    if not selected:
        municipality = {
            "code": None,
            "name": str(query),
            "district": district,
        }
    else:
        primary_kind = next(kind for kind in dependencies.DOMAIN_ORDER if kind in selected)
        municipality = selected[primary_kind]["municipality"]
    scope_plans = _build_scope_summary(
        selected, requested, failures, options, requested_to
    )
    effective_horizon = _effective_horizon(selected, requested_to)
    failure_outcomes = {
        kind: {
            "code": failure.get("code"),
            "reason": failure.get("reason"),
            "missing_dependencies": sorted(
                failure.get("missing_dependencies") or []
            ),
        }
        for kind, failure in sorted(failures.items())
    }
    # Cross-domain logical identity: normalized selected analytical contracts,
    # requested semantic scope/coverage outcomes and normalized failure categories.
    domain_identities = {
        kind: {
            "contract_version": _domain_contract_version(selected[kind]),
            "analytical_fingerprint": selected[kind]["fingerprint"],
            "analytical_files": selected[kind]["analytical_files"],
            "state": selected[kind]["state"],
            "validation_status": selected[kind]["validation_status"],
        }
        for kind in sorted(selected)
    }
    parameters_identity = {
        "municipality": municipality,
        "requested_domains": list(requested),
        "required_domains": list(closure),
        "selected_domains": sorted(selected),
        "effective_horizon": effective_horizon,
        "requested_options": {
            "first": first_year,
            "through": through_year,
            "to": requested_to,
            "as_of": requested_as_of,
            "peers": options["peer_request"],
            "assumptions": copy.deepcopy(assumptions or {}),
            "population_targets": copy.deepcopy(normalized_targets),
        },
        "scope_coverage": scope_plans,
        "failure_outcomes": failure_outcomes,
    }
    digest, identity = _fingerprint(parameters_identity, domain_identities)
    destination = out / "results" / digest
    checkpoint_path = out / "checkpoint.json"
    execution = {
        "analytical_fingerprint": digest,
        "identity_contract": _identity_contract(),
        "invocation": {
            "query": query,
            "district": district,
            "domains": list(requested),
            "runs_root": _execution_path(runs_root),
            "out": _execution_path(out),
            "to": requested_to,
            "first": first_year,
            "through": through_year,
            "peers": peers,
            "peer_min": peer_min,
            "peer_max": peer_max,
            "overrides": {
                kind: _execution_path(path) for kind, path in sorted(normalized_overrides.items())
            },
            "offline": bool(offline),
            "execute_missing": bool(execute_missing),
            "as_of": str(as_of) if as_of is not None else None,
            "assumptions": copy.deepcopy(assumptions or {}),
            "population_targets": copy.deepcopy(population_targets),
            "cache": _execution_path(cache_root),
        },
        "dependency_resolution": decisions,
        "executed_domains": execution_domains,
        "nested_internal_runs_excluded": [_execution_path(path) for path in nested_internal],
        "rejected_candidates": sorted(
            rejected_candidates,
            key=lambda item: (
                item.get("path") or "",
                item.get("reason") or "",
                str(item.get("fingerprint") or ""),
            ),
        ),
        "absolute_selected_paths": {
            kind: _execution_path(selected[kind]["path"]) for kind in sorted(selected)
        },
        "selected_dependency_artifacts": {
            kind: {
                "full_artifact_files": selected[kind]["files"],
                "artifact_fingerprint": selected[kind].get("artifact_fingerprint"),
                "analytical_files_contract": selected[kind]["analytical_files_contract"],
                "execution_metadata_file": selected[kind]["execution_metadata_file"],
            }
            for kind in sorted(selected)
        },
        "automatic_execution_policy": (
            "Missing compatible domain runs are acquired by the standard domain workflow using "
            "shared verified source caches. Offline mode reuses existing validated runs only."
        ),
        "scope_policy": "Requested scope is not silently reduced; failed domains remain explicit unavailable areas.",
    }
    if checkpoint_path.is_file():
        try:
            old = read_json(checkpoint_path)
        except (OSError, ValueError, json.JSONDecodeError):
            old = None
        if old and _reusable_checkpoint(old, digest, destination):
            _write_json(destination / EXECUTION_METADATA_FILE, execution)
            files = {
                path.name: sha256(path)
                for path in sorted(destination.iterdir())
                if path.is_file()
            }
            old["files"] = files
            old["artifact_fingerprint"] = dependencies.artifact_fingerprint(files)
            old["execution_metadata_file"] = EXECUTION_METADATA_FILE
            old["identity_contract"] = _identity_contract()
            old["contract_version"] = COMPOSITION_CONTRACT["version"]
            _write_json(checkpoint_path, old)
            return old, True
    destination.mkdir(parents=True, exist_ok=True)
    allowed = ANALYTICAL_OUTPUT_FILES | {EXECUTION_METADATA_FILE}
    for existing in destination.iterdir():
        if existing.is_file() and existing.name not in allowed:
            existing.unlink()

    data = _load_domain_data(selected, municipality.get("code"))
    data = _clip_domain_data(data, effective_horizon)
    # Sources and consolidated evidence are assembled before consumer outputs so
    # one domain-aware consumption policy gates evidence, highlights, linkage,
    # integrated indicators and the Czech report.
    source_objects, dependency_refs, source_aliases, lineage, embedded_refs, domain_source_map = _assemble_sources(
        selected, decisions
    )
    findings, unresolved_sources, duplicate_ids, per_domain_counts = _assemble_evidence(
        selected,
        source_objects,
        domain_source_map,
        dependency_refs,
        lineage,
        effective_horizon=effective_horizon,
    )
    findings_by_original = {}
    for finding in findings:
        findings_by_original[(finding["domain"], finding.get("original_id"))] = finding
    policy = _build_evidence_policy(findings)
    consistency_checks = _build_consistency(
        selected, data, requested_to, closure, requested, failures
    )
    scope_status = _scope_overall_status(
        scope_plans, failures, closure, selected
    )
    for check in consistency_checks:
        if check["check_id"] != "domain_scope_completeness":
            continue
        if scope_status == "limited":
            check["status"] = "limited"
        elif scope_status == "consistent" and check["status"] == "consistent":
            check["status"] = "consistent"
        if not isinstance(check.get("detail"), dict):
            check["detail"] = {}
        check["detail"]["scope_coverage_status"] = scope_status
        check["detail"]["coverage_issues_by_domain"] = {
            kind: (plan.get("coverage") or {}).get("issues") or []
            for kind, plan in sorted(scope_plans.items())
        }
    consistency_checks.append(
        _check(
            "domain_scope_coverage",
            sorted(scope_plans),
            "requested observation windows, peer/as-of/population-target/horizon options and dependency minimum scope versus actual usable coverage",
            scope_status,
            mismatch_count=0,
            policy=(
                "explicit semantic options and effective requested windows are honored; "
                "shorter validated fallbacks and domain-specific earliest-regime limits are "
                "reported as explicit coverage limitations, never as full scope or contradictions"
            ),
            detail={
                "domains": scope_plans,
                "financial_scope_kinds": {
                    kind: plan.get("financial_scope_kind")
                    for kind, plan in scope_plans.items()
                    if plan.get("financial_scope_kind")
                },
            },
        )
    )
    if policy.get("unclassified"):
        consistency_checks.append(
            _check(
                "evidence_status_classification",
                sorted(selected),
                "contract-aware classification of upstream evidence statuses",
                "limited",
                mismatch_count=0,
                policy=(
                    "recognized upstream statuses are mapped contract-aware; unrecognized "
                    "statuses fail closed as unavailable with values cleared"
                ),
                detail={"unclassified": policy["unclassified"]},
            )
        )
    hard_checks = [check for check in consistency_checks if check["is_contradiction"]]
    preliminary_integrity_failed = bool(
        hard_checks
        or unresolved_sources
        or duplicate_ids
        or any(
            finding.get("domain_validation_status") == "validation_failed"
            for finding in findings
        )
    )
    policy["terminal"] = preliminary_integrity_failed
    scenario_linkage = _scenario_linkage(
        selected,
        data,
        requested_to,
        policy,
        scope_plans,
        effective_horizon,
    )
    # Cross-domain derived findings are appended with deterministic namespaced IDs.
    cross_findings, _failed_checks = _cross_domain_findings(
        selected,
        consistency_checks,
        scenario_linkage,
        data,
        municipality,
        source_objects,
        dependency_refs,
    )
    # Sources referenced by cross-domain findings must be valid registry IDs.
    for finding in cross_findings:
        invalid = [
            ref
            for ref in finding.get("source_ids", [])
            if ref not in source_objects and ref not in dependency_refs
        ]
        if invalid:
            unresolved_sources.extend(
                {"evidence_id": finding["id"], "source_id": ref} for ref in invalid
            )
    candidate_ids = [finding.get("id") for finding in findings] + [
        finding.get("id") for finding in cross_findings
    ]
    if len(set(candidate_ids)) != len(candidate_ids):
        duplicate_ids.extend(
            sorted({item for item in candidate_ids if candidate_ids.count(item) > 1})
        )
    integrity_failed = bool(
        preliminary_integrity_failed
        or hard_checks
        or unresolved_sources
        or duplicate_ids
        or any(
            finding.get("domain_validation_status") == "validation_failed"
            for finding in findings
        )
    )
    if integrity_failed and not policy.get("terminal"):
        policy["terminal"] = True
        scenario_linkage = _scenario_linkage(
            selected,
            data,
            requested_to,
            policy,
            scope_plans,
            effective_horizon,
        )
        cross_findings, _failed_checks = _cross_domain_findings(
            selected,
            consistency_checks,
            scenario_linkage,
            data,
            municipality,
            source_objects,
            dependency_refs,
        )
        for finding in cross_findings:
            invalid = [
                ref
                for ref in finding.get("source_ids", [])
                if ref not in source_objects and ref not in dependency_refs
            ]
            if invalid:
                unresolved_sources.extend(
                    {"evidence_id": finding["id"], "source_id": ref} for ref in invalid
                )
        integrity_failed = bool(
            hard_checks
            or unresolved_sources
            or duplicate_ids
            or any(
                finding.get("domain_validation_status") == "validation_failed"
                for finding in findings
            )
        )
    findings.extend(cross_findings)
    all_ids = [finding.get("id") for finding in findings]
    if len(set(all_ids)) != len(all_ids):
        duplicate_ids.extend(
            sorted({item for item in all_ids if all_ids.count(item) > 1})
        )
        integrity_failed = True
    # Recompute usability/status after cross-domain append; ensure no rejected leaks through.
    for finding in findings:
        if finding.get("consumption_status") in {"rejected", "unavailable"}:
            finding["usable"] = False
            finding["value"] = None
    if integrity_failed:
        policy["terminal"] = True
        for finding in findings:
            finding["prior_consumption_status"] = finding.get("consumption_status")
            finding["status"] = "rejected"
            finding["consumption_status"] = "rejected"
            finding["usable"] = False
            finding["usage_scope"] = _usage_scope("rejected")
            finding["value"] = None
            finding["rejection_reason"] = "composition_validation_failed"
            if finding.get("domain") == "cross-domain" and isinstance(
                finding.get("fields"), dict
            ):
                finding["fields"] = {
                    key: None for key in finding["fields"]
                }
                finding["diagnostic_only"] = True
    partial = bool(failures) or any(kind not in selected for kind in closure)
    if integrity_failed:
        validation_status = "validation_failed"
    elif partial:
        validation_status = "partial_failure"
    else:
        has_limitations = (
            any(selected[kind].get("state") != "complete" for kind in selected)
            or any(
                check["status"] in {"limited", "legitimate_methodological_difference"}
                for check in consistency_checks
            )
            or any(
                finding.get("consumption_status")
                in {"limited", "unavailable", "rejected", "bounded"}
                for finding in findings
            )
            or scope_status == "limited"
            or bool(policy.get("unclassified"))
        )
        validation_status = "complete_with_limitations" if has_limitations else "complete"
    highlights = {
        kind: _domain_highlights(
            kind,
            selected[kind],
            data,
            policy,
            scope_plans.get(kind, {}),
            effective_horizon,
        )
        for kind in dependencies.DOMAIN_ORDER
        if kind in selected
    }
    domain_summary_rows = []
    limitations_by_domain = {}
    unavailable_by_domain = {}
    for kind in dependencies.DOMAIN_ORDER:
        if kind not in selected:
            continue
        candidate = selected[kind]
        role = "requested" if kind in requested else "dependency"
        limitations = _collect_limitations(kind, candidate)
        unavailable = _collect_unavailable_areas(kind, candidate)
        limitations_by_domain[kind] = limitations
        unavailable_by_domain[kind] = unavailable
        usable_count = sum(1 for finding in findings if finding.get("domain") == kind and finding.get("usable"))
        rejected_count = sum(1 for finding in findings if finding.get("domain") == kind and finding.get("consumption_status") == "rejected")
        unavailable_count = sum(1 for finding in findings if finding.get("domain") == kind and finding.get("consumption_status") == "unavailable")
        issues = (candidate.get("validation") or {}).get("issues") or []
        scope = candidate.get("domain_scope") or {}
        if kind == "demography":
            start, end = scope.get("opening_year"), scope.get("end_year")
        elif kind == "housing":
            start, end = scope.get("first_year"), scope.get("last_year")
        elif kind == "fiscal":
            start, end = scope.get("first_fiscal_year"), scope.get("last_fiscal_year")
        elif kind == "housing-demand":
            start, end = scope.get("opening_year"), scope.get("horizon_year")
        elif kind == "finance":
            start, end = scope.get("request_first"), scope.get("latest_actual_year")
        else:
            start, end = scope.get("request_first"), scope.get("request_last")
        scope_plan = scope_plans.get(kind, {})
        requested_window = (scope_plan.get("requested_scope") or {}).get(
            "observation_window"
        ) or {}
        scope_coverage = scope_plan.get("coverage") or {}
        domain_summary_rows.append(
            {
                "domain": kind,
                "role": role,
                "selection": "selected",
                "status": candidate.get("state"),
                "contract_version": _domain_contract_version(candidate),
                "analytical_fingerprint": candidate["fingerprint"],
                "analytical_inventory_sha256": _inventory_digest(candidate["analytical_files"]),
                "horizon_start": start,
                "horizon_end": end,
                "scope_coverage_status": scope_coverage.get("status"),
                "financial_scope_kind": scope_plan.get("financial_scope_kind"),
                "requested_first": requested_window.get("first"),
                "requested_through": requested_window.get("through"),
                "actual_years": scope_plan.get("actual_years"),
                "omitted_requested_years": scope_coverage.get(
                    "omitted_requested_years"
                ),
                "unsupported_requested_years": scope_coverage.get(
                    "unsupported_requested_years"
                ),
                "peer_scope_status": (scope_coverage.get("peers") or {}).get(
                    "status"
                ),
                "dependency_fingerprints": _recorded_dependency_fingerprints(candidate),
                "findings_count": sum(1 for finding in findings if finding.get("domain") == kind),
                "usable_findings_count": usable_count,
                "rejected_findings_count": rejected_count,
                "unavailable_findings_count": unavailable_count,
                "issues_count": len(issues),
                "limitations_count": len(limitations),
                "unavailable_areas": unavailable,
            }
        )

    global_limitations = set(DEFAULT_LIMITATIONS)
    for kind, items in limitations_by_domain.items():
        for item in items:
            global_limitations.add(f"{kind}:{item}")
    if "finance" in selected:
        global_limitations.add("finance:peers_descriptive_context_not_causal_controls")
    if "fiscal" in selected or "rud" in selected:
        global_limitations.add("additional_rud_revenue_is_not_net_municipal_fiscal_benefit")
        global_limitations.add("future_legislation_is_conditional_assumption_not_guaranteed_law")
    if "housing-demand" in selected:
        global_limitations.add(
            "conditional_housing_requirements_not_market_demand_financial_feasibility_or_legal_capacity"
        )
    if {"housing-demand", "demography"} <= set(selected):
        global_limitations.add("census_march_and_annual_december_reference_dates_not_equated")
    for kind, failure in failures.items():
        global_limitations.add(f"unavailable_domain:{kind}:{failure.get('code')}")
    for kind, plan in sorted(scope_plans.items()):
        coverage = plan.get("coverage") or {}
        for issue in coverage.get("issues") or []:
            global_limitations.add(f"scope:{kind}:{issue}")
        if plan.get("financial_scope_kind") in {
            "limited_historical_finance_fallback",
            "limited_financial_baseline_for_fiscal_dependency",
        }:
            global_limitations.add(
                f"finance:{plan.get('financial_scope_kind')}"
            )

    unavailable_areas = []
    for kind, items in unavailable_by_domain.items():
        for item in items:
            unavailable_areas.append({"domain": kind, "area": item, "reason": "reported_by_domain_validation"})
    for kind, failure in sorted(failures.items()):
        unavailable_areas.append(
            {
                "domain": kind,
                "area": "domain_run",
                "reason": failure.get("reason"),
                "code": failure.get("code"),
            }
        )
    for kind, plan in sorted(scope_plans.items()):
        coverage = plan.get("coverage") or {}
        if coverage.get("omitted_requested_years"):
            unavailable_areas.append(
                {
                    "domain": kind,
                    "area": "requested_observation_years",
                    "reason": "omitted_requested_years:"
                    + ",".join(map(str, coverage["omitted_requested_years"])),
                }
            )
        if coverage.get("unsupported_requested_years"):
            unavailable_areas.append(
                {
                    "domain": kind,
                    "area": "requested_observation_years_before_domain_support",
                    "reason": "unsupported_requested_years:"
                    + ",".join(map(str, coverage["unsupported_requested_years"])),
                }
            )
        peer_coverage = coverage.get("peers") or {}
        if not peer_coverage.get("satisfied", True):
            unavailable_areas.append(
                {
                    "domain": kind,
                    "area": "peer_comparison",
                    "reason": peer_coverage.get("status")
                    or "omitted_requested_peer_coverage",
                }
            )
        actual_scope = plan.get("actual_scope") or {}
        missing_scenarios = (
            (actual_scope.get("projection_endpoint_coverage") or {}).get(
                "missing_scenarios"
            )
            or []
        )
        if missing_scenarios:
            unavailable_areas.append(
                {
                    "domain": kind,
                    "area": "projection_scenario_endpoints",
                    "reason": "missing_requested_scenarios:"
                    + ",".join(missing_scenarios),
                }
            )

    integrated_rows = _integrated_indicators(
        selected, highlights, findings_by_original
    )
    validation = {
        "status": validation_status,
        "contract": COMPOSITION_CONTRACT,
        "municipality": municipality,
        "analytical_fingerprint": digest,
        "requested_domains": list(requested),
        "required_domains": list(closure),
        "selected_domains": sorted(selected),
        "failed_domains": failures,
        "failure_outcomes": failure_outcomes,
        "effective_horizon": effective_horizon,
        "scope_coverage": scope_plans,
        "financial_scope_kinds": {
            kind: plan.get("financial_scope_kind")
            for kind, plan in scope_plans.items()
            if plan.get("financial_scope_kind")
        },
        "dependency_graph": {
            "status": dependencies.validate_dependency_graph()["status"],
            "nodes": list(closure),
            "edges": [
                {
                    "domain": kind,
                    "depends_on": list(dependencies.DOMAIN_CONTRACTS[kind]["dependencies"]),
                }
                for kind in closure
            ],
            "topological_order": topological,
        },
        "domain_validation": {
            kind: {
                "state": selected[kind]["state"],
                "validation_status": selected[kind]["validation_status"],
                "analytical_fingerprint": selected[kind]["fingerprint"],
                "analytical_inventory_sha256": _inventory_digest(
                    selected[kind]["analytical_files"]
                ),
                "contract_version": _domain_contract_version(selected[kind]),
                "inventory_exact": True,
                "analytical_inventory_verified": True,
                "municipality": selected[kind]["municipality"],
                "selection": "selected",
                "role": "requested" if kind in requested else "dependency",
                "scope_coverage_status": (scope_plans.get(kind) or {})
                .get("coverage", {})
                .get("status"),
                "projection_available": selected[kind].get("projection_available")
                if kind == "demography"
                else None,
            }
            for kind in sorted(selected)
        },
        "dependency_identity": {
            kind: lineage[kind]["recorded_dependency_fingerprints"]
            for kind in sorted(lineage)
        },
        "nested_internal_runs_discovery_policy": (
            "internal nested workflow runs are excluded from independent analytical "
            "dependency discovery and diagnostics; actual excluded paths are recorded "
            "only in execution.json"
        ),
        "cross_domain_consistency": {
            check["check_id"]: {
                key: value for key, value in check.items() if key not in {"check_id"}
            }
            for check in consistency_checks
        },
        "consistency_checks": consistency_checks,
        "checks": [
            {
                "check": check["check_id"],
                "status": check["status"],
                "is_contradiction": check["is_contradiction"],
                "domains": check["domains"],
            }
            for check in consistency_checks
        ],
        "evidence_integrity": {
            "status": "passed" if not unresolved_sources and not duplicate_ids else "failed",
            "findings_count": len(findings),
            "unique_ids": len(set(all_ids)),
            "duplicate_ids": sorted(set(duplicate_ids)),
            "unresolved_source_references": unresolved_sources,
            "rejected_findings_not_usable": all(
                not finding.get("usable")
                for finding in findings
                if finding.get("consumption_status") in {"rejected", "unavailable"}
            ),
            "namespaces": sorted({finding.get("domain") for finding in findings}),
            "per_domain_status_counts": per_domain_counts,
            "unclassified_evidence_statuses": policy.get("unclassified", []),
            "out_of_composition_scope_findings": sorted(
                finding["id"]
                for finding in findings
                if finding.get("composition_scope_status")
                == "excluded_upstream_beyond_effective_horizon"
            ),
            "all_findings_rejected_on_validation_failure": validation_status
            == "validation_failed",
        },
        "source_integrity": {
            "status": "passed" if not unresolved_sources else "failed",
            "consolidated_source_objects": len(source_objects),
            "dependency_references": len(dependency_refs),
            "source_aliases": len(source_aliases),
            "embedded_dependency_references": embedded_refs,
            "checked_findings": len(findings),
            "unresolved_source_references": len(unresolved_sources),
        },
        "scenario_horizon": {
            "requested_to": requested_to,
            "effective_horizon": effective_horizon,
            "demography_projection_available": selected.get("demography", {}).get(
                "projection_available"
            )
            if "demography" in selected
            else None,
            "upstream_demography_projection_end_year": selected.get("demography", {}).get(
                "end_year"
            )
            if "demography" in selected
            else None,
        },
        "limitations": sorted(global_limitations),
        "limitations_by_domain": limitations_by_domain,
        "unavailable_areas": unavailable_areas,
        "historical_domain_validation": {
            kind: {
                "status": selected[kind]["validation_status"],
                "issues_count": len((selected[kind].get("validation") or {}).get("issues") or []),
            }
            for kind in sorted(selected)
        },
        "identity_contract": _identity_contract(),
        "checkpoint_inventory_exact": True,
        "offline_reproduction_supported": True,
        "publication_approval": "pending",
        "web_publication": "not_implemented",
    }

    sources_payload = {
        "contract": COMPOSITION_CONTRACT,
        "municipality": municipality,
        "sources": source_objects,
        "dependency_references": dependency_refs,
        "source_aliases": source_aliases,
        "reference_index": {
            **{
                source_key: {"type": "source", "id": canonical}
                for source_key, canonical in sorted(source_aliases.items())
            },
            **{
                reference: {"type": "dependency_reference", "id": reference}
                for reference in sorted(dependency_refs)
            },
        },
        "domain_lineage": lineage,
        "normalization": (
            "Source metadata is normalized without download timestamps, resolved URLs or cache "
            "paths; identical physical source objects are stored once with aliases and used_by domains."
        ),
    }

    evidence_payload = {
        "contract": COMPOSITION_CONTRACT,
        "municipality": municipality,
        "status": validation_status,
        "analytical_fingerprint": digest,
        "findings": findings,
        "definitions": {
            "composition": (
                "Cross-domain consolidation of independently validated domain runs linked by "
                "official municipality identity and compatible scenario identities."
            ),
            "cross_domain_findings": (
                "Cross-domain derived findings describe consistency or conditional co-occurrence; "
                "they are not causal, strategic or net-benefit conclusions."
            ),
            "conditional_scenarios": (
                "Fiscal and housing-demand scenarios are conditional on explicit assumptions. "
                "Additional RUD revenue is not net municipal fiscal benefit; conditional housing "
                "requirements are not market demand, financially feasible construction or legally available capacity."
            ),
            "units": (
                "Residents, households, occupied dwellings and total dwellings remain distinct; "
                "finance values are CZK with named nominal/real price basis; fiscal values are CZK."
            ),
            "reference_dates": (
                "Census 2021-03-26 is not equated with annual 2021-12-31; finance exposure at "
                "1 January Y corresponds to annual year-end stock at 31 December Y-1."
            ),
        },
        "consumption_contract": {
            "authoritative_statuses": ["complete", "complete_with_limitations", "partial_failure"],
            "rejected_rule": (
                "Findings with consumption_status rejected or unavailable, or usable=false, must not be "
                "used for interpretation, aggregation or decisions even after composition. Rejected "
                "domain runs are never selected as reusable dependencies."
            ),
            "conditional_rule": (
                "conditional findings describe scenario outputs under explicit assumptions, not observed "
                "statistics, forecasts, legal entitlements or guarantees."
            ),
            "cross_domain_rule": (
                "Cross-domain linkage identifies compatible scenario identities and conditional "
                "co-occurrence; it does not establish causality or support strategic conclusions alone."
            ),
            "partial_failure_rule": (
                "partial_failure means requested scope is incomplete. Successful independent domains "
                "remain traceable, failed or unavailable domains are not replaced by zero and must not be "
                "described as covered."
            ),
            "boundaries": {
                "additional_rud_revenue_is_not_net_municipal_fiscal_benefit": True,
                "conditional_housing_requirements_are_not_market_demand": True,
                "peers_are_descriptive_not_causal_controls": True,
                "future_legislation_is_conditional_assumption": True,
            },
        },
        "assumptions": [
            "All selected domains identify the same official municipality and were validated against their own contracts.",
            "Selected upstream analytical inventories exclude upstream execution metadata from downstream identity.",
            "Cross-domain population comparisons use identical reference dates and skip disclosed territorial breaks.",
            "Census stock observations and annual population stocks are distinct reference dates and are not forced equal.",
        ],
        "limitations": sorted(global_limitations),
        "source_registry": "sources.json",
        "validation": "validation.json",
        "framework_version": version("municipal-development-framework"),
        "publication_approval": "pending",
        "analysis_origin": "deterministic",
    }

    manifest = {
        "contract": COMPOSITION_CONTRACT,
        "municipality": municipality,
        "status": validation_status,
        "analytical_fingerprint": digest,
        "request": {
            "requested_domains": list(requested),
            "required_domains": list(closure),
            "selected_domains": sorted(selected),
            "roles": {
                kind: "requested" if kind in requested else "dependency"
                for kind in sorted(selected)
            },
            "requested_to": requested_to,
            "horizon": effective_horizon,
            "first_year": first_year,
            "through_year": through_year,
            "requested_as_of": requested_as_of,
            "requested_peers": options["peer_request"],
            "requested_population_targets": copy.deepcopy(normalized_targets),
            "global_requested_options": {
                "first": first_year,
                "through": through_year,
                "to": requested_to,
                "as_of": requested_as_of,
                "peers": options["peer_request"],
                "assumptions": copy.deepcopy(assumptions or {}),
                "population_targets": copy.deepcopy(normalized_targets),
            },
            "scope_coverage": scope_plans,
            "failure_outcomes": failure_outcomes,
            "upstream_source_scope": {
                "demography_projection_available": selected.get("demography", {}).get(
                    "projection_available"
                )
                if "demography" in selected
                else None,
                "demography_projection_end_year": selected.get("demography", {}).get(
                    "end_year"
                )
                if "demography" in selected
                else None,
                "composition_effective_horizon": effective_horizon,
                "basis": (
                    "requested_horizon"
                    if requested_to is not None
                    else "upstream_projection_horizon"
                    if effective_horizon is not None
                    else "history_only_no_projection"
                ),
            },
        },
        "dependency_graph": {
            "nodes": list(closure),
            "edges": {
                kind: list(dependencies.DOMAIN_CONTRACTS[kind]["dependencies"])
                for kind in closure
            },
            "topological_order": topological,
        },
        "domains": {
            kind: {
                "role": "requested" if kind in requested else "dependency",
                "selection": "selected",
                "status": selected[kind]["state"],
                "validation_status": selected[kind]["validation_status"],
                "contract_version": _domain_contract_version(selected[kind]),
                "analytical_fingerprint": selected[kind]["fingerprint"],
                "result_directory": selected[kind]["checkpoint"].get("result_directory"),
                "analytical_files": selected[kind]["analytical_files"],
                "analytical_inventory_sha256": _inventory_digest(
                    selected[kind]["analytical_files"]
                ),
                "analytical_files_contract": selected[kind]["analytical_files_contract"],
                "execution_metadata_file": selected[kind]["execution_metadata_file"],
                "dependency_fingerprints": _recorded_dependency_fingerprints(selected[kind]),
                "scope": selected[kind].get("domain_scope") or {},
                "upstream_source_scope": selected[kind].get("domain_scope") or {},
                "requested_scope": (scope_plans.get(kind) or {}).get(
                    "requested_scope", {}
                ),
                "actual_scope": (scope_plans.get(kind) or {}).get("actual_scope", {}),
                "coverage": (scope_plans.get(kind) or {}).get("coverage", {}),
                "dependency_minimum_scope": (scope_plans.get(kind) or {}).get(
                    "dependency_minimum_scope", {}
                ),
                "financial_scope_kind": (scope_plans.get(kind) or {}).get(
                    "financial_scope_kind"
                ),
                "financial_scope_kind_note": (scope_plans.get(kind) or {}).get(
                    "financial_scope_kind_note"
                ),
                "composition_scope": (scope_plans.get(kind) or {}).get(
                    "composition_scope", {}
                ),
                "municipality": selected[kind]["municipality"],
                "highlights": highlights.get(kind, {}),
                "limitations": limitations_by_domain.get(kind, []),
                "unavailable_areas": unavailable_by_domain.get(kind, []),
                "validation_summary": {
                    "status": selected[kind]["validation_status"],
                    "issues_count": len(
                        (selected[kind].get("validation") or {}).get("issues") or []
                    ),
                    "limitations_count": len(limitations_by_domain.get(kind, [])),
                },
            }
            for kind in sorted(selected)
        },
        "failed_domains": failures,
        "failure_outcomes": failure_outcomes,
        "cross_domain_consistency": {
            "checks": consistency_checks,
            "contradictions": [check["check_id"] for check in hard_checks],
            "legitimate_methodological_differences": [
                check["check_id"]
                for check in consistency_checks
                if check["status"] == "legitimate_methodological_difference"
            ],
            "limited_checks": [
                check["check_id"]
                for check in consistency_checks
                if check["status"] == "limited"
            ],
        },
        "scenario_linkage": scenario_linkage,
        "evidence_summary": {
            "findings_count": len(findings),
            "usable_findings_count": sum(1 for item in findings if item.get("usable")),
            "conditional_findings_count": sum(
                1 for item in findings if item.get("consumption_status") == "conditional"
            ),
            "rejected_findings_count": sum(
                1 for item in findings if item.get("consumption_status") == "rejected"
            ),
            "unavailable_findings_count": sum(
                1 for item in findings if item.get("consumption_status") == "unavailable"
            ),
            "cross_domain_findings": [
                item["id"] for item in findings if item.get("domain") == "cross-domain"
            ],
            "file": "evidence.json",
        },
        "sources_summary": {
            "source_objects": len(source_objects),
            "dependency_references": len(dependency_refs),
            "source_aliases": len(source_aliases),
            "registry_file": "sources.json",
        },
        "limitations": sorted(global_limitations),
        "unavailable_areas": unavailable_areas,
        "publication_approval": "pending",
        "web_publication": "not_implemented",
    }

    parameters_payload = {
        "contract": COMPOSITION_CONTRACT,
        "municipality": municipality,
        "request": {
            "requested_domains": list(requested),
            "required_domains": list(closure),
            "selected_domains": sorted(selected),
            "requested_to": requested_to,
            "effective_horizon": effective_horizon,
            "first_year": first_year,
            "through_year": through_year,
            "requested_as_of": requested_as_of,
            "requested_peers": options["peer_request"],
            "requested_population_targets": copy.deepcopy(normalized_targets),
            "global_requested_options": {
                "first": first_year,
                "through": through_year,
                "to": requested_to,
                "as_of": requested_as_of,
                "peers": options["peer_request"],
                "assumptions": copy.deepcopy(assumptions or {}),
                "population_targets": copy.deepcopy(normalized_targets),
            },
            "failure_outcomes": failure_outcomes,
        },
        "scope_coverage": scope_plans,
        "domain_contracts": {
            kind: dependencies.DOMAIN_CONTRACTS[kind]
            for kind in sorted(selected)
        },
        "dependency_resolution": {
            kind: {
                "selection": "selected",
                "selected": (decisions.get(kind) or {}).get("selected"),
            }
            for kind in sorted(decisions)
        },
        "assumptions": [
            "Composition reuses validated domain outputs and does not recalculate domain analytics.",
            "Missing dependencies are acquired only through the standard domain workflows.",
            "Cross-domain findings describe consistency and conditional co-occurrence, not causality.",
        ],
        "limitations": sorted(global_limitations),
        "source_registry": "sources.json",
        "execution_metadata_file": EXECUTION_METADATA_FILE,
    }

    _write_json(destination / "manifest.json", manifest)
    _write_csv(destination / "domain_summary.csv", domain_summary_rows, DOMAIN_SUMMARY_FIELDS)
    consistency_csv_rows = []
    for check in consistency_checks:
        row = dict(check)
        row["domains"] = ",".join(check["domains"])
        row["detail"] = json.dumps(
            _json_ready(check.get("detail") or {}), ensure_ascii=False, sort_keys=True
        )
        row["checked_years"] = ",".join(map(str, check.get("checked_years") or []))
        row["comparable_years"] = ",".join(map(str, check.get("comparable_years") or []))
        row["skipped_years"] = json.dumps(
            _json_ready(check.get("skipped_years") or []), ensure_ascii=False, sort_keys=True
        )
        consistency_csv_rows.append(row)
    _write_csv(
        destination / "cross_domain_consistency.csv",
        consistency_csv_rows,
        CONSISTENCY_FIELDS,
    )
    _write_csv(
        destination / "scenario_linkage.csv",
        scenario_linkage,
        SCENARIO_LINKAGE_FIELDS,
    )
    _write_csv(
        destination / "integrated_indicators.csv",
        integrated_rows,
        INDICATOR_FIELDS,
    )
    _write_json(destination / "sources.json", sources_payload)
    _write_json(destination / "evidence.json", evidence_payload)
    _write_json(destination / "validation.json", validation)
    _write_json(destination / "parameters.json", parameters_payload)
    _write_json(destination / "run_identity.json", identity)
    _write_report(
        destination,
        municipality,
        requested,
        closure,
        failures,
        validation_status,
        selected,
        decisions,
        highlights,
        consistency_checks,
        scenario_linkage,
        findings,
        sources_payload,
        validation,
    )
    _write_json(destination / EXECUTION_METADATA_FILE, execution)
    expected = ANALYTICAL_OUTPUT_FILES | {EXECUTION_METADATA_FILE}
    files = {
        path.name: sha256(path) for path in sorted(destination.iterdir()) if path.is_file()
    }
    if set(files) != expected:
        raise ValueError(
            f"Composition output inventory mismatch: {sorted(set(files) ^ expected)}"
        )
    checkpoint = {
        "state": validation_status,
        "fingerprint": digest,
        "validation_status": validation_status,
        "analytical_fingerprint": digest,
        "artifact_fingerprint": dependencies.artifact_fingerprint(files),
        "result_directory": f"results/{digest}",
        "analytical_files": {
            name: files[name] for name in sorted(ANALYTICAL_OUTPUT_FILES)
        },
        "execution_metadata_file": EXECUTION_METADATA_FILE,
        "identity_contract": _identity_contract(),
        "contract_version": COMPOSITION_CONTRACT["version"],
        "files": files,
    }
    _write_json(checkpoint_path, checkpoint)
    if validation_status == "validation_failed":
        raise ValueError(
            "Cross-domain composition validation failed: "
            + "; ".join(
                [check["check_id"] for check in hard_checks]
                + (["unresolved_source_references"] if unresolved_sources else [])
                + (["duplicate_evidence_ids"] if duplicate_ids else [])
            )
        )
    return checkpoint, False
