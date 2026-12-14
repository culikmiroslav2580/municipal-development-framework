"""Withheld reconstruction scores and final-vintage chronological backtests."""

import csv
import io
import zipfile
from collections import defaultdict
from math import fsum, sqrt
from statistics import median

from municipal_framework.cohort_calibration import (
    BANDS,
    annual_shape,
    exposures,
    fertility,
    mortality,
    mortality_proxy,
    observed_pair,
)
from municipal_framework.cohort_model import DIRECTIONS, Schedule, trajectory
from municipal_framework.cohort_reconstruction import (
    FIVE,
    POLICY,
    adjusted_shape,
    aggregate,
    donor_sets,
    group,
    reconstruct,
    scaled_children,
)
from municipal_framework.cz import projection_inputs
from municipal_framework.projection import AGE_BANDS, CELLS, SEXES, census_shape


def metrics(truth, estimate):
    errors = [b - a for a, b in zip(truth, estimate, strict=True)]
    mass = fsum(truth)
    absolute = fsum(abs(e) for e in errors)
    return dict(
        observed=mass,
        signed_error=fsum(errors),
        absolute_error=absolute,
        mae=absolute / len(errors),
        rmse=sqrt(fsum(x * x for x in errors) / len(errors)),
        weighted_absolute_error=absolute / mass if mass else None,
        dissimilarity=absolute / (2 * mass) if mass else None,
        cells=len(errors),
    )


def archive_bands(path, codes):
    stems = (
        "vse312",
        "vse313",
        "vse314",
        "vse315",
        "vse316",
        "vse317",
        "vse318",
        "vse319",
        "vse3110",
        "vse3111",
    )
    bounds = (0, 15, 20, 30, 40, 50, 60, 65, 70, 80, 101)
    result = {}
    with zipfile.ZipFile(path) as archive, archive.open("SLDB_OBYVATELSTVO.CSV") as member:
        for r in csv.DictReader(io.TextIOWrapper(member, encoding="cp1250")):
            if r["uzcis"] == "43" and r["uzkod"] in codes:
                result[r["uzkod"]] = {
                    (sex, lo, hi): int(float(r[stem + suffix]))
                    for sex, suffix in (("male", "2"), ("female", "3"))
                    for stem, lo, hi in zip(stems, bounds[:-1], bounds[1:], strict=True)
                }
    return result


def census_margins(stock):
    return {
        (sex, band): int(group(stock, (r.start, r.stop, sex)))
        for sex in SEXES
        for band, r in AGE_BANDS.items()
    }


def age_scores(experiment, code, method, independence, truth, estimate, detail):
    for resolution, groups in (
        ("single_year", {str(a): (a, a + 1, None) for a in range(101)}),
        ("five_year", FIVE),
        ("policy", POLICY),
    ):
        for sex in (*SEXES, "all"):
            rows = []
            for label, definition in groups.items():
                lo, hi, required_sex = definition
                if required_sex and sex != required_sex and sex != "all":
                    continue
                chosen = required_sex or (None if sex == "all" else sex)
                actual = group(truth, (lo, hi, chosen))
                expected = group(estimate, (lo, hi, chosen))
                if detail:
                    yield dict(
                        experiment=experiment,
                        code=code,
                        method=method,
                        reference_independence=independence,
                        resolution=resolution,
                        sex=sex,
                        age_group=label,
                        reconstructed=expected,
                        **metrics([actual], [expected]),
                    )
                rows.append((actual, expected))
            if resolution != "policy":
                # Aggregate both-sex scores preserve the two sex cells before taking errors.
                if sex == "all":
                    rows = [
                        (group(truth, definition, s), group(estimate, definition, s))
                        for definition in groups.values()
                        for s in SEXES
                    ]
                yield dict(
                    experiment=experiment,
                    code=code,
                    method=method,
                    reference_independence=independence,
                    resolution=resolution,
                    sex=sex,
                    age_group="all_cells",
                    reconstructed=fsum(x[1] for x in rows),
                    **metrics(*zip(*rows, strict=True)),
                )


