"""Compare complete municipal periods and annual averages for benchmark cohorts."""

from collections import defaultdict
from math import fsum, prod
from statistics import median

METRICS = {
    "population_change": ("people", "sum", "Change in December stocks across the period"),
    "population_growth_pct": ("percent", "compound", "Compound adjacent December-stock growth"),
    "natural_change": ("people", "sum", "Births less deaths"),
    "net_migration": ("people", "sum", "Registered arrivals less departures"),
    "opening_transition_residual": ("people", "sum", "January opening less prior December close"),
    "population_accounting_residual": ("people", "sum", "Within-year stock change less both flows"),
    "statistical_residual": ("people", "sum", "Opening-transition plus within-year residual"),
    "immigration": ("people", "sum", "Registered moves into the municipality"),
    "emigration": ("people", "sum", "Registered moves out of the municipality"),
    "natural_per_1000": ("per 1,000 per year", "mean", "Natural change divided by annual exposure"),
    "migration_per_1000": (
        "per 1,000 per year",
        "mean",
        "Net migration divided by annual exposure",
    ),
    "immigration_per_1000": ("per 1,000 per year", "mean", "Arrivals divided by annual exposure"),
    "emigration_per_1000": ("per 1,000 per year", "mean", "Departures divided by annual exposure"),
    "completed_dwellings": ("dwellings", "sum", "Published annual completions"),
    "dwellings_per_1000": ("per 1,000 per year", "mean", "Completions divided by annual exposure"),
    "age_0_14_change_pp": ("percentage points", "sum", "Change in population share aged 0–14"),
    "age_15_64_change_pp": ("percentage points", "sum", "Change in population share aged 15–64"),
    "age_65_plus_change_pp": ("percentage points", "sum", "Change in population share aged 65+"),
    "average_age_change": ("years", "sum", "Change in published average age"),
}
AGE_KEYS = {
    "age_0_14_pct": "age_0_14_change_pp",
    "age_15_64_pct": "age_15_64_change_pp",
    "age_65_plus_pct": "age_65_plus_change_pp",
    "average_age": "average_age_change",
}


def annual_comparison(db, parquet):
    age = ", ".join(
        f"{col} - lag({col}) OVER history AS {change}" for col, change in AGE_KEYS.items()
    )
    consecutive_age = ", ".join(
        f"CASE WHEN year - previous_year = 1 THEN {change} END AS {change}"
        for change in AGE_KEYS.values()
    )
    db.execute(
        f"""
        CREATE TABLE annual AS
        WITH base AS (
            SELECT *, lag(year) OVER history AS previous_year,
                   population - lag(population) OVER history AS population_delta, {age}
            FROM read_parquet(?)
            WINDOW history AS (PARTITION BY municipality_code ORDER BY year)
        )
        SELECT municipality_code, year, population, census_break, territorial_break,
               housing_method_break, rate_population, denominator_basis,
               CASE WHEN year - previous_year = 1 THEN population_delta END AS population_change,
               population_growth_pct, natural_change, net_migration,
               opening_transition_residual, population_accounting_residual,
               opening_transition_residual + population_accounting_residual AS statistical_residual,
               immigration, emigration, natural_per_1000, migration_per_1000,
               1000.0 * immigration / nullif(rate_population, 0) AS immigration_per_1000,
               1000.0 * emigration / nullif(rate_population, 0) AS emigration_per_1000,
               completed_dwellings, dwellings_per_1000,
               age_0_14_pct, age_15_64_pct, age_65_plus_pct, average_age, {consecutive_age}
        FROM base
        """,
        [str(parquet)],
    )


def combine(values, rule):
    if not values or any(value is None for value in values):
        return None
    if rule == "compound":
        return 100 * (prod(1 + float(value) / 100 for value in values) - 1)
    total = fsum(values)
    return total / len(values) if rule == "mean" else total


def municipality_period(annual, years):
    result = {}
    for metric, (_, rule, _) in METRICS.items():
        values = [annual.get(year, {}).get(metric) for year in years]
        result[metric] = (
            combine(values, rule),
            sum(value is not None for value in values),
            len(years),
        )
    return result


def cohort_period(annual, membership, years):
    result = {}
    eligible = sum(len(membership[year]) for year in years)
    for metric, (_, rule, _) in METRICS.items():
        values_by_year = [
            [
                value
                for code in membership[year]
                if (value := annual.get(code, {}).get(year, {}).get(metric)) is not None
            ]
            for year in years
        ]
        yearly_means = [fsum(values) / len(values) if values else None for values in values_by_year]
        result[metric] = (combine(yearly_means, rule), sum(map(len, values_by_year)), eligible)
    return result


def fixed_medians(annual, members, years):
    profiles = [municipality_period(annual.get(code, {}), years) for code in sorted(members)]
    result = {}
    for metric in METRICS:
        values = [value for row in profiles if (value := row[metric][0]) is not None]
        result[metric] = (median(values) if values else None, len(values), len(members))
    return result


def peer_members(annual, focus, low, high, years):
    dynamic = defaultdict(set)
    fixed = set()
    for code, observations in annual.items():
        if code == focus:
            continue
        baseline = observations.get(years.start - 1, {}).get("population")
        if baseline is not None and low <= baseline <= high:
            fixed.add(code)
        for year in years:
            pop = observations.get(year, {}).get("population")
            if pop is not None and low <= pop <= high:
                dynamic[year].add(code)
    return {year: dynamic[year] for year in years}, dict.fromkeys(years, fixed)


def comparisons(
    annual,
    municipalities,
    focus,
    population_range,
    *,
    periods,
    named_groups=None,
):
    named_groups = named_groups or {}
    records, member_records = [], []
    for first, last in periods:
        years = range(first, last + 1)
        dynamic, fixed = peer_members(annual, focus, *population_range, years)
        for name, members in (("dynamic", dynamic), ("fixed", fixed)):
            member_records.extend(
                {
                    "start_year": first,
                    "end_year": last,
                    "cohort": name,
                    "year": year,
                    "municipality_code": code,
                }
                for year, codes in members.items()
                for code in sorted(codes)
            )
        groups = [
            (
                "dynamic",
                None,
                "annual_peer_means",
                "municipality_years",
                cohort_period(annual, dynamic, years),
            ),
            (
                "fixed",
                None,
                "annual_peer_means",
                "municipality_years",
                cohort_period(annual, fixed, years),
            ),
            (
                "fixed",
                None,
                "median_of_complete_municipality_periods",
                "municipalities",
                fixed_medians(annual, fixed[first], years),
            ),
        ]
        for code in municipalities:
            group = next(
                (name for name, codes in named_groups.items() if code in codes), "other_named"
            )
            groups.append(
                (
                    group,
                    code,
                    "municipality",
                    "years",
                    municipality_period(annual.get(code, {}), years),
                )
            )
        for cohort, code, estimate, unit, metrics in groups:
            records.extend(
                {
                    "start_year": first,
                    "end_year": last,
                    "baseline_stock_year": first - 1,
                    "cohort": cohort,
                    "municipality_code": code,
                    "municipality": municipalities.get(code),
                    "estimate": estimate,
                    "metric": metric,
                    "value": value,
                    "unit": METRICS[metric][0],
                    "observed_units": observed,
                    "eligible_units": eligible,
                    "coverage_unit": unit,
                    "housing_method_break": metric in {"completed_dwellings", "dwellings_per_1000"}
                    and first < 2025 <= last,
                }
                for metric, (value, observed, eligible) in metrics.items()
            )
    return records, member_records
