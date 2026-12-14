"""Shared components extracted from cohort projection."""

from dataclasses import asdict
from math import fsum, isfinite
from pathlib import Path

from municipal_framework import cohort_calibration as calibration
from municipal_framework.cohort_model import (
    trajectory,
)
from municipal_framework.cohort_reconstruction import (
    FIVE,
    POLICY,
    adjusted_shape,
    aggregate,
    births_shape,
    donor_sets,
    group,
    reconstruct,
    scaled_children,
)
from municipal_framework.cohort_scenarios import scenario, sensitivity, threshold_rows
from municipal_framework.cohort_validation import (
    reconstruction_scores,
    retrospective,
    summarize_scores,
)
from municipal_framework.cz import projection_inputs
from municipal_framework.projection import AGE_BANDS, CELLS, SEXES, census_shape

WINDOWS = ((2001, 2010), (2011, 2019), (2016, 2025), (2021, 2025), (2022, 2025))

TABLES = (
    "projection_opening_groups",
    "projection_population_groups",
    "projection_annual_components",
    "projection_reconstruction_validation",
    "projection_reconstruction_summary",
    "projection_backtests",
    "projection_sensitivity",
    "population_stabilization_thresholds",
    "projection_migration_windows",
)


def opening(code, config, data, qx, optional_rows=None):
    year = config["opening_year"]
    orp = data["registry"][code]
    broad, annual = data["broad"], data["annual"]
    margins = {(s, b): broad.get((code, year, s, b)) for s in SEXES for b in AGE_BANDS}
    current = {k: annual.get((orp, year, *k)) for k in CELLS}
    if None in (*margins.values(), *current.values()):
        return {}, "unavailable", {}
    if sum(margins.values()) != data["panel"][code, year]["population"]:
        raise ValueError(f"{code}: public opening stock does not reconcile with MOS")
    current_method = "current_orp_reference"
    variants = {current_method: reconstruct(margins, current, current)}
    local = data["census"].get(("43", code))
    selected = current_method
    notes = {current_method: {"reference_contains_target": True, "donor_codes": [orp]}}
    if local is not None and ("65", orp) in data["census"]:
        choices = donor_sets(orp, data["census"])
        sexes = calibration.birth_sexes(data["vital"], [code], range(year - 4, year + 1))
        moves = data["moves"]
        net = {}
        for y in range(year - 4, year + 1):
            values = calibration.observed_pair(moves, code, y, "0_14", "combined")
            if None not in values:
                net[code, y] = values[0] - values[1]
        post, status = births_shape(
            code,
            scaled_children(local, current, 4),
            data["panel"],
            sexes,
            current,
            qx,
            year,
            migration=net,
        )
        portion = config["birthdays_after_census"]
        for label, places in choices.items():
            donors = [
                d for d in places if all(annual.get((d, year, *k)) is not None for k in CELLS)
            ]
            if not donors:
                continue
            before = aggregate([data["census"]["65", d] for d in donors])
            after = aggregate([{k: annual[d, year, *k] for k in CELLS} for d in donors])
            shape = adjusted_shape(
                local, before, after, 4, portion, config["minimum_donor_cohort"], post
            )
            key = f"cohort_change_adjusted/{label}"
            variants[key] = reconstruct(margins, shape, current)
            notes[key] = {
                "reference_contains_target": False,
                "donor_codes": donors,
                "child_method": status,
                "child_migration_years": [y for _, y in net],
                "observed_birth_sex_years": [
                    y
                    for y in range(year - 4, year + 1)
                    if all((code, y, s) in sexes for s in SEXES)
                ],
            }
            if label == "regional_blind":
                selected = key
        variants["historical_unadjusted"] = reconstruct(
            margins, census_shape(local, current, 4, round(portion * 100)), current
        )
        notes["historical_unadjusted"] = {
            "reference_contains_target": True,
            "status": "superseded_historical_benchmark",
        }
    if optional_rows:
        provided = projection_inputs.fine_points(optional_rows, code, year, margins)
        if provided is not None:
            selected = "observed_detail"
            variants[selected] = provided
            notes[selected] = {
                "source_ids": sorted(
                    {r["source_id"] for r in optional_rows if r["municipality_code"] == code}
                )
            }
    return variants, selected, notes


