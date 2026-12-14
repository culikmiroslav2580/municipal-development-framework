"""Shared components extracted from fiscal appraisal."""

import itertools
from math import ceil


def discounted(flows, rate):
    if rate <= -1:
        raise ValueError("Invalid discount rate")
    return sum(value / (1 + rate) ** year for year, value in enumerate(flows))


def land_area(area, length, width, location):
    road = length * width
    if location not in {"none", "within_site", "separate_municipal"} or road < 0:
        raise ValueError("Invalid road land assumption")
    if (location == "none" and road != 0) or (location == "within_site" and road >= area):
        raise ValueError("Road area does not fit the assumed land treatment")
    return area - road if location == "within_site" else area, (
        road if location == "separate_municipal" else 0
    )


def annual_cash_flows(variant, horizon, price, people, margin, additionality, maintenance, cfg):
    saleable, separate = land_area(
        cfg["plot_area"], variant["road_m"], variant["road_width_m"], variant["road_land"]
    )
    receipt_year = variant["first_receipts_year"]
    occupancy_year = variant["occupancy_year"]
    registered_year = occupancy_year + cfg["registration_lag_years"]
    if not 0 <= additionality <= 1 or not 0 < receipt_year <= occupancy_year:
        raise ValueError("Invalid timing or additionality")
    # The unserviced sale is a real foregone receipt. Any separate road land is an
    # economic opportunity cost, distinguished from the cash flow.
    incremental_registered = (
        variant["new_plots"] * people * additionality * cfg["registration_share"]
    )
    for year in range(horizon + 1):
        sale = saleable * price["serviced"] if year == receipt_year else 0
        reference_sale = cfg["plot_area"] * price["unserviced"] if year == 0 else 0
        residents = incremental_registered if year >= registered_year else 0
        recurring = residents * margin
        maintaining = maintenance if year >= occupancy_year else 0
        opportunity_cost = separate * price["unserviced"] if year == 0 else 0
        yield {
            "year_from_decision": year,
            "sale_receipt": sale,
            "foregone_reference_sale_receipt": reference_sale,
            "separate_land_opportunity_cost": opportunity_cost,
            "incremental_registered_residents": residents,
            "incremental_recurring_net_receipt": recurring,
            "assumed_maintenance_expenditure": maintaining,
            "cash_flow_before_unpriced_costs": sale - reference_sale + recurring - maintaining,
            "appraisal_flow_before_unpriced_costs": (
                sale - reference_sale + recurring - maintaining - opportunity_cost
            ),
        }


def summarize(rows, variant, rate, price):
    flows = [r["appraisal_flow_before_unpriced_costs"] for r in rows]
    cash = [r["cash_flow_before_unpriced_costs"] for r in rows]
    sale = [r["sale_receipt"] for r in rows]
    premium = price["serviced"] - price["unserviced"]
    before_cost = discounted(flows, rate)
    return {
        "real_discount_rate": rate,
        "max_initial_total_unpriced_servicing_cost_czk": max(0, before_cost),
        "npv_before_unpriced_costs_czk": before_cost,
        "undiscounted_before_unpriced_costs_czk": sum(flows),
        "peak_incremental_financing_before_unpriced_costs_czk": max(
            0, -min(itertools.accumulate(cash))
        ),
        "observed_servicing_cost": None,
        "assumed_sale_price_premium_czk_m2": premium,
        "price_break_even_without_unpriced_costs_czk_m2": (
            price["serviced"] - before_cost / (discounted(sale, rate) / price["serviced"])
            if any(sale)
            else None
        ),
        "road_cost_ceiling_if_all_other_unpriced_costs_zero": (
            max(0, before_cost) * variant["sharing_plots"] / variant["new_plots"]
            if variant["road_m"] and before_cost >= 0
            else None
        ),
    }


