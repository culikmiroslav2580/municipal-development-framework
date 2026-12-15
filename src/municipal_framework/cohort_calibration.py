"""Calibrate public schedules and scope explicit demographic assumptions."""

import csv
from collections import defaultdict
from functools import cache
from math import exp, fsum
from pathlib import Path
from statistics import median

from municipal_framework.cohort_model import BAND_CELLS, DIRECTIONS, Schedule, profile_weights
from municipal_framework.projection import AGE_BANDS, CELLS, SEXES, within_margins

FERTILITY = Path("exports/fertility_inputs.csv")
MORTALITY = Path("exports/mortality_inputs.csv")
MIGRATION = Path("exports/migration_calibration.csv")
PAIRS = Path("exports/phase5_migration_pairs.csv")
BANDS = tuple(AGE_BANDS)
MATERNAL = ("under_20", "20_24", "25_29", "30_34", "35_39", "40_44", "45_plus")
SCOPES = ("domestic", "international_remainder")
PROFILES = {
    "reference": (),
    "young_adult": ((20, 35),),
    "family": ((0, 15), (25, 45)),
    "working_age": ((15, 65),),
    "older_age": ((65, 101),),
}


@cache
def rows(path):
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def index_vital(places):
    samples = {}
    for path in (FERTILITY, MORTALITY):
        for r in rows(path):
            if r["geography"] not in places or not r["value"]:
                continue
            key = tuple(r[k] for k in ("geography", "start_year", "indicator", "sex", "age_group"))
            if key[2] == "live_births_by_child_sex" and key[4] == "all":
                key = (*key[:4], "total")
            samples[key[0], int(key[1]), *key[2:]] = (
                float(r["value"]),
                float(r["exposure_people_years"] or 0),
            )
    return samples


def birth_sexes(samples, places, years):
    result = {}
    for code in (*places, "CZ"):
        for year in years:
            for sex in SEXES:
                value = samples.get((code, year, "live_births_by_child_sex", sex, "total"))
                if value is not None:
                    key = (year, sex) if code == "CZ" else (code, year, sex)
                    result[key] = value[0]
    return result


def annual_shape(code, year, orp, broad, annual):
    margins = {(s, b): broad.get((code, year, s, b)) for s in SEXES for b in BANDS}
    donor = {k: annual.get((orp, year, *k)) for k in CELLS}
    if None in margins.values() or None in donor.values():
        return None
    return within_margins(margins, donor)


def exposures(code, years, orp, broad, annual):
    result = {}
    for year in years:
        opening = annual_shape(code, year - 1, orp, broad, annual)
        closing = annual_shape(code, year, orp, broad, annual)
        if opening is not None and closing is not None:
            result[year] = {k: (opening[k] + closing[k]) / 2 for k in CELLS}
    return result


def fertility_reference(vital, geography, years):
    rate = {}
    for a in range(15, 50, 5):
        values = [
            vital.get((geography, y, "maternal_age_fertility_rate", "female", f"{a}_{a + 4}"))
            for y in years
        ]
        usable = [v for v in values if v and v[1] > 0]
        if len(usable) != len(years):
            return None
        weighted = fsum(x * n for x, n in usable) / fsum(n for _, n in usable) / 1000
        rate.update(dict.fromkeys(range(a, a + 5), weighted))
    return rate