def enhanced_schedules(rows, code, opening_year):
    """Replace published transferred profiles only with a complete comparable schedule."""
    for category, expected in (
        ("fertility", {("female", a) for a in range(15, 50)}),
        ("mortality", set(CELLS)),
    ):
        supplied = {}
        sources = set()
        for row in rows:
            if row["municipality_code"] != code or row["component"] != category:
                continue
            age = int(row["age"].removesuffix("+"))
            key = row["sex"], age
            value = float(row["value"])
            if (
                not row["source_id"]
                or row["residence_concept"] != "annual_balance"
                or int(row["territorial_vintage"]) != opening_year
                or not int(row["start_year"]) <= int(row["end_year"]) <= opening_year
                or key not in expected
                or key in supplied
                or not isfinite(value)
                or value < 0
                or (category == "mortality" and value > 1)
                or row["unit"]
                != (
                    "births_per_woman_year"
                    if category == "fertility"
                    else "annual_death_probability"
                )
            ):
                raise ValueError(f"Invalid enhanced {category} for {code}")
            supplied[key] = value
            sources.add((row["source_id"], row["start_year"], row["end_year"]))
        if supplied:
            if set(supplied) != expected or len(sources) != 1:
                raise ValueError(f"Enhanced {category} requires one consistent full schedule")
            values = (
                {a: v for (_, a), v in supplied.items()} if category == "fertility" else supplied
            )
            yield category, values, sorted(sources)


def calibrate(code, orp, config, data, qx, enhanced, variants, selected):
    recent = config["recent_natural_years"]
    pre = config["pre_pandemic_years"]
    experience = calibration.exposures(code, (*pre, *recent), orp, data["broad"], data["annual"])
    reference = config["fertility_reference"]
    vital, panel = data["vital"], data["panel"]
    fs, qs, meta = {}, {}, {}
    alternatives = {"historical": pre, "recent": recent}
    for key, years in alternatives.items():
        f, fmeta = calibration.fertility(
            code,
            years,
            experience,
            vital,
            panel,
            reference,
            config["local_fertility_prior_expected_events"],
        )
        fs[key] = f
        q, qmeta = calibration.mortality(
            code,
            years,
            experience,
            vital,
            panel,
            qx[key],
            config["local_mortality_prior_expected_events"],
        )
        qs[key] = q
        meta[key] = {"fertility": fmeta, "mortality": qmeta}
    if selected.startswith("cohort_change_adjusted"):
        corrections = {}
        for start in range(15, 50, 5):
            band = (start, start + 5, "female")
            before = group(variants["current_orp_reference"], band)
            after = group(variants[selected], band)
            corrections.update(
                dict.fromkeys(range(start, start + 5), after / before if before else 1)
            )
        perturbed = {
            y: {
                k: v * corrections.get(k[1], 1) if k[0] == "female" else v for k, v in stock.items()
            }
            for y, stock in experience.items()
        }
        fs["exposure_reconstruction"], exposure_meta = calibration.fertility(
            code,
            recent,
            perturbed,
            vital,
            panel,
            reference,
            config["local_fertility_prior_expected_events"],
        )
        meta["historic_exposure_sensitivity"] = {
            **exposure_meta,
            "basis": "2025 within-band shape ratios transferred as an exposure perturbation",
        }
    fs["adverse"] = {a: min(fs["recent"][a], fs["historical"][a]) for a in fs["recent"]}
    fs["higher"] = {a: max(fs["recent"][a], fs["historical"][a]) for a in fs["recent"]}
    qs["national"] = calibration.national_mortality(vital, recent, qs["recent"])
    qs["improved"] = {
        k: min(qs["recent"][k], qs["historical"][k], qs["national"][k]) for k in CELLS
    }
    for category, values, sources in enhanced_schedules(enhanced, code, config["opening_year"]):
        (fs if category == "fertility" else qs)["recent"] = values
        meta["recent"][category] = {"status": "optional_observed_profile", "sources": sources}
    share = calibration.birth_sexes(vital, [code], recent)
    local_pairs = [(share.get((code, y, "female")), share.get((code, y, "male"))) for y in recent]
    if any(None in values for values in local_pairs):
        local_pairs = [(share[y, "female"], share[y, "male"]) for y in recent]
        meta["birth_sex_reference"] = "CZ"
    else:
        meta["birth_sex_reference"] = code
    females = fsum(a for a, _ in local_pairs)
    return fs, qs, females / fsum(a + b for a, b in local_pairs), meta