def conditional_break_even(variant, horizon, price, people, margin, maintenance, cfg, rate):
    """Infer threshold quantities per CZK of additional upfront expenditure."""
    at_zero = list(annual_cash_flows(variant, horizon, price, people, margin, 0, maintenance, cfg))
    at_full = list(annual_cash_flows(variant, horizon, price, people, margin, 1, maintenance, cfg))
    zero = discounted([r["appraisal_flow_before_unpriced_costs"] for r in at_zero], rate)
    full = discounted([r["appraisal_flow_before_unpriced_costs"] for r in at_full], rate)
    effect = full - zero
    return {
        "zero_additionality_npv_before_unpriced_costs_czk": zero,
        "max_pv_revenue_increment_from_additionality_czk": effect,
        "additionality_for_each_extra_million_upfront_cost": 1e6 / effect if effect > 0 else None,
        "minimum_additionality_if_no_other_upfront_cost": max(0, -zero / effect)
        if effect > 0
        else None,
        "resident_equivalent_years_per_continuous_registered_resident": sum(
            1 / (1 + rate) ** r["year_from_decision"]
            for r in at_full
            if r["incremental_registered_residents"] > 0
        ),
        "current_net_municipal_marginal_receipt_czk": margin,
    }


def diagnostic_thresholds(
    variant, horizon, price, people, margin, addition, maintenance, cfg, rate
):
    """Compare explicit cost and delay stresses with the illustrative baseline."""
    if variant["sharing_plots"] < variant["new_plots"]:
        raise ValueError("Cost-sharing count cannot be below the site's plots")
    whole_cost = cfg["illustrative_shared_works_czk"]
    fraction = variant["new_plots"] / variant["sharing_plots"]
    allocated = whole_cost * fraction
    paths = [
        list(annual_cash_flows(variant, horizon, price, people, margin, share, maintenance, cfg))
        for share in (0, 1, addition)
    ]
    pv = [
        discounted([r["appraisal_flow_before_unpriced_costs"] for r in rows], rate)
        for rows in paths
    ]
    incremental_effect = pv[1] - pv[0]
    per_resident = incremental_effect / (variant["new_plots"] * people * cfg["registration_share"])
    required = max(0, allocated - pv[0])
    sale_pv = discounted([r["sale_receipt"] for r in paths[-1]], rate)
    affordable_delays = []
    for lag in range(cfg["maximum_delay_test_years"] + 1):
        changed = {
            **variant,
            "first_receipts_year": variant["first_receipts_year"] + lag,
            "occupancy_year": variant["occupancy_year"] + lag,
        }
        flows = annual_cash_flows(
            changed, horizon, price, people, margin, addition, maintenance, cfg
        )
        outturn = discounted([r["appraisal_flow_before_unpriced_costs"] for r in flows], rate)
        if outturn >= allocated:
            affordable_delays.append(lag)
    return {
        "hypothetical_shared_works_cost_czk": whole_cost,
        "hypothetical_works_cost_assigned_to_site_czk": allocated,
        "conditional_npv_after_hypothetical_works_before_other_unpriced_costs_czk": pv[-1]
        - allocated,
        "required_additionality_for_hypothetical_works": (
            required / incremental_effect if incremental_effect > 0 else None
        ),
        "continuous_registered_residents_required_for_hypothetical_works": (
            required / per_resident if per_resident > 0 else None
        ),
        "dwelling_equivalents_required_at_tested_additionality": (
            required / (per_resident * people * addition * cfg["registration_share"])
            if per_resident > 0 and addition > 0
            else None
        ),
        "minimum_plots_sharing_hypothetical_cost": (
            max(variant["new_plots"], ceil(whole_cost * variant["new_plots"] / pv[-1]))
            if pv[-1] > 0
            else None
        ),
        "maximum_extra_delivery_years_within_test": max(affordable_delays, default=None),
        "required_premium_for_hypothetical_works_czk_per_m2": (
            price["serviced"]
            - price["unserviced"]
            + (allocated - pv[-1]) / (sale_pv / price["serviced"])
            if sale_pv > 0
            else None
        ),
    }
