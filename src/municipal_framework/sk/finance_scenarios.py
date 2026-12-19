"""Illustrative sensitivities, with no imputation of statutory entitlements."""

import re
from decimal import ROUND_HALF_UP, Decimal

from .demography import check_schema
from .finance_input import LEGAL


def validate(config):
    check_schema("sk-finance.schema.json", config)
    if len({v["name"] for v in config["variants"]}) != len(config["variants"]):
        raise ValueError("Duplicate assumption name")
    if any(type(n) is not int for v in config["variants"] for k, n in v.items() if k != "name"):
        raise ValueError("Integer assumptions required")


def dpfo(values, data):
    base = "2025.forecast.mf_base"
    june = "2025.forecast.mf_dpfo"
    actual = "2025.actual.dpfo"
    absent = sorted((LEGAL - {"debtLaw"}) - data.keys())
    return dict(
        status="partial",
        law_status="unavailable" if absent else "pinned",
        missing_laws=absent,
        entitlement_cents=None,
        entitlement_gap_cents=None,
        missing=[
            "monthly_distributable_pool",
            "national_residents",
            "altitude_weighted_total",
            "size_weighted_total",
            "school_weighted_total_and_category_revisions",
            "national_62_plus",
            "advance_and_year_end_settlements",
        ],
        base=base,
        june=june,
        actual=actual,
        revision_cents=values[june] - values[base],
        actual_minus_june_cents=values[actual] - values[june],
        comparison="arithmetic_only",
        rules=None
        if absent
        else dict(
            year=2025,
            municipal_pool_pct="55.1",
            weights_pct=dict(residents="28.8", size="40", school="24.9", age62="6.3"),
            residents_altitude_fraction_pct=57,
            reference="2024-01-01",
            altitude_factor="1.2045",
            size_factor="0.94",
            rounding="monthly_whole_EUR",
            selectors=["law564 §2,4,7l", "lawMay §2,4,7m", "law668 §2, annex 1–4"],
        ),
    )


def upstream(report):
    def line(key):
        matches = re.findall(rf"^\| {re.escape(key)} \| (.+?) \|$", report, re.M)
        if len(matches) != 1:
            raise ValueError(f"Ambiguous projection row {key}")
        return matches[0]

    opening = [int(x) for x in line("2026").split(" | ")]
    end = [int(x) for x in line("2040").split(" | ")]
    if opening != [15595] * 3 or end != [13467, 13285, 12837]:
        raise ValueError("Incompatible phase 2 denominator or horizon")
    return dict(
        source="PHASE_2_PROJECTION.md",
        fingerprint=line("fingerprint"),
        projection_sha256=line("projection.json"),
        opening=opening[0],
        end=end,
    )


def rounded(amount):
    return int(amount.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def scenarios(values, config, population, checks):
    if any(c["residual_cents"] for c in checks if c["target"].startswith("2025.actual.")):
        return dict(status="unavailable", reason="baseline_difference", rows=[])
    fields = ["current_income", "dpfo", "current_grants", "current_expense", "capital_expense"]
    refs = {k: "2025.actual." + k for k in fields}
    income, tax, grants, cost, capital = (Decimal(values[refs[k]]) for k in fields)
    other = income - tax - grants
    if other < 0:
        raise ValueError("Overlapping revenue components")
    rows = []
    for v in config["variants"]:
        share = Decimal(v["variable_pct"]) / 100
        prices = (1 + Decimal(v["inflation_bp"]) / 10000) ** 15
        receipts = rounded(income + other * v["other_revenue_pct"] / 100)
        investment = rounded(capital * prices * v["investment_pct"] / 100)
        for label, n in zip(
            ("lower_loss", "reference", "higher_loss"), population["end"], strict=True
        ):
            fixed = rounded(cost * (1 - share) * prices)
            variable = rounded(cost * share * prices * n / population["opening"])
            rows.append(
                dict(
                    variant=v["name"],
                    scenario=label,
                    population_2040=n,
                    current_income_cents=receipts,
                    fixed_cents=fixed,
                    variable_cents=variable,
                    current_balance_cents=receipts - fixed - variable,
                    investment_cents=investment,
                )
            )
    return dict(
        status="illustrative",
        references=refs,
        upstream=population,
        assumptions=config["variants"],
        target="2040-01-01",
        price_steps=15,
        rows=rows,
    )