def stock_rows(code, variant, year, stock, status):
    for resolution, groups in (("five_year", FIVE), ("policy", POLICY)):
        for name, definition in groups.items():
            for sex in (*SEXES, "all") if definition[2] is None else (definition[2],):
                yield dict(
                    municipality_code=code,
                    scenario_or_method=variant,
                    reference_date=f"{year}-12-31",
                    resolution=resolution,
                    age_group=name,
                    sex=sex,
                    population=group(stock, definition, None if sex == "all" else sex),
                    unit="people",
                    status=status,
                )


def migration_windows(code, data):
    for start, stop in WINDOWS:
        for scope in ("combined", "domestic", "international_remainder", "combined_mos"):
            for band in ("total", *AGE_BANDS):
                vals = [
                    calibration.observed_pair(data, code, y, band, scope)
                    for y in range(start, stop + 1)
                ]
                complete = [p for p in vals if None not in p]
                arrivals, departures = (
                    map(fsum, zip(*complete, strict=True))
                    if len(complete) == len(vals)
                    else (None, None)
                )
                exposures = [
                    data.get((code, y, band, scope), {}).get("exposure_people_years")
                    for y in range(start, stop + 1)
                ]
                measured_exposure = fsum(float(v) for v in exposures) if all(exposures) else None
                yield dict(
                    municipality_code=code,
                    start_year=start,
                    end_year=stop,
                    scope=scope,
                    age_group=band,
                    observed_years=len(complete),
                    expected_years=len(vals),
                    arrivals=arrivals,
                    departures=departures,
                    net=arrivals - departures if arrivals is not None else None,
                    status="complete" if arrivals is not None else "incomplete",
                    accounting_residual=None,
                    exposure_people_years=measured_exposure,
                    net_per_1000=(arrivals - departures) * 1000 / measured_exposure
                    if measured_exposure and arrivals is not None
                    else None,
                )
        residual = [
            data.get((code, y, "total", "combined_mos"), {}).get("population_transition_residual")
            for y in range(start, stop + 1)
        ]
        known = [r for r in residual if r]
        yield dict(
            municipality_code=code,
            start_year=start,
            end_year=stop,
            scope="accounting_residual",
            age_group="total",
            observed_years=len(known),
            expected_years=len(residual),
            arrivals=None,
            departures=None,
            net=None,
            status="complete" if len(known) == len(residual) else "incomplete",
            accounting_residual=fsum(float(r) for r in known)
            if len(known) == len(residual)
            else None,
            exposure_people_years=None,
            net_per_1000=None,
        )


