"""Shared components extracted from fiscal linkage."""

import csv
from collections import defaultdict


def read_csv(path):
    with path.open(newline="") as file:
        return list(csv.DictReader(file))


def write_csv(path, rows):
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def unique_index(rows, key):
    result = {}
    for row in rows:
        index = key(row)
        if index in result:
            raise ValueError(f"Duplicate upstream record: {index}")
        result[index] = row
    return result


def shift_capacity(records, strategy, cfg):
    result = defaultdict(list)
    for row in records:
        units = float(row["annual_delivery"])
        if units < 0:
            raise ValueError("Negative delivery capacity")
        if not units:
            continue
        dependencies = set(row["dependency_ids"].split(";")) - {""}
        year = int(row["year"])
        gated = row["readiness"] == "unresolved_material_dependencies"
        if strategy == "non_delivery" and gated:
            continue
        if strategy == "delayed_unresolved" and gated:
            year += cfg["delay_years"]["unresolved"]
        if strategy == "extended_infrastructure" and dependencies.intersection(
            cfg["infrastructure_dependencies"]
        ):
            year += cfg["delay_years"]["infrastructure"]
        elif strategy == "extended_infrastructure" and gated:
            year += cfg["delay_years"]["unresolved"]
        if year > cfg["extended_delivery_end"]:
            raise ValueError("Extend reporting horizon to retain delayed capacity")
        result[year].append((row, units))
    return result


def delivery_years(requirements, capacity, cfg, population):
    """Supply serves existing backlog proportionally across eligible annual site capacity."""
    cumulative_demand = cumulative_delivery = 0.0
    for year in range(cfg["opening_year"] + 1, cfg["extended_delivery_end"] + 1):
        need = requirements.get(year)
        if year <= cfg["strategic_end"] and need is None:
            raise ValueError(f"Missing strategic housing requirement for {year}")
        if need is not None:
            if need < 0:
                raise ValueError("Negative construction requirement")
            cumulative_demand += need
        offered = capacity.get(year, [])
        envelope = sum(units for _, units in offered)
        served = min(max(cumulative_demand - cumulative_delivery, 0), envelope)
        cumulative_delivery += served
        net_residents = population.get(year)
        gross_equivalents = served * cfg["occupants_per_dwelling"]
        yield {
            "year": year,
            "gross_new_dwelling_requirement": need,
            "capacity_envelope": envelope,
            "demand_constrained_delivery": served,
            "envelope_unused_this_year": envelope - served,
            "cumulative_delivery": cumulative_delivery,
            "unmet_modeled_requirement": cumulative_demand - cumulative_delivery,
            "gross_new_connection_person_equivalents": gross_equivalents,
            "net_municipal_resident_change_from_opening": net_residents,
            "gross_connection_potable_m3_day": gross_equivalents * cfg["potable_m3_per_person_day"],
            "gross_connection_sanitary_m3_day": (
                gross_equivalents * cfg["sanitary_m3_per_person_day"]
            ),
            "net_municipal_organic_kg_bod5_day_change": (
                None
                if net_residents is None
                else net_residents * cfg["organic_kg_bod5_per_person_day"]
            ),
            "net_municipal_sanitary_m3_day_change": (
                None if net_residents is None else net_residents * cfg["sanitary_m3_per_person_day"]
            ),
            "organic_kg_bod5_day_on_new_connections": (
                gross_equivalents * cfg["organic_kg_bod5_per_person_day"]
            ),
            "verified_current_headroom": None,
            "verified_committed_delivery": None,
            "headroom_case_D_site_program": "non_delivery",
            "requirement_coverage": (
                "strategic_horizon" if need is not None else "pre_2041_backlog_only"
            ),
            "site_dependencies": "|".join(
                sorted(
                    {dep for row, _ in offered for dep in row["dependency_ids"].split(";") if dep}
                )
            ),
        }


def infrastructure_cases(rows, cfg):
    """Report hypothetical break-even headroom at the branch and municipal system."""
    accumulated = defaultdict(float)
    for row in rows:
        key = (row["scenario_id"], row["timing"])
        accumulated[key] += row["gross_new_connection_person_equivalents"]
        connected_people = accumulated[key]
        local_hydraulic = connected_people * cfg["sanitary_m3_per_person_day"]
        municipal_hydraulic = row["net_municipal_sanitary_m3_day_change"]
        municipal_organic = row["net_municipal_organic_kg_bod5_day_change"]
        for case in ("A", "B", "C", "D"):
            if case == "D" and row["timing"] == "reference":
                continue
            if case != "D" and row["timing"] != "reference":
                continue
            yield {
                "scenario_id": row["scenario_id"],
                "timing": row["timing"],
                "year": row["year"],
                "headroom_case": case,
                "gross_program_local_headroom_needed_m3_day": local_hydraulic,
                "gross_program_potable_headroom_needed_m3_day": (
                    connected_people * cfg["potable_m3_per_person_day"]
                ),
                "net_municipal_change_m3_day": municipal_hydraulic,
                "net_municipal_change_kg_bod5_day": municipal_organic,
                "local_expansion_if_assumed_no_spare_m3_day": (
                    local_hydraulic if case in {"B", "C"} else None
                ),
                "municipal_expansion_if_assumed_no_spare_m3_day": (
                    max(0, municipal_hydraulic)
                    if case == "C" and municipal_hydraulic is not None
                    else None
                ),
                "municipal_expansion_if_assumed_no_spare_kg_bod5_day": (
                    max(0, municipal_organic)
                    if case == "C" and municipal_organic is not None
                    else None
                ),
                "verified_branch_headroom_m3_day": None,
                "verified_treatment_hydraulic_headroom_m3_day": None,
                "verified_treatment_organic_headroom_kg_bod5_day": None,
                "verified_pumping_headroom_m3_day": None,
                "verified_headroom_reserved_for_other_sites_m3_day": None,
                "development_costs": None,
            }


def eligible_pupils(children, initial, rates, weights, official_total):
    """Hold the initially unexplained weighted component constant as an assumption."""
    count = {k: children[k] * rates[k] for k in rates}
    residual = official_total - sum(initial[k] * rates[k] * weights[k] for k in rates)
    if residual < 0:
        raise ValueError("Assumed resident school attendance exceeds the legal anchor")
    return count, residual, residual + sum(count[k] * weights[k] for k in rates)
