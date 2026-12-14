"""Shared components extracted from projection."""

import csv
from math import isclose, sqrt
from pathlib import Path

from municipal_framework.cz import projection_inputs as inputs
from municipal_framework.cz.demographic_sources import AGES, BANDS
from municipal_framework.demographic_baseline import allocate_integer, shifted_weights

SEXES = inputs.SEXES

CELLS = tuple((sex, age) for sex in SEXES for age in AGES)

AGE_BANDS = {k: v for k, v in BANDS.items() if k != "total"}


def within_margins(margins, shape):
    result = {}
    for sex in SEXES:
        for band, ages in AGE_BANDS.items():
            block = allocate_integer(margins[sex, band], {a: shape[sex, a] for a in ages})
            result.update({(sex, age): value for age, value in block.items()})
    return result


def census_shape(history, donor, elapsed, later_fraction):
    """Shift earlier cohorts; use the donor only for post-census birth ages."""
    if elapsed == 4 and later_fraction == 77:
        return {
            (sex, age): value
            for sex in SEXES
            for age, value in shifted_weights(
                {a: history[sex, a] for a in AGES}, {a: donor[sex, a] for a in AGES}
            ).items()
        }
    output = dict.fromkeys(CELLS, 0)
    for sex in SEXES:
        earlier = sum(history[sex, a] for a in range(10))
        reference = sum(donor[sex, a] for a in range(elapsed, elapsed + 10))
        for age in range(elapsed):
            output[sex, age] = earlier * donor[sex, age] * 100
        output[sex, elapsed] = earlier * donor[sex, elapsed] * later_fraction
        for age in AGES:
            output[sex, min(100, age + elapsed)] += (
                (100 - later_fraction) * reference * history[sex, age]
            )
            output[sex, min(100, age + elapsed + 1)] += (
                later_fraction * reference * history[sex, age]
            )
    return output


def metrics(code, method, observed, predicted, groups):
    for sex in (*SEXES, "all"):
        for label, ages in groups.items():
            cells = [(s, a) for s, a in CELLS if (sex == "all" or s == sex) and a in ages]
            actual = sum(observed[k] for k in cells)
            error = sum(predicted[k] - observed[k] for k in cells)
            absolute = sum(abs(predicted[k] - observed[k]) for k in cells)
            yield dict(
                municipality_code=code,
                method=method,
                evaluation="conditional_census_holdout",
                sex=sex,
                age_group=label,
                observed_people=actual,
                signed_people_error=error,
                absolute_cell_error=absolute,
                weighted_absolute_error=round(absolute / actual, 8) if actual else None,
                cells_compared=len(cells),
            )


def transition(stock, fertility, mortality, migration_rate, immigrant_shape, female_birth_share):
    """Apply survival, age cohorts, birth, and two directional flows with accounting."""
    closing = dict.fromkeys(CELLS, 0.0)
    births = sum(stock["female", a] * f for a, f in fertility.items())
    deaths = 0.0
    for (sex, age), value in stock.items():
        deceased = value * mortality[sex, age]
        deaths += deceased
        closing[sex, min(100, age + 1)] += value - deceased
    for sex, share in (("male", 1 - female_birth_share), ("female", female_birth_share)):
        surviving_newborns = share * births * sqrt(1 - mortality[sex, 0])
        closing[sex, 0] += surviving_newborns
        deaths += share * births - surviving_newborns
    incoming = outgoing = 0.0
    for band, ages in AGE_BANDS.items():
        cells = [(s, a) for s, a in CELLS if a in ages]
        in_rate, out_rate = migration_rate[band]
        exposure = sum(stock[k] for k in cells)
        weight = sum(immigrant_shape[k] for k in cells)
        for k in cells:
            arrivals = exposure * in_rate * immigrant_shape[k] / weight
            departures = closing[k] * out_rate
            incoming += arrivals
            outgoing += departures
            closing[k] += arrivals - departures
    if not isclose(
        sum(stock.values()) + births - deaths + incoming - outgoing,
        sum(closing.values()),
        abs_tol=1e-8,
        rel_tol=0,
    ):
        raise ValueError("Projection components do not reconcile")
    return closing, (births, deaths, incoming, outgoing)


def migration_rates(code, years, moves, broad):
    result = {}
    for band in AGE_BANDS:
        denominators = [broad.get((code, year, sex, band)) for year in years for sex in SEXES]
        if None in denominators:
            raise ValueError(f"Missing measured exposure for {code} {band}")
        exposure = sum(denominators)
        rates = []
        for direction in ("5403", "5404"):
            values = [moves.get((code, y, band, direction)) for y in years]
            if None in values:
                raise ValueError(f"Missing public migration observation for {code} {band}")
            if not exposure:
                if sum(values):
                    raise ValueError(f"Moves without population exposure for {code} {band}")
                rates.append(0.0)  # Zero observed moves on an empty band.
            else:
                rates.append(sum(values) / exposure)
        if rates[1] > 1:
            raise ValueError(f"Departure probability exceeds one for {code} {band}")
        result[band] = tuple(rates)
    return result


def fertility_sex_share(first, last, fertility_path):
    counts = dict.fromkeys(SEXES, 0.0)
    with Path(fertility_path).open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            if (
                row["geography"] == "CZ"
                and row["indicator"] == "live_births_by_child_sex"
                and first <= int(row["start_year"]) <= last
                and row["value"]
            ):
                counts[row["sex"]] += float(row["value"])
    if min(counts.values()) <= 0:
        raise ValueError("Public sex ratio at birth is unavailable")
    return counts["female"] / sum(counts.values())


def backtest(
    code, origins, horizons, panel, earlier, broad, orp, life, moves, target_orp, fertility_path
):
    """Retrospective fixed-origin evaluation against published annual total stocks."""
    for origin in origins:
        window = range(origin - 5, origin)
        period = f"{window[0]}-{window[-1]}"
        donor = {key: orp[target_orp, origin, *key] for key in CELLS}
        margins = {(s, b): broad[code, origin, s, b] for s in SEXES for b in AGE_BANDS}
        stock = within_margins(margins, census_shape(earlier, donor, origin - 2011, 77))
        fertility = inputs.reference_fertility(Path(fertility_path), window[0], window[-1])
        share = fertility_sex_share(window[0], window[-1], fertility_path)
        mortality = {k: life[target_orp, period, *k] for k in CELLS}
        flows = migration_rates(code, window, moves, broad)
        initial = sum(stock.values())
        trend = (initial - float(panel[code, origin - 5]["population"])) / 5
        for offset in range(1, max(horizons) + 1):
            stock, _ = transition(stock, fertility, mortality, flows, donor, share)
            if offset not in horizons:
                continue
            end = origin + offset
            actual = panel[code, end]["population"]
            broken = any(
                panel[code, y]["census_break"] or panel[code, y]["territorial_break"]
                for y in range(origin + 1, end + 1)
            )
            for method, predicted in (
                ("public_cohort", sum(stock.values())),
                ("last_stock", initial),
                ("five_year_trend", initial + trend * offset),
            ):
                yield dict(
                    municipality_code=code,
                    origin=origin,
                    target_year=end,
                    comparison=method,
                    observed_total=actual,
                    modelled_total=round(predicted, 6),
                    signed_error=round(predicted - float(actual), 6)
                    if actual is not None and not broken
                    else None,
                    status="crosses_population_break"
                    if broken
                    else "unavailable_target"
                    if actual is None
                    else "retrospective_final_vintage",
                )
