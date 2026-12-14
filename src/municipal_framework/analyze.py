"""Build the municipality-year panel and benchmark in DuckDB."""

ROLLING = (
    "population_growth_pct",
    "natural_per_1000",
    "migration_per_1000",
    "dwellings_per_1000",
)
BENCHMARK = (
    "population_growth_pct",
    "population_index",
    "natural_per_1000",
    "migration_per_1000",
    "dwellings_per_1000",
    "dwellings_per_1000_5yr",
    "age_65_plus_pct",
    "average_age",
    "age_dependency_pct",
)


def make_panel(db, base_year, indicators):
    fields = (
        *indicators,
        *(
            name
            for name in (
                "population_start",
                "age_15_64",
                "housing_occupied_2001",
                "housing_unoccupied_2001",
                "completed_dwellings_mos",
                "completed_dwellings_family_mos",
                "completed_dwellings_apartment_mos",
            )
            if name not in indicators
        ),
    )
    pivot = ",\n".join(
        f"max(value) FILTER (WHERE indicator = '{name}') AS {name}" for name in fields
    )
    rolling = ",\n".join(
        f"""CASE WHEN count({name}) OVER rolling_window = 5
                  AND year - lag(year, 4) OVER chronological = 4
                  AND count(*) FILTER (WHERE {break_flag}) OVER rolling_window = 0
             THEN avg({name}) OVER rolling_window END AS {name}_5yr"""
        for name in ROLLING
        for break_flag in [
            "territorial_break OR housing_method_break"
            if name == "dwellings_per_1000"
            else "territorial_break OR census_break"
        ]
    )
    db.execute(f"""
        CREATE TABLE panel AS
        WITH wide AS (
            SELECT municipality_code, year, {pivot}
            FROM observations GROUP BY municipality_code, year
        ), history AS (
            SELECT t.*, w.* EXCLUDE (municipality_code, year),
                   lag(t.year) OVER chronology AS previous_year,
                   lag(population) OVER chronology AS previous_population,
                   lag(area) OVER chronology AS previous_area,
                   lag(district) OVER chronology AS previous_district,
                   lag(orp) OVER chronology AS previous_orp,
                   max(population) FILTER (WHERE t.year = {int(base_year)})
                       OVER (PARTITION BY t.municipality_code) AS base_population
            FROM territories t LEFT JOIN wide w USING (municipality_code, year)
            WINDOW chronology AS (PARTITION BY t.municipality_code ORDER BY t.year)
        ), flags AS (
            SELECT *,
                year IN (2001, 2011, 2021) AS census_break,
                year = 2025 AS housing_method_break,
                CASE WHEN previous_year = year - 1
                     THEN area - previous_area END AS area_change_hectares,
                coalesce(previous_year = year - 1 AND (
                    district IS DISTINCT FROM previous_district
                    OR orp IS DISTINCT FROM previous_orp
                    OR abs(area - previous_area) >= 1
                ), false) AS territorial_break,
                CASE WHEN previous_year = year - 1 THEN previous_population END AS adjacent_pop,
                births - deaths AS natural_change_calculated,
                immigration - emigration AS net_migration_calculated
            FROM history
        ), balances AS (
            SELECT *,
                housing_occupied_2001 + housing_unoccupied_2001 AS housing_stock_2001,
                coalesce(natural_change_calculated, natural_change_reported) AS natural_change,
                coalesce(net_migration_calculated, net_migration_reported) AS net_migration,
                CASE WHEN population_midyear > 0 THEN population_midyear
                     WHEN NOT (census_break OR territorial_break)
                     THEN (population + adjacent_pop) / 2.0 END AS rate_population,
                CASE WHEN population_midyear > 0 THEN 'published_midyear'
                     WHEN NOT (census_break OR territorial_break)
                      AND population IS NOT NULL AND adjacent_pop IS NOT NULL
                     THEN 'mean_adjacent_year_ends' END AS denominator_basis,
                CASE WHEN population_start IS NOT NULL THEN 'published_opening'
                     WHEN adjacent_pop IS NOT NULL THEN 'previous_year_end' END AS accounting_basis
            FROM flags
        ), rates AS (
            SELECT *,
                population_start - adjacent_pop AS opening_transition_residual,
                population - coalesce(population_start, adjacent_pop)
                    - natural_change - net_migration AS population_accounting_residual,
                100.0 * (population - adjacent_pop) / nullif(adjacent_pop, 0)
                    AS population_growth_pct,
                100.0 * population / nullif(base_population, 0) AS population_index,
                1000.0 * natural_change / nullif(rate_population, 0) AS natural_per_1000,
                1000.0 * net_migration / nullif(rate_population, 0) AS migration_per_1000,
                1000.0 * completed_dwellings / nullif(rate_population, 0) AS dwellings_per_1000,
                100.0 * age_0_14 / nullif(population, 0) AS age_0_14_pct,
                100.0 * age_15_64 / nullif(population, 0) AS age_15_64_pct,
                100.0 * age_65_plus / nullif(population, 0) AS age_65_plus_pct,
                100.0 * age_0_14 / nullif(age_15_64, 0) AS youth_dependency_pct,
                100.0 * age_65_plus / nullif(age_15_64, 0) AS old_age_dependency_pct,
                100.0 * (age_0_14 + age_65_plus) / nullif(age_15_64, 0) AS age_dependency_pct
            FROM balances
        )
        SELECT * EXCLUDE (previous_year, previous_population, previous_area, previous_district,
                          previous_orp, adjacent_pop, base_population), {rolling}
        FROM rates
        WINDOW chronological AS (PARTITION BY municipality_code ORDER BY year),
               rolling_window AS (PARTITION BY municipality_code ORDER BY year
                            ROWS BETWEEN 4 PRECEDING AND CURRENT ROW)
    """)


def make_benchmark(db, code, population_range):
    low, high = map(int, population_range)
    measures = ", ".join(
        f"({order}, '{name}', p.{name}, f.{name})" for order, name in enumerate(BENCHMARK)
    )
    db.execute(
        f"""
        CREATE TABLE benchmark AS
        WITH cohort AS (
            SELECT * FROM panel WHERE population BETWEEN {low} AND {high}
                AND municipality_code <> ?
        ), focus AS MATERIALIZED (
            SELECT * FROM panel WHERE municipality_code = ?
        )
        SELECT f.year, v.metric, v.focus_value,
               count(p.municipality_code) AS peer_count,
               count(v.peer_value) AS observed_peer_count,
               quantile_cont(v.peer_value, 0.25) AS peer_q1,
               median(v.peer_value) AS peer_median,
               quantile_cont(v.peer_value, 0.75) AS peer_q3
        FROM focus f LEFT JOIN cohort p USING (year)
        CROSS JOIN LATERAL (VALUES {measures}) v (position, metric, peer_value, focus_value)
        GROUP BY f.year, v.position, v.metric, v.focus_value
        ORDER BY f.year, v.position
    """,
        [code, code],
    )
