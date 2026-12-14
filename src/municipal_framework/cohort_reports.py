"""Render reviewed Phase 6.1 demographic tables and interpretable reports."""

from math import fsum

from municipal_framework.cohort_reconstruction import POLICY


def integer(value):
    return f"{value:,.0f}"


def key_metrics(rows, **fields):
    return [r for r in rows if all(r.get(k) == v for k, v in fields.items())]


def write_reports(root, config, tables, coverage):
    focus = config["focus"]
    year, horizon = config["opening_year"], config["end_year"]
    components = tables["projection_annual_components"]
    groups = tables["projection_population_groups"]
    baseline = tables["projection_opening_groups"]
    town = coverage[focus]["municipality"]
    standard = coverage[focus].get("selected_method")
    end = key_metrics(components, municipality_code=focus, reference_date=f"{horizon}-12-31")
    projection_header = (
        f"# {town} demographic projections through {horizon}\n\n"
        "Conditional year-end scenario counts on annual population geography. "
        "Results are reported in five-year age bands and policy-relevant groups. "
        "CSV values are rounded after accounting.\n\n"
        "| Scenario | 2030 | 2035 | 2040 | Births minus deaths, 2026–2040 | "
        "Net migration, 2026–2040 |\n| --- | ---: | ---: | ---: | ---: | ---: |\n"
    )
    trajectories = []
    for r in end:
        label = r["scenario"]
        line = key_metrics(components, municipality_code=focus, scenario=label)
        dates = [
            next(x["closing_population"] for x in line if x["reference_date"] == f"{y}-12-31")
            for y in (2030, 2035, horizon)
        ]
        natural = fsum(x["natural_change"] for x in line)
        moves = fsum(x["net_migration"] for x in line)
        trajectories.append(
            f"| {label} | " + " | ".join(map(integer, (*dates, natural, moves))) + " |"
        )
    scenarios = [
        "# Conditional scenario definitions",
        "",
        "| ID | Interpretation | Vital schedule | Gross migration | Arrivals age profile |",
        "| --- | --- | --- | --- | --- |",
    ]
    for label, case in config["scenarios"].items():
        scenarios.append(
            f"| {label} | {case['label']} | {case['natural']} | "
            f"{case['migration']} | {case['profile']} |"
        )
    scenarios.extend(
        [
            "",
            "Each case is conditional. Historical scope uses a transferred domestic/international "
            "split. The recent reference excludes the 2022 inflow and 2024 outflow contrasts. ",
        ]
    )
    child_table = [
        "",
        "## Demographic composition",
        "",
        f"| Policy group | Opening {year} | {horizon} scenario low | {horizon} scenario high |",
        "| --- | ---: | ---: | ---: |",
    ]
    for label, definition in POLICY.items():
        sex = definition[2] or "all"
        chosen = key_metrics(
            baseline,
            municipality_code=focus,
            scenario_or_method=standard,
            resolution="policy",
            age_group=label,
            sex=sex,
        )
        values = [
            r["population"]
            for r in key_metrics(
                groups,
                municipality_code=focus,
                reference_date=f"{horizon}-12-31",
                resolution="policy",
                age_group=label,
                sex=sex,
            )
        ]
        if chosen and values:
            child_table.append(
                f"| {label} | {integer(chosen[0]['population'])} | "
                f"{integer(min(values))} | {integer(max(values))} |"
            )
    stabilization = [
        "# Conditional stabilization thresholds",
        "",
        "Each solution varies domestic arrivals under the named assumptions. "
        "The same reference departure volumes and international counts are held fixed. "
        "An outside-range result records the tested range rather than assuming feasibility.",
        "",
        "| Target | Timing | Assumptions | 2040 target | 2040 result | Domestic arrivals | "
        "2040 net moves | Cumulative net moves |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in tables["population_stabilization_thresholds"]:
        if r["year"] != horizon:
            continue
        values = (
            r["target_population"],
            r["target_group_size"],
            r["domestic_arrivals"],
            r["net_migration"],
            r["cumulative_net_migration"],
        )
        stabilization.append(
            f"| {r['target']} | {r['timing']} | {r['assumption_variant']} | "
            + " | ".join(integer(x) if x is not None else "outside range" for x in values)
            + " |"
        )
    validated = [
        "# Reconstruction and historical validation",
        "",
        "The municipal and ORP tests use different dates, geography and resident concepts. "
        "See the project's accompanying methodology and verification record.",
        "",
        "| Experiment | Method | Units | Five-year WAE | Median dissimilarity |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for r in key_metrics(
        tables["projection_reconstruction_summary"], resolution="five_year", sex="all"
    ):
        validated.append(
            f"| {r['experiment']} | {r['method']} | {r['geographic_units']} | "
            f"{r['population_weighted_absolute_error']:.1%} | {r['median_dissimilarity']:.1%} |"
        )
    validated.extend(
        [
            "",
            "Historical errors use final-vintage cutoffs. The shock column excludes periods "
            "crossing the named 2020, 2021, 2022 and 2024 disruptions only for the second score.",
            "",
            "| Indicator | Comparator | Scored rows | MAE | MAE outside shock paths |",
            "| --- | --- | ---: | ---: | ---: |",
        ]
    )
    backtests = [r for r in tables["projection_backtests"] if r["error"] is not None]
    for indicator, model in sorted({(r["indicator"], r["model"]) for r in backtests}):
        rows = key_metrics(backtests, indicator=indicator, model=model)
        quiet = [abs(r["error"]) for r in rows if not r["exceptional_window"]]
        without = f"{fsum(quiet) / len(quiet):.1f}" if quiet else "unavailable"
        validated.append(
            f"| {indicator} | {model} | {len(rows)} | "
            f"{fsum(abs(r['error']) for r in rows) / len(rows):.1f} | {without} |"
        )
    sensitivity_text = [
        "# Demographic sensitivity",
        "",
        "Differences compare with scenario B and hold unrelated inputs fixed. "
        "These are conditional contrasts in people.",
        "",
        "| Assumption | Total 2030 | Total 2040 | Ages 0–2 in 2040 | Ages 85+ in 2040 |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    pool = key_metrics(tables["projection_sensitivity"], municipality_code=focus)
    for name in sorted({r["assumption"] for r in pool}):
        values = [
            key_metrics(pool, assumption=name, year=y, age_group=label)[0]["difference"]
            for y, label in (
                (2030, "total"),
                (horizon, "total"),
                (horizon, "children_0_2"),
                (horizon, "age_85_plus"),
            )
        ]
        sensitivity_text.append(f"| {name} | " + " | ".join(f"{x:+,.0f}" for x in values) + " |")
    compare = [
        "# Comparative demographic scenarios",
        "",
        "Population trajectories reflect the public coverage and the same conditional model. "
        "The model uses a common analytical definition across towns.",
        "",
        "| Municipality | Opening method | B 2040 | B natural change 2026–2040 | "
        "B net moves 2026–2040 | F 2040 | B women 15–49 | B aged 65+ | Coverage |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for code, record in coverage.items():
        comparison = key_metrics(components, municipality_code=code, scenario="B")
        stabilized = key_metrics(components, municipality_code=code, scenario="F")
        composition = []
        for label in ("women_15_49", "age_65_plus"):
            sex = POLICY[label][2] or "all"
            found = key_metrics(
                groups,
                municipality_code=code,
                scenario_or_method="B",
                reference_date=f"{horizon}-12-31",
                age_group=label,
                sex=sex,
            )
            composition.append(integer(found[0]["population"]) if found else "—")
        values = (
            (
                integer(comparison[-1]["closing_population"]),
                integer(fsum(r["natural_change"] for r in comparison)),
                integer(fsum(r["net_migration"] for r in comparison)),
            )
            if comparison
            else ("—",) * 3
        )
        f = integer(stabilized[-1]["closing_population"]) if stabilized else "—"
        compare.append(
            f"| {record['municipality'] or code} | {record.get('selected_method', '—')} | "
            + " | ".join((*values, f, *composition, record["status"]))
            + " |"
        )
    files = {
        "demographic-projections": [
            projection_header.rstrip(),
            *trajectories,
            *child_table,
            "",
            "[Scenario assumptions](demographic-scenarios.md) · "
            "[Sensitivity](demographic-sensitivity.md) · "
            "[Validation](demographic-projection-validation.md)",
        ],
        "demographic-scenarios": scenarios,
        "population-stabilization": stabilization,
        "demographic-projection-validation": validated,
        "demographic-sensitivity": sensitivity_text,
        "comparative-demographic-projections": compare,
    }
    root.mkdir(exist_ok=True, parents=True)
    for name, lines in files.items():
        (root / f"{name}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
