"""Publish deterministic, local-only finance evidence packages."""

import json
from pathlib import Path

from . import finance, finance_input, finance_scenarios
from .demography import check_schema
from .demography_cli import CODES, csv_payload, json_payload
from .population_input import json_bytes, local_bytes
from .projection_cli import publish
from .sources import Unavailable, sha
from .territory import digest

METHOD = "sk-budget-bridge/v2"


def register(commands):
    parser = commands.add_parser(
        "audit-finance-sk", help="Audit Handlová 2021–25 offline (partial = exit 5)"
    )
    parser.add_argument("--country", choices=["SK"], required=True)
    parser.add_argument("--code", choices=["513997"], required=True)
    for name in ("config", "inputs", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)


def report(result):
    coverage = result["coverage"]
    lines = [
        "# Handlová · finančná vzorka · PARTIAL",
        "",
        f"Počet buniek {coverage['cells']}. Kontroly s rozdielom "
        f"{coverage['differences']} z {coverage['checks']}. Tolerancia 0 centov.",
        "",
        "| Rok | Bežné saldo v centoch |",
        "| --- | ---: |",
    ]
    for row in result["indicators"]:
        if row["metric"] == "current_balance":
            lines.append(f"| {row['year']} | {row['cents']} |")
    for check in result["residuals"]:
        if check["verdict"] == "difference":
            lines.append(f"- {check['target']} · rezíduum {check['residual_cents']} centov")
    lines.extend(
        [
            "",
            "## Plnenie príjmov RO 2025 (%)",
            "",
            "| Položka | Strana | Uvedené | Prepočet | Kontrola |",
            "| --- | ---: | ---: | ---: | --- |",
        ]
    )
    for rate in result["ro_execution"]:
        expected = (rate["expected"] or "—").replace(".", ",")
        lines.append(
            f"| {rate['key']} | {rate['selector']['page']} | {rate['original'] or '—'} "
            f"| {expected} | {rate['verdict']} |"
        )
    lines.extend(
        [
            "",
            result["strategy"]["ME03"]["finding"],
            "",
            "Zákonný nárok DPFO a posúdenie dlhových pravidiel sú nedostupné.",
            "RÚZ má konsolidovaný rozsah. Chýba nezávislé potvrdenie celej bilancie.",
            "",
            f"Citlivosti 2040 · {result['scenarios']['status']}. Bez garancie vývoja.",
            "",
        ]
    )
    return "\n".join(lines).encode()


def audit(config, sources, data):
    cells, rates = finance_input.extract(sources, data)
    check_schema("sk-finance-cells.schema.json", cells)
    values = finance.index(cells)
    checks = finance.reconcile(values)
    execution = finance.ro_execution(values, rates)
    upstream = finance_scenarios.upstream(data["PHASE_2_PROJECTION.md"].decode())
    mapping = {row["id"]: finance_input.classification(row["year"], row["key"]) for row in cells}
    identity = dict(
        contract=config["contract"],
        method=METHOD,
        config=config,
        sources=sources,
        classification=mapping,
        upstream=upstream,
        ro_execution=execution,
        cells_sha256=digest(cells),
    )
    coverage = dict(
        years=list(finance_input.ROWS),
        scope="summary_sample",
        cells=len(cells),
        checks=len(checks),
        differences=sum(c["verdict"] == "difference" for c in checks),
        rate_checks=len(execution),
        rate_differences=sum(r["verdict"] == "FAIL" for r in execution),
        rate_unavailable=sum(r["verdict"] == "UNAVAILABLE" for r in execution),
        independent_check="unavailable",
        consolidated_ruz="not_comparable",
        mf_fin="unavailable",
        per_capita="unavailable",
        real_eur="unavailable",
        statutory_debt="unavailable",
        statutory_service="unavailable",
        debt_rules="pinned" if "debtLaw" in data else "unavailable",
        debt_limitations=["unverified_exclusions", "unverified_adjusted_denominator"],
    )
    return dict(
        **identity,
        status="partial",
        fingerprint=digest(identity),
        coverage=coverage,
        cells=cells,
        residuals=checks,
        indicators=finance.indicators(values),
        strategy=finance.strategy(checks),
        dpfo=finance_scenarios.dpfo(values, data),
        scenarios=finance_scenarios.scenarios(values, config, upstream, checks),
    )


def outputs(result):
    files = {"audit.json": json_payload(result), "audit.md": report(result)}
    for name in (
        "sources",
        "coverage",
        "classification",
        "scenarios",
        "dpfo",
        "strategy",
        "indicators",
        "residuals",
    ):
        files[name + ".json"] = json_payload(result[name])
    for name in ("cells", "residuals", "indicators"):
        rows = result[name]
        files[name + ".csv"] = csv_payload(
            rows, list(dict.fromkeys(k for row in rows for k in row))
        )
    files["manifest.json"] = json_payload(
        dict(
            contract=result["contract"],
            method=METHOD,
            fingerprint=result["fingerprint"],
            sha256={k: sha(v) for k, v in files.items()},
        )
    )
    return files


def run(args):
    try:
        config = json_bytes(local_bytes(args.config))
        finance_scenarios.validate(config)
        result = audit(config, *finance_input.load(args.inputs, args.code))
        publish(args.out / result["fingerprint"], outputs(result))
        summary = {k: result[k] for k in ("status", "coverage", "fingerprint")}
    except Unavailable as exc:
        summary = dict(status="source_unavailable", reason=str(exc))
    except (FileNotFoundError, PermissionError) as exc:
        summary = dict(status="source_unavailable", reason=Path(exc.filename).name)
    except (ValueError, TypeError, KeyError, IndexError, OSError) as exc:
        summary = dict(status="invalid", reason=str(exc))
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return CODES[summary["status"]]
