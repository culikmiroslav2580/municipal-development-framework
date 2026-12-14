"""Shared components extracted from fiscal revenue."""

from dataclasses import replace
from itertools import product

from municipal_framework.cz.rud_rules import (
    CITY_FACTORS,
    D,
    components,
    national_denominators,
)


def grow(value, rate, elapsed):
    return value * (1 + D(str(rate))) ** elapsed


def rest_of_country(national_rows, code, year, cfg):
    elapsed = year - cfg["opening_year"] - 1
    if elapsed < 0:
        raise ValueError("September 2026 rules cannot be applied retrospectively here")
    variant = cfg["national_variant"]
    return [
        replace(
            row,
            population=grow(
                row.population,
                variant["special_cities_annual_change"]
                if row.code in CITY_FACTORS
                else variant["ordinary_population_annual_change"],
                elapsed,
            ),
            pupils=grow(row.pupils, variant["pupils_annual_change"], elapsed),
        )
        for row in national_rows
        if row.code != code
    ]


def modeled_receipts(row, other_denominators, pool, employment_tax_pool=None):
    if not pool.is_finite() or pool < 0 or row.population < 0 or row.pupils < 0:
        raise ValueError("Invalid shared-tax inputs")
    d = tuple(a + b for a, b in zip(other_denominators, national_denominators([row]), strict=True))
    shares = components(row, d)
    result = {
        "share_main_pct": shares["main_pct"],
        "share_employment_pct": shares["employment_pct"],
        "shared_main_czk": shares["main_pct"] * pool / 100,
        "employment_czk": None,
        "education_component_czk": shares["pupils"] * pool / 100,
    }
    if employment_tax_pool is not None and shares["employment_pct"] is not None:
        result["employment_czk"] = shares["employment_pct"] * employment_tax_pool * D("0.015") / 100
    return result


def school_cost_cases(annual, pupils, cfg):
    stress = cfg["school_cost_sensitivity"]
    for row in annual:
        if (row["national_variant"], row["registration_variant"]) != ("stable", "prompt"):
            continue
        school_key = (row["pupil_input_year"], row["attendance_variant"])
        own = pupils.get((row["scenario_id"], *school_key))
        reference = pupils.get((cfg["reference_scenario"], *school_key))
        if own is None or reference is None:
            continue
        child_fields = (
            "local_eligible_resident_kindergarten_assumed",
            "local_eligible_resident_primary_assumed",
        )
        increase = sum(float(own[k]) - float(reference[k]) for k in child_fields)
        for headroom, cost, savings in product(
            stress["operational_headroom_place_equivalents"],
            stress["marginal_real_czk_per_enrolled_child"],
            stress["savings_share_on_lower_enrolment"],
        ):
            operating = (max(0, increase) + min(0, increase) * savings) * cost
            yield {
                "scenario_id": row["scenario_id"],
                "year": row["year"],
                "attendance_variant": row["attendance_variant"],
                "eligible_resident_enrolment_change_unweighted_place_equivalents": increase,
                "hypothetical_operational_headroom_places": headroom,
                "conditional_required_places_above_hypothetical_headroom": max(
                    0, increase - headroom
                ),
                "marginal_cost_real_czk_per_child": cost,
                "savings_fraction_if_enrolment_declines": savings,
                "incremental_education_rud_real_czk": row["incremental_education_rud_real_czk"],
                "conditional_variable_operating_expenditure_real_czk": operating,
                "conditional_net_before_unpriced_classroom_and_staff_thresholds_real_czk": (
                    float(row["incremental_education_rud_real_czk"]) - operating
                ),
                "verified_operational_headroom": None,
                "fixed_operating_cost_change": None,
                "threshold_operating_or_capital_cost": None,
            }
