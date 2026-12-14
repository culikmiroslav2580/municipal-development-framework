"""Write stable tabular and Markdown analysis from validated DuckDB tables."""

import json

from municipal_framework.validate import records

KEYS = "municipality_code, municipality, year"
BOUNDARIES = "census_break, territorial_break"
VIEWS = {
    "population": f"""{KEYS}, population, population_growth_pct, population_index,
                     population_growth_pct_5yr, {BOUNDARIES}""",
    "population_flows": f"""{KEYS}, births, deaths, immigration, emigration,
                          natural_change_reported, net_migration_reported,
                          natural_change, net_migration, natural_per_1000, migration_per_1000,
                          natural_per_1000_5yr, migration_per_1000_5yr, denominator_basis,
                          accounting_basis, opening_transition_residual,
                          population_accounting_residual, {BOUNDARIES}""",
    "housing": f"""{KEYS}, completed_dwellings, completed_dwellings_family,
                 completed_dwellings_apartment, dwellings_per_1000, dwellings_per_1000_5yr,
                 housing_stock_2001, housing_stock_2011, housing_stock_2021,
                 area, area_change_hectares,
                 denominator_basis, housing_method_break, {BOUNDARIES}""",
    "age_structure": f"""{KEYS}, age_0_14, age_15_64, age_65_plus, age_0_14_pct,
                        age_15_64_pct, age_65_plus_pct, average_age, youth_dependency_pct,
                        old_age_dependency_pct, age_dependency_pct, {BOUNDARIES}""",
}


def save_json(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False, default=float) + "\n",
        encoding="utf-8",
    )


def publish(db, dest, municipality_config, sources, audit):
    import polars as pl

    def export(name, query, parameters=None):
        data = db.execute(query, parameters or [])
        columns = [column[0] for column in data.description]
        data = data.fetchall()
        frame = pl.DataFrame(data, schema=columns, orient="row", infer_schema_length=None)
        # DuckDB decimals are normalized to numeric JSON; CSV keeps their precision.
        frame.write_csv(dest / f"{name}.csv")
        save_json(dest / f"{name}.json", frame.to_dicts())

    for name in ("observations", "territories", "panel"):
        filename = str(dest / f"{name}.parquet").replace("'", "''")
        order = (
            "municipality_code, year, indicator"
            if name == "observations"
            else ("municipality_code, year")
        )
        db.execute(f"COPY (SELECT * FROM {name} ORDER BY {order}) TO '{filename}' (FORMAT PARQUET)")

    names = municipality_config["municipalities"]
    for name, columns in VIEWS.items():
        export(
            name,
            f"""SELECT {columns} FROM panel
                WHERE municipality_code IN (SELECT unnest(?)) ORDER BY year, municipality_code""",
            [list(names)],
        )
    export("benchmark", "SELECT * FROM benchmark ORDER BY year, metric")
    export(
        "benchmark_members",
        """SELECT municipality_code, municipality, year, population FROM panel
           WHERE population BETWEEN ? AND ? AND municipality_code <> ?
           ORDER BY year, municipality_code""",
        [*municipality_config["benchmark_population"], municipality_config["focus"]],
    )
    save_json(dest / "provenance.json", sources)
    save_json(dest / "validation.json", audit)
    report = render_report(db, municipality_config, sources, audit)
    (dest / "report.md").write_text(report, encoding="utf-8")


def display(value, decimals=2):
    if value is None:
        return "—"
    if decimals == 0:
        return f"{value:,.0f}"
    return f"{value:,.{decimals}f}"


def render_report(db, municipality_config, sources, audit):
    focus = municipality_config["focus"]
    municipality = municipality_config["municipalities"][focus]
    results = records(
        db.execute(
            """
        SELECT year, population, population_index, natural_change, net_migration,
               completed_dwellings, dwellings_per_1000, age_65_plus_pct, average_age,
               census_break, territorial_break, housing_method_break
        FROM panel WHERE municipality_code = ? ORDER BY year
    """,
            [focus],
        )
    )
    lines = [
        f"# {municipality} demographics and housing",
        "",
        f"Municipality code **{focus}**. Annual values use the boundaries published by ČSÚ.",
        "A dash marks an unavailable value. Stocks and counts are published values.",
        "The index, population rates and age shares are calculated.",
        f"Validation status **{audit['status'].replace('_', ' ')}**.",
        "",
        "| Year | Population | Index | Natural change | Net migration | Completed dwellings |"
        " Dwellings per 1,000 | Age 65+ (%) | Mean age | Comparability flag |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for row in results:
        flags = ", ".join(
            caption
            for key, caption in (
                ("census_break", "census"),
                ("territorial_break", "territory"),
                ("housing_method_break", "housing method"),
            )
            if row[key]
        )
        keys = (
            ("population", 0),
            ("population_index", 2),
            ("natural_change", 0),
            ("net_migration", 0),
            ("completed_dwellings", 0),
            ("dwellings_per_1000", 2),
            ("age_65_plus_pct", 2),
            ("average_age", 1),
        )
        values = " | ".join(display(row[key], digits) for key, digits in keys)
        lines.append(f"| {row['year']} | {values} | {flags} |")

    lines.extend(["", "## Nationwide population-size benchmark", ""])
    if results:
        latest = results[-1]["year"]
        benchmark = records(
            db.execute(
                """
            SELECT * FROM benchmark WHERE year = ? ORDER BY metric
        """,
                [latest],
            )
        )
        lo, hi = municipality_config["benchmark_population"]
        lines.extend(
            [
                f"{latest} peer municipalities have {lo:,}–{hi:,} residents at year end. "
                f"{municipality} is excluded from peer statistics. The observed count is "
                "specific to each metric.",
                "",
                f"| Metric | {municipality} | Peer median | Peer IQR | Observed peers |",
                "|---|---:|---:|---:|---:|",
            ]
        )
        for row in benchmark:
            iqr = f"{display(row['peer_q1'])} to {display(row['peer_q3'])}"
            lines.append(
                f"| {row['metric']} | {display(row['focus_value'])} | "
                f"{display(row['peer_median'])} | {iqr} | "
                f"{row['observed_peer_count']}/{row['peer_count']} |"
            )
    else:
        lines.append("The focus municipality has no municipality-year rows in the snapshot.")

    references = audit["reconciliation"]["published_reference_checks"]
    matches = sum(r["outcome"] == "match" for r in references)
    lines.extend(
        [
            "",
            "## Validation and interpretation",
            "",
            f"Independent ČSÚ reference checks matched {matches} of {len(references)} values. "
            "See `validation.json` for individual results, coverage and discrepancies.",
            "Census and territorial changes can affect annual differences. Dwelling completions "
            "use a new collection source from 2025.",
            "",
            "These comparisons are descriptive. Open questions include whether differences persist "
            "across time windows and peer definitions, and how much the measurement breaks affect "
            "the measured changes.",
            "",
            "## Sources",
            "",
        ]
    )
    for key in (
        "mos_indicators",
        "mos_territories",
        "annual_age",
        "annual_average_age",
        "housing_archive",
        "housing_2025",
    ):
        if key in sources:
            ref = sources[key]
            lines.append(f"- {ref['revision_status']}. [{key}]({ref['url']})")
    lines.extend(
        [
            "- Annual data and territorial definitions. "
            "[ČSÚ MOS catalogue](https://csu.gov.cz/produkty/databaze-mos-otevrena-data)",
            "- Per-file download timestamps, checksums and release notes are in `provenance.json`.",
            "",
        ]
    )
    return "\n".join(lines)
