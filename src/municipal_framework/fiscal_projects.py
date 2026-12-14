"""Shared components extracted from fiscal projects."""

from itertools import accumulate, product

from municipal_framework.fiscal_appraisal import discounted


def occupancy_schedule(delivery, demographic_advantage, years, additionality, share, cfg):
    """Apply additionality only to eligible delivered units, with a demographic ceiling."""
    if not 0 <= additionality <= 1 or not 0 <= share <= 1:
        raise ValueError("Additionality and attribution shares must be within [0, 1]")
    retained = 0.0
    for year in years:
        previous = year - cfg["occupancy_lag_years"]
        completed = delivery[previous] if previous in delivery else 0
        new = completed * share * cfg["occupancy_share"] * cfg["occupancy_per_completed_dwelling"]
        candidate = (
            retained * cfg["annual_retention_of_incremental_residents"] + new * additionality
        )
        limit = demographic_advantage.get(year)
        retained = min(candidate, max(0, limit)) if limit is not None else candidate
        yield year, retained


def project_cash_flows(rows, demographic_advantage, rates, cfg, alternative, additionality):
    years = range(cfg["investment_year"], cfg["investment_year"] + max(cfg["horizons"]) + 1)
    share = alternative["delivery_share_attributable_to_intervention"]
    delivery = {int(r["year"]): float(r["demand_constrained_delivery"]) for r in rows}
    occupied = (
        None
        if share is None
        else dict(
            occupancy_schedule(delivery, demographic_advantage, years, additionality, share, cfg)
        )
    )
    for year in years:
        missing = occupied is None
        registered = (
            None
            if missing
            else occupied.get(year - cfg["registration_lag_years"], 0) * cfg["registration_share"]
        )
        rud = None if missing else registered * rates[min(year, max(rates))]
        waste_fee = (
            None
            if missing
            else registered * cfg["waste_liable_share"] * cfg["waste_fee_czk_per_liability"]
        )
        waste_cost = (
            None
            if missing
            else occupied[year] * cfg["waste_marginal_cost_czk_per_additional_resident"]
        )
        other = (
            None
            if missing
            else occupied[year] * cfg["other_marginal_receipts_less_cost_czk_per_resident"]
        )
        yield {
            "year": year,
            "physically_delivered_program_dwellings": delivery.get(year),
            "additional_residents_relative_to_counterfactual": None if missing else occupied[year],
            "additional_registered_residents_with_lag": registered,
            "incremental_rud_population_component_czk": rud,
            "incremental_waste_fee_czk": waste_fee,
            "incremental_waste_operating_cost_czk": waste_cost,
            "other_assumed_marginal_net_operating_effect_czk": other,
            "incremental_operating_balance_before_other_unpriced_items_czk": (
                None if missing else rud + waste_fee - waste_cost + other
            ),
            "project_infrastructure_actual_czk": None,
            "project_renewal_actual_czk": None,
            "project_loan_proceeds_czk": None,
            "project_principal_repayments_czk": None,
            "project_interest_czk": None,
            "municipal_liquidity_available_czk": None,
            "evidence_status": "exploratory_public_data_parameters",
        }


def break_even(rows, year, horizon, rate, municipal_share):
    amount = [
        r["incremental_operating_balance_before_other_unpriced_items_czk"]
        for r in rows
        if r["year"] <= year + horizon
    ]
    gross_pv = None if None in amount else discounted(amount, rate)
    return {
        "elapsed_years": horizon,
        "operating_benefit_pv_czk": gross_pv,
        "maximum_upfront_municipal_contribution_before_unpriced_costs_czk": (
            None if gross_pv is None else max(0, gross_pv)
        ),
        "total_infrastructure_cost_ceiling_before_unpriced_costs_czk": (
            None if gross_pv is None or not municipal_share else max(0, gross_pv) / municipal_share
        ),
        "whole_project_npv_czk": None,
        "opening_uncommitted_financing_czk": None,
    }


def first_sustained_nonnegative(flows):
    balance = list(accumulate(flows))
    if not balance or balance[0] >= 0:
        return None
    latest_negative = max((i for i, x in enumerate(balance) if x < 0), default=-1)
    return latest_negative + 1 if latest_negative + 1 < len(balance) else None