def summarize_scores(records):
    series = defaultdict(list)
    for r in records:
        if r["age_group"] == "all_cells":
            series[
                r["experiment"], r["method"], r["reference_independence"], r["resolution"], r["sex"]
            ].append(r)
    for (experiment, method, independence, resolution, sex), rr in sorted(series.items()):
        observed = fsum(r["observed"] for r in rr)
        error = fsum(r["absolute_error"] for r in rr)
        n = len(rr)
        cells = sum(r["cells"] for r in rr)
        yield dict(
            experiment=experiment,
            method=method,
            reference_independence=independence,
            resolution=resolution,
            sex=sex,
            geographic_units=n,
            absolute_error=error,
            signed_error=fsum(r["signed_error"] for r in rr),
            mae=error / cells,
            rmse=sqrt(fsum(r["rmse"] ** 2 * r["cells"] for r in rr) / cells),
            population_weighted_absolute_error=error / observed,
            municipality_equal_weight_absolute_error=fsum(r["weighted_absolute_error"] for r in rr)
            / n,
            median_dissimilarity=median(r["dissimilarity"] for r in rr),
        )


def reconstruction_scores(config, paths, annual, census, panel, selected_orps):
    minimum = config["minimum_donor_cohort"]
    portion = config["birthdays_after_census"]
    held = config["opening_year"]
    codes = projection_inputs.municipalities(paths)
    holdouts = config.get("census_holdouts", {})
    archives = archive_bands(paths["sldb2011_obyvatelstvo"], holdouts)
    for code, source in holdouts.items():
        if (code, held) not in panel:
            continue
        observed = census["43", code]
        earlier = projection_inputs.census2011(paths[source], panel[code, held]["municipality"])
        if any(
            group(earlier, (lo, hi, sex)) != value
            for (sex, lo, hi), value in archives[code].items()
        ):
            raise ValueError(f"2011 municipal tabulations differ for {code}")
        donors = donor_sets(codes[code], census)["regional_blind"]
        then = aggregate([{k: annual[c, 2010, *k] for k in CELLS} for c in donors])
        later = aggregate([{k: annual[c, 2020, *k] for k in CELLS} for c in donors])
        variants = {
            "reference_shape": later,
            "unadjusted_shift": census_shape(earlier, later, 10, 0),
            "cohort_change_adjusted": adjusted_shape(
                earlier, then, later, 10, 0, minimum, scaled_children(earlier, later, 10)
            ),
        }
        for name, shape in variants.items():
            estimated = reconstruct(census_margins(observed), shape, later)
            yield from age_scores(
                "municipality_census_2021",
                code,
                name,
                "blind_prior_date",
                observed,
                estimated,
                True,
            )
    orp_current = {}
    for level, code in census:
        if level == "65":
            stock = {k: annual.get((code, held, *k)) for k in CELLS}
            if None not in stock.values():
                orp_current[code] = stock
    for code, truth in orp_current.items():
        original = census["65", code]
        donors = donor_sets(code, census)
        for label in ("regional_blind", "national_outside_region"):
            using = [d for d in donors[label] if d in orp_current]
            then = aggregate([census["65", d] for d in using])
            later = aggregate([orp_current[d] for d in using])
            variants = {
                "reference_shape": later,
                "unadjusted_shift": census_shape(original, later, 4, round(portion * 100)),
                "cohort_change_adjusted": adjusted_shape(
                    original, then, later, 4, portion, minimum, scaled_children(original, later, 4)
                ),
            }
            for name, shape in variants.items():
                estimated = reconstruct(census_margins(truth), shape, later)
                yield from age_scores(
                    "orp_forward_2025",
                    code,
                    f"{name}/{label}",
                    "blind_same_end_date_donors",
                    truth,
                    estimated,
                    code in selected_orps,
                )


def eligible_backtest_years(origin):
    return tuple(range(origin - 5, origin))


