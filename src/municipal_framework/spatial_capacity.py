"""Shared components extracted from spatial capacity."""

from collections import defaultdict
from math import floor, fsum

import numpy as np
from shapely import STRtree, union_all

from municipal_framework.housing_model import fraction
from municipal_framework.spatial_layers import polygon_layer


def density_context(buildings, focus, central):
    """Fixed 200 m grid. Cells describe existing stock and are not development parcels."""
    output = []
    for code, values in buildings.items():
        cells = defaultdict(list)
        for r in values:
            point = r["point"]
            if point is not None and r["residential_type"] is not None:
                zone = (
                    ("central" if r["part"] == central else "outer")
                    if code == focus
                    else "municipal"
                )
                cells[zone, floor(point.x / 200), floor(point.y / 200)].append(r)
        by_type = defaultdict(list)
        for (zone, _, _), items in cells.items():
            present = [r for r in items if r["dwelling_count"] is not None]
            if len(items) < 4 or len(present) / len(items) < 0.9:
                continue
            family = sum(r["residential_type"] == "family" for r in present) / len(present)
            label = "family_dominant" if family >= 0.8 else "mixed_or_apartment"
            by_type[zone, label].append(sum(r["dwelling_count"] for r in present) / 4)
        for (zone, label), values in sorted(by_type.items()):
            q = np.quantile(values, [0.25, 0.5, 0.75])
            output.append(
                dict(
                    municipality_code=code,
                    geographic_group=zone,
                    composition=label,
                    cell_count=len(values),
                    q25=float(q[0]),
                    median=float(q[1]),
                    q75=float(q[2]),
                    unit="recorded_dwellings_per_gross_grid_hectare",
                )
            )
    return output


def net_land(geometry, footprint, flood, overlap, shares):
    """Partition area once, including overlap between built footprint and active flood."""
    built = geometry.intersection(footprint).area
    exposed = geometry.intersection(flood).area
    excluded = geometry.intersection(union_all([footprint, flood, overlap])).area
    available = max(0, geometry.area - excluded)
    allocation = {
        f"{category}_ha": available * fraction(share) / 10_000 for category, share in shares.items()
    }
    allocated = fsum(allocation.values())
    if allocated > available / 10_000 + 1e-10:
        raise ValueError("Nonresidential land allocations exceed the screened area")
    return dict(
        mapped_footprint_ha=built / 10_000,
        active_screen_ha=exposed / 10_000,
        overlap_with_previous_sites_ha=geometry.intersection(overlap).area / 10_000,
        union_excluded_ha=excluded / 10_000,
        after_geometric_screen_ha=available / 10_000,
        **allocation,
        net_residential_ha=max(0, available / 10_000 - allocated),
    )


def site_forms(row, config):
    if row.housing_permission != "permitted":
        return ()
    allowed = ("detached", "compact")
    if row.change_type == "transformation":
        allowed += ("transformation",)
    if row.settlement_part_codes == config["central_part"] and row.height_limit_m in (
        "11/15",
        "14/14",
    ):
        allowed += ("apartments", "mixed")
    return allowed