def financing_test(benefits, capex, maintenance, interest, discount, assumption):
    """Report unlevered appraisal and borrowing sensitivity using the same real basis."""
    principal = capex * assumption["loan_share"]
    term = assumption["loan_years"]
    if min(capex, maintenance, interest, discount) < 0 or term <= 0:
        raise ValueError("Invalid financing assumptions")
    unlevered, levered, principal_paid, interest_paid = [], [], [], []
    for elapsed, benefit in enumerate(benefits):
        annual_works = (
            capex * assumption["renewal_share_of_initial_capex"]
            if elapsed == assumption["renewal_after_years"]
            else 0
        )
        upkeep = maintenance if elapsed >= assumption["maintenance_start_after_years"] else 0
        project = benefit - upkeep - annual_works - (capex if elapsed == 0 else 0)
        repayment = principal / term if 0 < elapsed <= term else 0
        charge = (principal - repayment * (elapsed - 1)) * interest if repayment else 0
        financing = principal if elapsed == 0 else -repayment - charge
        unlevered.append(project)
        levered.append(project + financing)
        principal_paid.append(repayment)
        interest_paid.append(charge)
    pv_flows = [flow / (1 + discount) ** year for year, flow in enumerate(unlevered)]
    return {
        "project_npv_unlevered_real_czk": discounted(unlevered, discount),
        "project_undiscounted_balance_real_czk": sum(unlevered),
        "simple_sustained_payback_year": first_sustained_nonnegative(unlevered),
        "discounted_sustained_payback_year": first_sustained_nonnegative(pv_flows),
        "hypothetical_loan_proceeds_czk": principal,
        "principal_repaid_within_horizon_czk": sum(principal_paid),
        "interest_paid_within_horizon_real_czk": sum(interest_paid),
        "maximum_annual_liquidity_topup_with_financing_czk": max(0, -min(levered)),
        "maximum_cumulative_liquidity_topup_with_financing_czk": max(0, -min(accumulate(levered))),
        "verified_uncommitted_municipal_resources_czk": None,
    }


def rental_threshold(capex, horizon, vacancy, delay, annual_cost_fraction, residual_fraction, rate):
    """Unlevered rent threshold per dwelling equivalent, with zero causal migration credit."""
    if not 0 <= vacancy < 1 or horizon < delay or delay < 1 or capex <= 0:
        raise ValueError("Invalid municipal rental sensitivity inputs")
    recurring = capex * annual_cost_fraction
    cash_flows = [-capex] + [
        (capex * residual_fraction if elapsed == horizon else 0)
        - (recurring if elapsed >= delay else 0)
        for elapsed in range(1, horizon + 1)
    ]
    exposure = sum((1 - vacancy) * 12 / (1 + rate) ** y for y in range(delay, horizon + 1))
    return max(0, -discounted(cash_flows, rate)) / exposure


def municipal_rental_cases(cfg):
    stress = cfg["municipal_rental_sensitivity"]
    capex = stress["unit_investment_czk"]
    rate = cfg["real_discount_rate"]
    for horizon, occupancy, delay, operating, residual in product(
        cfg["horizons"],
        stress["occupancy_shares"],
        stress["occupancy_delay_years"],
        stress["annual_maintenance_admin_fraction_of_capex"],
        stress["residual_value_fraction_of_initial_capex"],
    ):
        yield {
            "alternative": "E",
            "horizon": horizon,
            "unit_initial_cost_stress_czk": capex,
            "assumed_occupancy_share": occupancy,
            "completion_delay_years": delay,
            "annual_maintenance_and_administration_fraction": operating,
            "terminal_residual_value_fraction": residual,
            "required_monthly_real_rent_before_unpriced_refurbishment_czk": (
                rental_threshold(capex, horizon, 1 - occupancy, delay, operating, residual, rate)
            ),
            "observed_project_capex": None,
            "observed_rent": None,
            "combined_financing_effect": None,
            "attributed_population_increment": 0,
        }
