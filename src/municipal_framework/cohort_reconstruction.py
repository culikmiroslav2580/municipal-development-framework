"""Public opening stock reconstructions with frozen reference selection."""

from collections import defaultdict
from math import floor, fsum

from municipal_framework.cz.demographic_sources import count, exact_age, select, unique_map
from municipal_framework.cz.projection_inputs import SEX_CODES
from municipal_framework.projection import AGE_BANDS, CELLS, SEXES

POLICY = {
    "children_0_2": (0, 3, None),
    "preschool_3_5": (3, 6, None),
    "school_6_14": (6, 15, None),
    "adolescents_15_19": (15, 20, None),
    "young_adults_20_34": (20, 35, None),
    "women_15_49": (15, 50, "female"),
    "working_age_15_64": (15, 65, None),
    "age_65_plus": (65, 101, None),
    "age_75_plus": (75, 101, None),
    "age_85_plus": (85, 101, None),
    "total": (0, 101, None),
}
FIVE = {f"{a}_{a + 4}": (a, a + 5, None) for a in range(0, 100, 5)}
FIVE["100_plus"] = (100, 101, None)


def group(stock, definition, sex=None):
    lo, hi, required_sex = definition
    chosen = required_sex or sex
    return fsum(v for (s, a), v in stock.items() if lo <= a < hi and (not chosen or s == chosen))


def profiles(path):
    rows = select(
        path,
        "uzemi_cis",
        {"43", "65"},
        ["uzemi_kod", "pohlavi_kod", "vek_txt", "hodnota"],
        ukaz_kod=["3162"],
        sldb_datum=["2021-03-26"],
        pohlavi_kod=list(SEX_CODES),
    )
    stocks = defaultdict(dict)
    for (level, code, sex, age), value in unique_map(
        (level, code, SEX_CODES[s], exact_age(label), count(value))
        for level, code, s, label, value in rows
        if exact_age(label) in range(101)
    ).items():
        stocks[level, code][sex, age] = value
    return {k: v for k, v in stocks.items() if len(v) == len(CELLS) and None not in v.values()}


def aged(stock, years, next_birthday):
    result = dict.fromkeys(CELLS, 0.0)
    for (sex, age), value in stock.items():
        result[sex, min(age + years, 100)] += value * (1 - next_birthday)
        result[sex, min(age + years + 1, 100)] += value * next_birthday
    return result


def adjusted_shape(local, donor_old, donor_new, years, next_birthday, minimum, post=None):
    """Transfer reference changes, pooling adjacent cells for sparse denominators."""
    shifted = aged(local, years, next_birthday)
    donor_aged = aged(donor_old, years, next_birthday)
    weights = {}
    for sex, age in CELLS:
        key = sex, age
        if age < years:
            weights[key] = (post or donor_new)[key] if post else donor_new[key]
            continue
        earlier_share = 1 - next_birthday if age == years else 1
        comparison = donor_new[key] * earlier_share
        denominator = donor_aged[key]
        if denominator < minimum:
            neighbor = [(sex, a) for a in range(max(years + 1, age - 2), min(101, age + 3))]
            denominator = fsum(donor_aged[k] for k in neighbor)
            comparison = fsum(donor_new[k] for k in neighbor)
        weight = shifted[key] * comparison / denominator if denominator >= minimum else 0
        if denominator < minimum:
            # Convert donor shape to local scale where a usable cohort ratio cannot be formed.
            band = next(ages for ages in AGE_BANDS.values() if age in ages)
            donor_mass = fsum(donor_new[sex, a] for a in band)
            local_mass = fsum(shifted[sex, a] for a in band)
            weight = donor_new[key] * earlier_share * local_mass / donor_mass if donor_mass else 0
        weights[key] = weight + ((post or donor_new)[key] * next_birthday if age == years else 0)
    return weights