def build(config, data, optional_rows=None, optional_rates=()):
    tables = {name: [] for name in TABLES}
    coverage, parameters = {}, {}
    codes, year, horizon = config["municipalities"], config["opening_year"], config["end_year"]
    for code in codes:
        orp = data["registry"][code]
        panel, vital, life = data["panel"], data["vital"], data["life"]
        record = {"orp": orp, "municipality": panel.get((code, year), {}).get("municipality")}
        coverage[code] = record
        try:
            qx = {
                "historical": calibration.mortality_proxy(
                    life,
                    vital,
                    orp,
                    config["pre_pandemic_life_table"],
                    config["pre_pandemic_years"],
                ),
                "recent": calibration.mortality_proxy(
                    life, vital, orp, config["recent_life_table"], config["recent_natural_years"]
                ),
            }
        except KeyError:
            record["status"] = "missing_public_survival_profile"
            continue
        variants, selected, details = opening(code, config, data, qx["recent"], optional_rows)
        if not variants:
            record["status"] = "missing_public_opening_margins_or_reference_profile"
            continue
        record.update(opening_methods=details, selected_method=selected, status="inputs_available")
        for label, estimate in variants.items():
            status = "observed" if label == "observed_detail" else "reconstructed"
            tables["projection_opening_groups"].extend(
                stock_rows(code, label, year, estimate, status)
            )
        donor_codes = [c for c in codes if c != code]
        try:
            move, flow_meta = calibration.profile_migration(
                data["moves"],
                code,
                donor_codes,
                config["pre_pandemic_years"],
                config["recent_migration_years"],
                config,
                data["fallback"],
            )
        except ValueError as exc:
            record["status"] = "insufficient_public_flow_coverage"
            record["reason"] = str(exc)
            move = None
        tables["projection_migration_windows"].extend(migration_windows(code, data["moves"]))
        tables["projection_backtests"].extend(
            retrospective(
                code,
                orp,
                config,
                panel,
                data["broad"],
                data["annual"],
                vital,
                life,
                data["moves"],
                data["fallback"],
            )
        )
        if move is None:
            continue
        fs, qs, ratio, meta = calibrate(
            code, orp, config, data, qx, optional_rates, variants, selected
        )
        fs["transferred"] = calibration.fertility_reference(
            vital,
            meta["recent"]["fertility"].get("reference", config["fertility_reference"]),
            config["recent_natural_years"],
        )
        if fs["transferred"] is None:
            fs["transferred"] = calibration.fertility_reference(
                vital, "CZ", config["recent_natural_years"]
            )
        qs["transferred"] = qx["recent"]
        stock = variants[selected]
        public_orp_shape = {k: data["annual"][orp, year, *k] for k in CELLS}
        params = fs, qs, ratio, move, public_orp_shape
        parameters[code] = {"calibration": meta, "migration_coverage": flow_meta, "scenarios": {}}
        for label, options in config["scenarios"].items():
            schedule = scenario(options, stock, params, config)
            if schedule is None:
                parameters[code]["scenarios"][label] = {"status": "outside_tested_parameter_range"}
                continue
            parameters[code]["scenarios"][label] = schedule_record(schedule)
            for y, close, outcomes in trajectory(stock, schedule, range(year + 1, horizon + 1)):
                tables["projection_population_groups"].extend(
                    stock_rows(code, label, y, close, "conditional_scenario")
                )
                tables["projection_annual_components"].append(
                    dict(
                        municipality_code=code,
                        scenario=label,
                        reference_date=f"{y}-12-31",
                        baseline_method=selected,
                        **outcomes,
                        accounting_adjustment=0,
                        unit="people_or_events",
                        status="conditional_scenario",
                    )
                )
        base = scenario(config["scenarios"]["B"], stock, params, config)
        specifications = []
        for spec in config.get("domestic_destination_contrasts", {}).get(code, []):
            if "regional_flag" in spec:
                spec = {
                    **spec,
                    "codes": [
                        r["code"]
                        for r in calibration.rows(Path(config["regional_membership_path"]))
                        if r[spec["regional_flag"]].lower() == "true" and r["code"] != code
                    ],
                }
            specifications.append(spec)
        destinations = (
            calibration.destination_departure_contrasts(
                code, specifications, config["recent_migration_years"]
            )
            if specifications
            else {}
        )
        parameters[code]["domestic_destination_departure_adjustments"] = destinations
        tables["projection_sensitivity"].extend(
            sensitivity(code, stock, variants, base, fs, qs, move, config, destinations)
        )
        if code == config["focus"]:
            tables["population_stabilization_thresholds"].extend(
                threshold_rows(code, stock, base, fs, qs, config, panel)
            )
    checks = list(
        reconstruction_scores(
            config,
            data["paths"],
            data["annual"],
            data["census"],
            data["panel"],
            {r["orp"] for r in coverage.values()},
        )
    )
    tables["projection_reconstruction_validation"] = [
        row
        for row in checks
        if row["experiment"] == "municipality_census_2021"
        or row["code"] in {r["orp"] for r in coverage.values()}
    ]
    tables["projection_reconstruction_summary"] = list(summarize_scores(checks))
    return tables, parameters, coverage


def schedule_record(schedule):
    contents = asdict(schedule)
    for name in ("mortality", "arrival_shape"):
        contents[name] = {f"{s}:{a}": v for (s, a), v in contents[name].items()}
    return contents