def retrospective(code, orp, config, panel, broad, annual, vital, life, data, fallback):
    for origin in config["backtest_origins"]:
        years = eligible_backtest_years(origin)
        stock = annual_shape(code, origin, orp, broad, annual)
        panel_window = [panel.get((code, year), {}) for year in years]
        named = config["fertility_reference"]
        period = f"{years[0]}-{years[-1]}"
        if (
            stock is None
            or any(r.get("population") is None for r in panel_window)
            or (orp, period, "male", 0) not in life
        ):
            continue
        experience = exposures(code, years, orp, broad, annual)
        fy, _ = fertility(
            code,
            years,
            experience,
            vital,
            panel,
            named,
            config["local_fertility_prior_expected_events"],
        )
        proxy = mortality_proxy(life, vital, orp, period, years)
        qx, _ = mortality(
            code,
            years,
            experience,
            vital,
            panel,
            proxy,
            config["local_mortality_prior_expected_events"],
        )
        female = fsum(
            vital["CZ", y, "live_births_by_child_sex", "female", "total"][0] for y in years
        )
        births = fsum(
            vital["CZ", y, "live_births_by_child_sex", s, "total"][0] for s in SEXES for y in years
        )
        flows = {k: [0.0] * len(BANDS) for k in DIRECTIONS}
        profiles_ok = True
        for i, indicator in enumerate(("5403", "5404")):
            for j, band in enumerate(BANDS):
                vals = [observed_pair(data, code, y, band, "combined")[i] for y in years]
                if None in vals:
                    vals = [fallback.get((code, y, band, indicator)) for y in years]
                if None in vals:
                    profiles_ok = False
                    break
                flows[DIRECTIONS[i]][j] = fsum(vals) / len(years)
        if not profiles_ok:
            continue
        # The pre-origin combined gross events are kept as an unsplit bucket for backtesting.
        # This internal placement is never exported as observed domestic migration.
        donor = {k: annual[orp, origin, *k] for k in CELLS}
        schedule = Schedule(fy, qx, female / births, flows, donor)
        initial = fsum(stock.values())
        trend = (initial - float(panel[code, years[0]]["population"])) / 5
        observed_history = {}
        for indicator in ("births", "deaths", "immigration", "emigration"):
            values = [r.get(indicator) for r in panel_window]
            if None not in values:
                observed_history[indicator] = fsum(values) / len(values)
        if len(observed_history) != 4:
            continue
        natural = observed_history["births"] - observed_history["deaths"]
        net = observed_history["immigration"] - observed_history["emigration"]
        horizon = max(config["backtest_horizons"])
        end = min(config["opening_year"], origin + horizon)
        for year, close, stats in trajectory(stock, schedule, range(origin + 1, end + 1)):
            lag = year - origin
            if lag not in config["backtest_horizons"]:
                continue
            official = panel.get((code, year), {})
            broken = any(
                panel.get((code, y), {}).get(k)
                for y in range(origin + 1, year + 1)
                for k in ("census_break", "territorial_break")
            )
            bridges = [
                data.get((code, y, "total", "combined_mos"), {}).get("opening_bridge")
                for y in range(origin + 1, year + 1)
            ]
            known_bridge = fsum(float(v) for v in bridges) if all(bridges) else None
            exposure_shocks = any(
                y in (2020, 2021, 2022, 2024) for y in range(origin + 1, year + 1)
            )
            predictions = {
                "population": (
                    official.get("population"),
                    {
                        "cohort": stats["closing_population"],
                        "last_stock": initial,
                        "linear_trend": initial + lag * trend,
                        "mean_natural_and_net": initial + lag * (natural + net),
                    },
                ),
                "births": (
                    official.get("births"),
                    {"cohort": stats["births"], "historical_mean": observed_history["births"]},
                ),
                "deaths": (
                    official.get("deaths"),
                    {"cohort": stats["deaths"], "historical_mean": observed_history["deaths"]},
                ),
                "net_migration": (
                    official["immigration"] - official["emigration"]
                    if official.get("immigration") is not None
                    and official.get("emigration") is not None
                    else None,
                    {"cohort": stats["net_migration"], "historical_mean": net},
                ),
            }
            for band, ages in AGE_BANDS.items():
                public = [broad.get((code, year, sex, band)) for sex in SEXES]
                predictions[band] = (
                    sum(public) if None not in public else None,
                    {
                        "cohort": group(close, (ages.start, ages.stop, None)),
                        "last_stock": group(stock, (ages.start, ages.stop, None)),
                    },
                )
            for indicator, (observed, methods) in predictions.items():
                for model, value in methods.items():
                    yield dict(
                        municipality_code=code,
                        origin=origin,
                        target_year=year,
                        horizon=lag,
                        calibration_start=years[0],
                        calibration_end=years[-1],
                        model=model,
                        indicator=indicator,
                        observed=observed,
                        modelled=value,
                        error=value - float(observed)
                        if observed is not None and not broken
                        else None,
                        raw_difference_at_break=value - float(observed)
                        if observed is not None and broken
                        else None,
                        documented_opening_bridge=known_bridge
                        if indicator == "population"
                        else None,
                        census_or_territorial_bridge=broken,
                        exceptional_window=exposure_shocks,
                        vintage="retrospective_final_vintage",
                    )