def births_shape(code, annual, panel, birth_sex, current, qx, year, years=4, migration=None):
    """Living child weights at end-year from sexed births or an explicit split."""
    result = dict.fromkeys(CELLS, 0.0)
    complete = True
    for age in range(years + 1):
        birth_year = year - age
        total = panel.get((code, birth_year), {}).get("births")
        by_sex = [birth_sex.get((code, birth_year, sex)) for sex in SEXES]
        if total is None:
            complete = False
            break
        if None in by_sex or sum(by_sex) != total:
            shares = [birth_sex[birth_year, sex] for sex in SEXES]
            by_sex = [total * x / fsum(shares) for x in shares]
        for sex, births in zip(SEXES, by_sex, strict=True):
            residual = (migration or {}).get((code, birth_year))
            # Broad child net movements inform the stock conservatively, distributed
            # over surviving exposed ages using a public reference profile.
            share = current[sex, age] / fsum(current[s, a] for s in SEXES for a in range(15))
            result[sex, age] = max(
                0,
                births * (1 - qx[sex, 0]) ** 0.5
                + (residual * share if residual is not None else 0),
            )
            for move_year in range(birth_year + 1, year + 1):
                attained = move_year - birth_year
                result[sex, age] *= 1 - qx[sex, attained - 1]
                observed_net = (migration or {}).get((code, move_year))
                if observed_net is not None:
                    weight = current[sex, attained] / fsum(
                        current[s, a] for s in SEXES for a in range(15)
                    )
                    result[sex, age] = max(0, result[sex, age] + observed_net * weight)
    if complete:
        return result, "observed_birth_totals_public_sex_survival_and_broad_migration"
    for sex in SEXES:
        for age in range(years + 1):
            result[sex, age] = annual[sex, age]
    return result, "reference_child_shape_missing_local_births"


def donor_sets(target, stocks):
    """Select donors using pre-target census geography and population size."""
    eligible = sorted(code for (level, code) in stocks if level == "65" and code != target)
    regional = [code for code in eligible if code[:2] == target[:2]]
    size = fsum(stocks["65", target].values())
    nearest = sorted(
        regional or eligible,
        key=lambda c: (abs(fsum(stocks["65", c].values()) - size), c),
    )[:3]
    outside = [c for c in eligible if c[:2] != target[:2]]
    return {
        "regional_blind": regional or nearest,
        "national_outside_region": outside,
        "similar_size_blind": nearest,
    }


def aggregate(stocks):
    return {k: fsum(stock[k] for stock in stocks) for k in CELLS}


def reconstruct(margins, shape, fallback):
    safe = dict(shape)
    for sex in SEXES:
        for ages in AGE_BANDS.values():
            if not any(safe[sex, a] > 0 for a in ages):
                for a in ages:
                    safe[sex, a] = fallback[sex, a]
    result = {}
    for sex in SEXES:
        for band, ages in AGE_BANDS.items():
            total = margins[sex, band]
            mass = fsum(safe[sex, a] for a in ages)
            if total and mass <= 0:
                raise ValueError(f"No reconstructed mass for positive margin {sex} {band}")
            quotas = {a: total * safe[sex, a] / mass if total else 0 for a in ages}
            allocated = {a: floor(v) for a, v in quotas.items()}
            remaining = total - sum(allocated.values())
            order = sorted(ages, key=lambda a: (allocated[a] - quotas[a], a))
            for a in order[:remaining]:
                allocated[a] += 1
            if sum(allocated.values()) != total:
                raise ArithmeticError("Opening margin does not reconcile")
            result.update({(sex, a): v for a, v in allocated.items()})
    return result


def scaled_children(local, donor, years):
    values = dict.fromkeys(CELLS, 0.0)
    for s in SEXES:
        baseline = fsum(local[s, a] for a in range(10))
        reference = fsum(donor[s, a] for a in range(years, years + 10))
        for a in range(years + 1):
            values[s, a] = donor[s, a] * baseline / reference if reference else 0
    return values