def fertility(code, years, exposure, vital, panel, reference, prior, *, reference_schedule=None):
    area = reference
    schedule = (
        reference_schedule
        if reference_schedule is not None
        else fertility_reference(vital, area, years)
    )
    if schedule is None:
        area = "CZ"
        schedule = fertility_reference(vital, area, years)
    if schedule is None:
        raise ValueError(f"No complete fertility reference for {list(years)}")
    use = [y for y in years if y in exposure and panel.get((code, y), {}).get("births") is not None]
    expected = [
        fsum(exposure[y]["female", a] * schedule[a] for a in range(lo, lo + 5) for y in use)
        for lo in range(15, 50, 5)
    ]
    observed = fsum(panel[code, y]["births"] for y in use)
    scale = (observed + prior) / (fsum(expected) + prior)
    band_scale = []
    for label, exp_count in zip(MATERNAL, expected, strict=True):
        values = [vital.get((code, y, "live_births_by_maternal_age", "female", label)) for y in use]
        # The two open-ended local maternal categories cannot be reconciled to ages 15–49.
        exact_band = label not in ("under_20", "45_plus")
        if values and exact_band and None not in values:
            band_scale.append(
                (fsum(value[0] for value in values) + prior / 7 * scale) / (exp_count + prior / 7)
            )
        else:
            band_scale.append(scale)
    result = {a: value * band_scale[(a - 15) // 5] for a, value in schedule.items()}
    weighted = fsum(exposure[y]["female", a] * result[a] for a in result for y in use)
    if weighted:
        result = {a: v * scale * fsum(expected) / weighted for a, v in result.items()}
    return result, dict(
        reference=area,
        years=list(years),
        exposure_years=use,
        observed_births=observed,
        expected_births=fsum(expected),
        scale=scale,
        band_scales=band_scale,
        status="transferred_and_pooled" if use else "transferred",
    )


def mortality_proxy(life, vital, orp, period, national_years=(2021, 2022, 2023, 2024, 2025)):
    q = {}
    for sex, age in CELLS:
        qx = life[orp, period, sex, age]
        if age >= 100:
            # The last exact-age hazard is a proxy for the complete open group.
            qx = life[orp, period, sex, 99]
        if age == 0 and not qx:
            values = [vital["CZ", y, "central_death_rate", sex, "0"] for y in national_years]
            qx = 1 - exp(
                -fsum(value * n for value, n in values) / fsum(n for _, n in values) / 1000
            )
        q[sex, age] = qx
    return q


def national_mortality(vital, years, fallback):
    result = dict(fallback)
    for sex, age in CELLS:
        values = [vital.get(("CZ", y, "central_death_rate", sex, str(age))) for y in years]
        if None not in values and (denominator := fsum(n for _, n in values)):
            result[sex, age] = 1 - exp(-fsum(v * n for v, n in values) / denominator / 1000)
    return result


def mortality(code, years, exposure, vital, panel, schedule, prior):
    eligible = [
        y for y in years if y in exposure and panel.get((code, y), {}).get("deaths") is not None
    ]
    expected = fsum(exposure[y][k] * schedule[k] for y in eligible for k in CELLS)
    actual = fsum(panel[code, y]["deaths"] for y in eligible)
    overall = (actual + prior) / (expected + prior)
    result, factors = {}, {}
    for band, ages in AGE_BANDS.items():
        local = [vital.get((code, y, "deaths", "total", band)) for y in eligible]
        expected_band = fsum(
            exposure[y][s, a] * schedule[s, a] for y in eligible for s in SEXES for a in ages
        )
        factor = overall
        if local and None not in local:
            factor = (fsum(x[0] for x in local) + prior * overall) / (expected_band + prior)
        factors[band] = factor
        result.update({k: 1 - (1 - schedule[k]) ** factor for k in CELLS if k[1] in ages})
    return result, dict(
        exposure_years=eligible,
        observed_deaths=actual,
        expected_deaths=expected,
        scale_by_band=factors,
        status="transferred_and_pooled" if eligible else "transferred",
    )


def index_migration(codes):
    by_key = {}
    for r in rows(MIGRATION):
        if (
            r["geography"] not in codes
            or r["geographic_level"] != "municipality"
            or r["start_year"] != r["end_year"]
            or r["sex"] != "total"
        ):
            continue
        key = r["geography"], int(r["start_year"]), r["age_group"], r["scope"]
        if key in by_key:
            raise ValueError(f"Duplicate annual migration inputs {key}")
        by_key[key] = r
    return by_key


def observed_pair(data, code, year, band, scope):
    row = data.get((code, year, band, scope), {})
    return tuple(float(row[k]) if row.get(k) else None for k in ("arrivals", "departures"))


def inferred_migration_bands(data, code, years, fallback):
    adjusted = dict(data)
    inferred = []
    for scope in (*SCOPES, "combined"):
        for i, indicator in enumerate(("5403", "5404")):
            canonical = ("arrivals", "departures")[i]
            baseline = [[observed_pair(data, code, y, b, scope)[i] for b in BANDS] for y in years]
            eligible = [r for r in baseline if None not in r]
            weights = [fsum(r[j] for r in eligible) for j in range(len(BANDS))]
            for y, existing in zip(years, baseline, strict=True):
                complete_total = observed_pair(data, code, y, "total", scope)[i]
                if complete_total is None or None not in existing:
                    continue
                missing = [j for j, v in enumerate(existing) if v is None]
                if scope == "combined":
                    for j in missing:
                        estimate = fallback.get((code, y, BANDS[j], indicator))
                        if estimate is not None:
                            existing[j] = estimate
                    missing = [j for j, v in enumerate(existing) if v is None]
                    if not missing:
                        for j, v in enumerate(existing):
                            key = (code, y, BANDS[j], scope)
                            adjusted[key] = {**adjusted.get(key, {}), canonical: str(v)}
                        continue
                remaining = complete_total - fsum(v for v in existing if v is not None)
                if remaining < 0:
                    continue
                mass = fsum(weights[j] for j in missing)
                if not mass and remaining:
                    continue
                for j in missing:
                    val = remaining * weights[j] / mass if mass else 0
                    key = (code, y, BANDS[j], scope)
                    adjusted[key] = {**adjusted.get(key, {}), canonical: str(val)}
                    inferred.append(f"{y}/{scope}/{BANDS[j]}/{canonical}")
    return adjusted, sorted(inferred)


def profile_migration(data, code, donor_codes, historical, recent, config, fallback):
    data, inferred = inferred_migration_bands(data, code, recent, fallback)
    complete = {}
    for scope in SCOPES:
        for i in range(2):
            for band in BANDS:
                vals = [observed_pair(data, code, y, band, scope)[i] for y in recent]
                if None not in vals:
                    complete[scope, i, band] = vals
    keys = [(s, i, b) for s in SCOPES for i in range(2) for b in BANDS]
    modern = {key: median(complete[key]) for key in keys if key in complete}
    used_fallback = set()
    for i in range(2):
        for band in BANDS:
            keys2 = [(scope, i, band) for scope in SCOPES]
            if all(key in modern for key in keys2):
                continue
            donors = [
                observed_pair(data, donor, y, band, scope)[i]
                for scope in SCOPES
                for donor in donor_codes
                for y in recent
            ]
            size = len(donors) // 2
            domestic = fsum(v for v in donors[:size] if v is not None)
            whole = fsum(v for v in donors if v is not None)
            if not whole:
                raise ValueError(f"No usable public donor migration split for {code} {band}")
            known = [observed_pair(data, code, y, band, "combined")[i] for y in recent]
            if None in known:
                known = [fallback.get((code, y, band, ("5403", "5404")[i])) for y in recent]
            if None in known:
                raise ValueError(f"Missing recent public aggregate migration for {code} {band}")
            modern[keys2[0]] = median(known) * domestic / whole
            modern[keys2[1]] = median(known) * (1 - domestic / whole)
            used_fallback.add(f"{band}/{i}")
    alternatives = defaultdict(dict)
    for scope, i, band in keys:
        key = scope, i, band
        first = scope == SCOPES[0]
        base = modern[key]
        total_recent = fsum(modern[s, i, band] for s in SCOPES)
        fraction = base / total_recent if total_recent else None
        combined = [observed_pair(data, code, y, band, "combined")[i] for y in historical]
        if None in combined:
            combined = [fallback.get((code, y, band, ("5403", "5404")[i])) for y in historical]
        if None in combined:
            raise ValueError(f"Missing historical public aggregate migration for {code} {band}")
        if fraction is None:
            peers = [
                fsum(
                    observed_pair(data, p, y, band, s)[i] or 0 for p in donor_codes for y in recent
                )
                for s in SCOPES
            ]
            if not fsum(peers) and fsum(combined):
                raise ValueError(
                    f"No positive reference share for historical moves in {code} {band}"
                )
            fraction = peers[0 if first else 1] / fsum(peers) if fsum(peers) else 0
            used_fallback.add(f"historical/{band}/{i}")
        alternatives["historical"][key] = fsum(combined) / len(combined) * fraction
        alternatives["recent"][key] = base
        alternatives["upper_domestic"][key] = (
            (max if i == 0 else min)(complete.get(key, [base])) if first else base
        )
        stress = observed_pair(data, code, config["outflow_stress_year"], band, scope)[i]
        candidates = [*complete.get(key, [base]), *([stress] if stress is not None else [])]
        alternatives["adverse"][key] = (min if i == 0 else max)(candidates)
        shock = observed_pair(data, code, config["international_inflow_stress_year"], band, scope)[
            i
        ]
        alternatives["international_shock"][key] = (
            shock if not first and shock is not None else base
        )
    flows = {
        name: {
            direction: [v[s, i, b] for b in BANDS]
            for j, s in enumerate(SCOPES)
            for i, direction in enumerate(DIRECTIONS[2 * j : 2 * j + 2])
        }
        for name, v in alternatives.items()
    }
    flows["zero"] = {key: [0.0] * len(BANDS) for key in DIRECTIONS}
    return flows, dict(
        recent_years=recent,
        historical_years=historical,
        historical_scope="assumed_split_from_modern_profiles",
        recent_scope="domestic_published_international_calculated_remainder",
        inferred_age_margin_cells=inferred,
        transferred_scope_bands=sorted(used_fallback),
    )


def profiled(schedule, name, multiplier, tilt_band=False):
    intervals = PROFILES[name]
    if not intervals:
        return schedule
    weights = {
        k: v * (multiplier if any(lo <= k[1] < hi for lo, hi in intervals) else 1)
        for k, v in schedule.arrival_shape.items()
    }
    flows = dict(schedule.flows)
    if tilt_band:
        starting = schedule.flows["domestic_arrivals"]
        new = {}
        for i, cells in enumerate(BAND_CELLS):
            before = fsum(schedule.arrival_shape[k] for k in cells)
            new[i] = starting[i] * fsum(weights[k] for k in cells) / before
        share = profile_weights(new) if fsum(starting) else dict.fromkeys(new, 0)
        flows["domestic_arrivals"] = [fsum(starting) * share[i] for i in new]
    return Schedule(
        schedule.fertility, schedule.mortality, schedule.female_birth_share, flows, weights
    )


def destination_departure_contrasts(code, specifications, years):
    """Compare observed stress-year departures with local non-shock counterparts."""
    focus = [r for r in rows(PAIRS) if r["focus_municipality_code"] == code]
    result = {}
    for spec in specifications:
        key = spec["name"]
        members = set(spec["codes"])
        pool = {year: [0] * len(BANDS) for year in (*years, spec["stress_year"])}
        complete = set()
        for row in focus:
            year = int(row["year"])
            if year in pool and row["age_group"] in BANDS:
                complete.add((year, row["age_group"]))
                if row["counterpart_municipality_code"] in members:
                    pool[year][BANDS.index(row["age_group"])] += int(
                        row["departures_to_counterpart"]
                    )
        if all((y, b) in complete for y in pool for b in BANDS):
            result[key] = [
                pool[spec["stress_year"]][i] - median(pool[y][i] for y in years)
                for i in range(len(BANDS))
            ]
    return result
