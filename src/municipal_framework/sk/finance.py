"""Cent-exact, scoped tests of the annual summaries, not a financial opinion."""

from decimal import ROUND_HALF_UP, Decimal

from .finance_input import (
    DEBT_BASE,
    DETAIL,
    ICO,
    PHASES,
    RO_DETAIL,
    ROWS,
    TERRITORY,
    classification,
)


def index(cells):
    expected = {
        (year, phase, key) for year, rows in ROWS.items() for phase in PHASES for key in rows
    }
    expected.update(
        (2025, "actual", k) for k in (*DETAIL, "road_interest", "road_principal", "road_crosscheck")
    )
    expected.update((2025, p, "road") for p in PHASES)
    expected.update((2025, "approved", k) for k in (*RO_DETAIL, "ro_subtotal"))
    expected.update((2024, "actual", k) for k in DEBT_BASE)
    expected.add((2025, "forecast", "mf_base"))
    expected.add((2025, "forecast", "mf_dpfo"))
    values = {}
    for row in cells:
        y, p, k = row["year"], row["phase"], row["key"]
        ref = f"{y}.{p}.{k}"
        required = dict(
            id=ref,
            territory=TERRITORY,
            ico=ICO,
            consolidated=False,
            unit="EUR",
            scale=1,
            period_end=f"{y}-12-31",
            status="observed",
            **classification(y, k),
        )
        if (
            (y, p, k) not in expected
            or type(row["cents"]) is not int
            or any(
                row[field] != v or type(row[field]) is not type(v) for field, v in required.items()
            )
        ):
            raise ValueError(f"Duplicate or incompatible finance cell {ref}")
        expected.remove((y, p, k))
        values[ref] = row["cents"]
    if expected:
        raise ValueError("Incomplete annual sample")
    return values


def compare(values, target, terms):
    residual = values[target] - sum(values[k] * sign for k, sign in terms.items())
    return dict(
        target=target,
        terms=terms,
        residual_cents=residual,
        tolerance_cents=0,
        verdict="difference" if residual else "equal",
    )


def reconcile(values):
    checks = []
    for year in ROWS:
        for phase in PHASES:
            prefix = f"{year}.{phase}."
            for target, side in (("income", "in"), ("expense", "out")):
                parts = ["current", "capital", "fo"]
                if year == 2021:
                    parts.append("ro")
                if year == 2025:
                    parts.extend(["ro", "ro_capital"])
                checks.append(
                    compare(
                        values, prefix + target, {prefix + part + "_" + side: 1 for part in parts}
                    )
                )
            checks.append(
                compare(values, prefix + "balance", {prefix + "income": 1, prefix + "expense": -1})
            )
    prefix = "2025.approved."
    items = {prefix + k: 1 for k in RO_DETAIL}
    for target in ("ro_in", "ro_subtotal"):
        checks.append(compare(values, prefix + target, items))
    prefix = "2024.actual."
    checks.append(compare(values, prefix + "previous_current", {prefix + "current_in": 1}))
    checks.append(
        compare(
            values,
            prefix + "service_base",
            {prefix + k: 1 for k in DEBT_BASE if k != "service_base"},
        )
    )
    equations = {
        "current_income": "current_in ro_in",
        "current_expense": "current_out ro_out",
        "capital_income": "capital_in ro_capital_in",
        "capital_expense": "capital_out ro_capital_out",
        "current_balance": "current_income -current_expense",
        "capital_balance": "capital_income -capital_expense",
        "nonfinancial": "current_balance capital_balance",
        "net_fo": "fo_in -deposit_in -fo_out deposit_out",
        "net_income": "income -deposit_in",
        "net_expense": "expense -deposit_out",
        "net_balance": "nonfinancial net_fo",
        "adjusted_balance": "net_balance -excluded",
        "service": "principal interest",
        "reported_service": "service early_adjustment",
        "road": "road_interest road_principal",
        "road_crosscheck": "road",
    }
    prefix = "2025.actual."
    for target, formula in equations.items():
        terms = {prefix + k.lstrip("-"): -1 if k.startswith("-") else 1 for k in formula.split()}
        checks.append(compare(values, prefix + target, terms))
    checks.append(
        compare(
            values, prefix + "net_balance", {prefix + "net_income": 1, prefix + "net_expense": -1}
        )
    )
    return checks


def percentage(n, d):
    if d <= 0:
        return None
    return str((Decimal(n) * 100 / d).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def indicators(values):
    results = []
    for y in ROWS:
        prefix = f"{y}.actual."
        for key in ("income", "expense", "capital_out"):
            numerator = prefix + key
            denominator = f"{y}.amended.{key}"
            results.append(
                dict(
                    year=y,
                    metric=key + "_execution",
                    numerator=numerator,
                    denominator=denominator,
                    percent=percentage(values[numerator], values[denominator]),
                )
            )
        a, b = ("current_income", "current_expense") if y == 2025 else ("current_in", "current_out")
        terms = {prefix + a: 1, prefix + b: -1}
        if y == 2021:
            terms.update({prefix + "ro_in": 1, prefix + "ro_out": -1})
        results.append(
            dict(
                year=y,
                metric="current_balance",
                terms=terms,
                cents=sum(values[k] * sign for k, sign in terms.items()),
            )
        )
    prefix = "2025.actual."
    for key in ("current_grants", "tax", "dpfo", "property_tax", "waste_fee", "capital_grants"):
        denominator = prefix + ("capital_in" if key == "capital_grants" else "current_in")
        results.append(
            dict(
                year=2025,
                metric=key + "_share_city",
                numerator=prefix + key,
                denominator=denominator,
                percent=percentage(values[prefix + key], values[denominator]),
            )
        )
    return results


def strategy(checks):
    links = {
        key: dict(status="open", source="PHASE_3_STRATEGY_AUDIT.md", selector=key)
        for key in ("ME01", "ME02", "ME03", "FIN01", "MON01")
    }
    match = all(
        c["verdict"] == "equal" for c in checks if c["target"].startswith("2025.actual.road")
    )
    links["ME03"].update(
        context=[f"2025.{phase}.road" for phase in PHASES]
        + [
            "2025.actual.road_interest",
            "2025.actual.road_principal",
            "2025.actual.road_crosscheck",
        ],
        evidence="performance.pdf p.60 lines 9–15,20–29; actual.pdf p.28 line 34",
        finding=(
            "Podprogram 7.2 pokrýva istinu a úroky. Prepojenie s cieľom 10 km ostáva otvorené."
            if match
            else "Sumy podprogramu 7.2 sa nezhodujú. Väzba ostáva otvorená."
        ),
    )
    return links
