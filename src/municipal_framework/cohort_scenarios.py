"""Conditional cases, stabilization targets and sensitivity contrasts."""

from dataclasses import replace
from math import fsum

from municipal_framework import cohort_calibration as calibration
from municipal_framework.cohort_model import (
    DIRECTIONS,
    Schedule,
    annual_step,
    solve_arrivals,
    trajectory,
    with_arrivals,
)
from municipal_framework.cohort_reconstruction import POLICY, group
from municipal_framework.projection import AGE_BANDS


def scenario(case, stock, params, config):
    fs, qs, ratio, moves, shape = params
    natural = case["natural"]
    life_key = "historical" if natural == "historical" else "recent"
    flows = moves["recent" if case["migration"] == "stabilized" else case["migration"]]
    multipliers = case.get("flow_multipliers", {})
    if multipliers.keys() - flows.keys():
        raise ValueError("Unknown migration flow multiplier")
    flows = {k: [value * multipliers.get(k, 1) for value in v] for k, v in flows.items()}
    life_key = case.get("mortality", life_key)
    standard = Schedule(fs[natural], qs[life_key], ratio, flows, shape)
    standard = calibration.profiled(
        standard,
        case["profile"],
        config["migration_profile_tilt"],
        tilt_band=case["profile"] == "family",
    )
    if case["migration"] == "stabilized":
        years = range(config["opening_year"] + 1, config["end_year"] + 1)
        stabilized = threshold_schedule(
            stock,
            standard,
            years,
            POLICY["total"],
            fsum(stock.values()),
            config["stabilization"]["upper_arrivals_multiple"],
        )
        if stabilized is None:
            return None
        return stabilized[0]
    return standard


def arrival_band_shares(schedule):
    slots = schedule.flows["domestic_arrivals"]
    denom = fsum(slots)
    if denom:
        return [v / denom for v in slots]
    return [
        group(schedule.arrival_shape, (a.start, a.stop, None))
        / fsum(schedule.arrival_shape.values())
        for a in AGE_BANDS.values()
    ]


def threshold_schedule(stock, schedule, years, definition, target, upper_multiple):
    shares = arrival_band_shares(schedule)
    upper = fsum(schedule.flows["domestic_arrivals"]) * upper_multiple
    if not upper:
        return None

    def outcome(value):
        adjusted = with_arrivals(schedule, value, shares)
        for _, final, _ in trajectory(stock, adjusted, years):
            pass
        return group(final, definition)

    value = solve_arrivals(outcome, target, upper)
    return (with_arrivals(schedule, value, shares), value, upper) if value is not None else None


def threshold_rows(code, stock, base, fs, qs, config, panel):
    year = config["opening_year"]
    years = range(year + 1, config["end_year"] + 1)
    definitions = {"initial_total": (POLICY["total"], fsum(stock.values()))}
    definitions.update(
        {key: (POLICY[key], group(stock, POLICY[key])) for key in config["stabilization"]["groups"]}
    )
    definitions.update(
        {
            f"stock_{y}": (POLICY["total"], float(panel[code, y]["population"]))
            for y in config["stabilization"]["historical_stock_years"]
            if panel.get((code, y), {}).get("population") is not None
        }
    )
    multiplier = config["stabilization"]["upper_arrivals_multiple"]
    historical = [
        panel[code, y]["immigration"] - panel[code, y]["emigration"]
        for y in config["pre_pandemic_years"]
    ]
    historic_net = fsum(historical) / len(historical)
    cases = {
        "reference": base,
        "lower_fertility": replace(base, fertility=fs["adverse"]),
        "improved_survival": replace(base, mortality=qs["improved"]),
    }
    for profile in config["stabilization"]["moving_profiles"]:
        if profile != "reference":
            cases[profile] = calibration.profiled(
                base, profile, config["migration_profile_tilt"], tilt_band=True
            )
    for variant, schedule in cases.items():
        for label, (definition, target) in definitions.items():
            solved = threshold_schedule(stock, schedule, years, definition, target, multiplier)
            upper = fsum(schedule.flows["domestic_arrivals"]) * multiplier
            if solved is None:
                yield threshold_row(
                    code,
                    label,
                    "endpoint",
                    variant,
                    years[-1],
                    target,
                    upper,
                    None,
                    None,
                    historic_net,
                )
                continue
            applied, _, _ = solved
            cumulative = 0.0
            for y, current, events in trajectory(stock, applied, years):
                cumulative += events["net_migration"]
                yield threshold_row(
                    code,
                    label,
                    "endpoint",
                    variant,
                    y,
                    target,
                    upper,
                    events,
                    (group(current, definition), cumulative, current),
                    historic_net,
                )
    balance = stock
    cumulative = 0.0
    for y in years:
        target = definitions["initial_total"][1]
        solved = threshold_schedule(balance, base, (y,), POLICY["total"], target, multiplier)
        upper = fsum(base.flows["domestic_arrivals"]) * multiplier
        if solved is None:
            yield threshold_row(
                code,
                "initial_total",
                "annual",
                "reference",
                y,
                target,
                upper,
                None,
                None,
                historic_net,
            )
            break
        balance, events = annual_step(balance, solved[0])
        cumulative += events["net_migration"]
        yield threshold_row(
            code,
            "initial_total",
            "annual",
            "reference",
            y,
            target,
            upper,
            events,
            (fsum(balance.values()), cumulative, balance),
            historic_net,
        )