def capacity_inventory(frame, buildings, flood, soil, dependencies, config):
    polygon_layer(frame, "effective plan inventory", "area_id")
    boundary = frame.geometry.union_all().envelope.buffer(15_000)
    if not any(r["point"] is not None and boundary.covers(r["point"]) for r in buildings):
        raise ValueError("RÚIAN and plan coordinates do not overlap")
    footprints = [r["footprint"] for r in buildings if r["footprint"] is not None]
    tree = STRtree(footprints)
    previous = union_all([])
    rows, readiness = [], {}
    for row in frame.sort_values("area_id").itertuples(index=False):
        geometry = row.geometry
        info = dependencies["areas"][row.area_id]
        dependency_ids = [
            x["dependency_id"] for x in info["planning_prerequisites"].get("dependencies", [])
        ]
        unknown_clearance = any(
            dependencies["dependencies"][i]["verified_fulfilment"] != "verified"
            for i in dependency_ids
        )
        forms = site_forms(row, config)
        overlap = previous.intersection(geometry)
        if forms:
            previous = previous.union(geometry)
        footprint = union_all([footprints[i] for i in tree.query(geometry, predicate="intersects")])
        group = (
            "transformation"
            if row.change_type == "transformation"
            else (
                "central" if row.settlement_part_codes == config["central_part"] else "settlements"
            )
        )
        reference_form = (
            "transformation"
            if group == "transformation"
            else ("mixed" if "mixed" in forms else "detached")
        )
        readiness[row.area_id] = {
            **info,
            "dependency_ids": dependency_ids,
            "status": (
                "unresolved_material_dependencies" if unknown_clearance else "conditional_potential"
            )
            if forms
            else "conditional_farm_dwelling_only",
            "approved_undelivered_dwellings": None,
            "under_construction_dwellings": None,
            "verified_committed_delivery": None,
            "market_readiness": "unknown",
            "finance_readiness": "unknown",
        }
        for level, settings in config["site_levels"].items():
            quantities = net_land(geometry, footprint, flood, overlap, settings["land"])
            ready = readiness[row.area_id]
            for form in forms or ("farm_dwelling_unmodeled",):
                density = settings["density"].get(form)
                rows.append(
                    dict(
                        area_id=row.area_id,
                        planning_area_id=row.plan_area_id,
                        plan_change_id=row.plan_change_id,
                        plan_identifier=row.plan_identifier,
                        plan_effective_date=row.plan_effective_date,
                        plan_source_url=row.plan_source_url,
                        settlement=row.settlement_parts,
                        settlement_part_code=row.settlement_part_codes,
                        cadastral_codes=row.cadastral_codes,
                        designation=row.housing_permission,
                        change_type=row.change_type,
                        portfolio_group=group,
                        level=level,
                        form=form,
                        selected_form=form == reference_form,
                        gross_ha=geometry.area / 10000,
                        **quantities,
                        net_density_dw_per_ha=density,
                        conditional_capacity=(
                            floor(quantities["net_residential_ha"] * density)
                            if density is not None
                            else None
                        ),
                        owner_status=row.municipal_ownership_status,
                        parcel_count=row.parcel_count,
                        parcel_coverage_pct=row.parcel_coverage_pct,
                        active_source_status=row.active_status,
                        heis_q100_ha=row.q100_ha,
                        heis_q100_status=row.q100_status,
                        povis_q100_ha=row.povis_q100_ha,
                        povis_q100_status=row.povis_q100_status,
                        q20_ha=row.q20_ha,
                        hazard_mapped_pct=row.hazard_mapped_pct,
                        soil_classes_i_ii_ha=float(soil[row.area_id]["class_i_ii_ha"]),
                        soil_unknown_ha=float(soil[row.area_id]["soil_class_unknown_ha"]),
                        height_limit_m=row.height_limit_m,
                        runoff_condition=row.runoff_condition,
                        plan_conditions=row.plan_text_reference,
                        dependency_ids=";".join(dependency_ids),
                        readiness=ready["status"],
                        verified_committed_delivery=None,
                        occupied_parcel_ha=None,
                        permit_status="unknown",
                        construction_schedule="unknown",
                        current_land_use="mapped footprints; rest requires site survey",
                    )
                )
    return rows, readiness


def capacity_credit(capacity, weights):
    if len(weights) != 3 or fsum(fraction(v) for v in weights) > 1:
        raise ValueError("Delivery fractions must partition a site's conditional capacity")
    return [capacity * p for p in weights]


def portfolio_supply(config, sites):
    """Independent portfolios. Each stable site contributes one form within a portfolio."""
    rows = []
    for name, portfolio in config["portfolios"].items():
        for site in sites:
            if site["portfolio_group"] not in portfolio["groups"] or not site["selected_form"]:
                continue
            level = "high" if name == "E" else "reference"
            if site["level"] != level:
                continue
            dependent = site["readiness"] == "unresolved_material_dependencies"
            weights = portfolio["dependent" if dependent else "ordinary"]
            for (first, last), credit in zip(
                config["periods"],
                capacity_credit(site["conditional_capacity"], weights),
                strict=True,
            ):
                rows.append(
                    dict(
                        portfolio=name,
                        area_id=site["area_id"],
                        settlement_part_code=site["settlement_part_code"],
                        form=site["form"],
                        first_year=first,
                        last_year=last,
                        conditional_site_capacity=site["conditional_capacity"],
                        conditional_delivery=credit,
                        verified_committed_delivery=None,
                        dependency_ids=site["dependency_ids"],
                        material_prerequisite_unverified=dependent,
                        capacity_level=level,
                        timing_status="exploratory_clearance_and_take_up",
                    )
                )
    return rows