def threshold_row(code, label, timing, variant, year, target, upper, events, result, historical):
    return dict(
        municipality_code=code,
        target=label,
        timing=timing,
        assumption_variant=variant,
        year=year,
        target_population=target,
        upper_tested_domestic_arrivals=upper,
        status="solved" if result else "outside_tested_range",
        target_group_size=result[0] if result else None,
        cumulative_net_migration=result[1] if result else None,
        working_age=group(result[2], POLICY["working_age_15_64"]) if result else None,
        aged_65_plus=group(result[2], POLICY["age_65_plus"]) if result else None,
        historical_mean_net=historical,
        improvement_over_historical=events["net_migration"] - historical if events else None,
        **{
            k: events[k] if events else None
            for k in (*DIRECTIONS, "net_migration", "births", "deaths")
        },
    )


def sensitivity(code, stock, variants, base, fs, qs, moves, config, destinations):
    latest = config["end_year"]
    origin = config["opening_year"]
    years = range(origin + 1, latest + 1)
    reference = {y: s for y, s, _ in trajectory(stock, base, years)}
    cases = {
        f"opening/{k}": (s, base, "reference_selection" if "/" in k else "opening_reconstruction")
        for k, s in variants.items()
        if k != "historical_unadjusted" and s != stock
    }
    for key in ("historical", "higher", "adverse"):
        cases[f"fertility/{key}"] = (stock, replace(base, fertility=fs[key]), "fertility")
    if "exposure_reconstruction" in fs:
        cases["fertility/historical_exposure_perturbation"] = (
            stock,
            replace(base, fertility=fs["exposure_reconstruction"]),
            "fertility_exposure",
        )
    for key in ("historical", "improved", "national"):
        cases[f"mortality/{key}"] = (stock, replace(base, mortality=qs[key]), "mortality")
    for scope, alternative in (
        ("domestic", "upper_domestic"),
        ("domestic", "adverse"),
        ("international", "international_shock"),
        ("international", "adverse"),
    ):
        subset = {key: value for key, value in moves[alternative].items() if key.startswith(scope)}
        changed = replace(base, flows={**base.flows, **subset})
        if alternative == "international_shock":
            cases["international/2022_style_one_year_pulse"] = (
                stock,
                lambda y, shock=changed: shock if y == origin + 1 else base,
                scope,
            )
        else:
            cases[f"{scope}/{alternative}"] = (stock, changed, scope)
    for destination, adjustments in destinations.items():
        exits = [
            max(0, current + change)
            for current, change in zip(base.flows["domestic_departures"], adjustments, strict=True)
        ]
        changed = replace(base, flows={**base.flows, "domestic_departures": exits})
        cases[f"domestic/{destination}_departure_contrast"] = (stock, changed, "domestic")
    for name in ("family", "young_adult", "working_age", "older_age"):
        shape = calibration.profiled(base, name, config["migration_profile_tilt"], tilt_band=True)
        cases[f"profile/{name}"] = (stock, shape, "age_sex_profile")
    cases["specification/transferred_reference"] = (
        stock,
        replace(base, fertility=fs["transferred"], mortality=qs["transferred"]),
        "model_specification",
    )
    cases["combined/adverse"] = (
        stock,
        replace(base, fertility=fs["adverse"], flows=moves["adverse"]),
        "combined",
    )
    cases["combined/upper"] = (
        stock,
        replace(
            base, fertility=fs["higher"], mortality=qs["improved"], flows=moves["upper_domestic"]
        ),
        "combined",
    )
    for key, (initial, schedule, dimension) in cases.items():
        for year, close, _ in trajectory(initial, schedule, years):
            if year not in {origin + 5, origin + 10, latest}:
                continue
            for name, definition in POLICY.items():
                ref = group(reference[year], definition)
                alternate = group(close, definition)
                yield dict(
                    municipality_code=code,
                    year=year,
                    assumption=key,
                    dimension=dimension,
                    age_group=name,
                    reference_population=ref,
                    alternate_population=alternate,
                    difference=alternate - ref,
                    unit="people",
                )
