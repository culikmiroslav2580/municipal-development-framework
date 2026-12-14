"""Shared components extracted from housing reports."""

from math import fsum


def number(value, decimals=0):
    return "—" if value is None else f"{value:,.{decimals}f}"


def item(rows, **fields):
    return next((r for r in rows if all(r.get(k) == v for k, v in fields.items())), {})


def markdown_table(columns, rows):
    return [
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join(["---"] * len(columns)) + " |",
        *["| " + " | ".join(str(entry) for entry in row) + " |" for row in rows],
    ]


def stock_report(tables, focus):
    rows = tables["housing_stock_accounting"]
    observed = tables["housing_household_observations"]
    summary = []
    for year in (2001, 2011, 2021):

        def get(name):
            return item(observed, municipality_code=focus, year=year, indicator=name).get("value")

        summary.append(
            (
                year,
                *map(
                    number,
                    (
                        get("dwellings_total"),
                        get("dwellings_occupied"),
                        get("dwellings_unoccupied"),
                        get("dwellings_occupied_family_house"),
                        get("dwellings_occupied_apartment_house"),
                    ),
                ),
            )
        )
    buffer = []
    for r in rows:
        buffer.append(
            (
                r["municipality_code"],
                f"{r['opening_census_year']}–{r['closing_census_year']}",
                *(
                    number(r[k])
                    for k in (
                        "observed_net_change",
                        "completions_complete_calendar_years",
                        "completions_timing_upper",
                        "other_net_change_lower",
                        "other_net_change_upper",
                    )
                ),
                "flagged" if r["territorial_break"] or r["residence_concept_break"] else "—",
            )
        )
    return [
        "# Housing stock accounting",
        "",
        "Census counts refer to the census reference date. The 2001 residence basis was registered "
        "residence. The later censuses use usual residence. Building classification changed.",
        "",
        *markdown_table(
            (
                "Census",
                "Total",
                "Occupied",
                "Unoccupied",
                "Occupied in family houses",
                "Occupied in apartment buildings",
            ),
            summary,
        ),
        "",
        "The completions bracket excludes both boundary years at its lower end and includes them "
        "at its upper end. The residual contains all other changes and reference-date effects. "
        "It cannot identify demolitions from conversions, "
        "reclassifications or reporting differences.",
        "",
        *markdown_table(
            (
                "Municipality",
                "Censuses",
                "Observed stock change",
                "Completions low",
                "Completions high",
                "Residual low",
                "Residual high",
                "Boundary/concept",
            ),
            buffer,
        ),
        "",
        "The 2025 statistical series uses RÚIAN. The stock bridge combines the observed 2021 "
        "stock with annual additions through 2025 and explicitly assumed "
        "timing and other net flows. "
        "Its 2025 result is an estimate. A harmonized annual series for demolition, dwelling-use "
        "changes or municipal-owned dwellings was not verified. The published tenure count "
        "covers legal use and cannot separate owners.",
        "",
        "[Census evidence](../exports/housing_household_observations.csv) · "
        "[Housing baseline](household-and-housing-baseline.md) · ",
    ]


def households_report(tables, focus, national):
    rows = tables["housing_household_observations"]
    selections = []
    for year in (2011, 2021):
        fields = (
            "households_housekeeping_total",
            "households_housekeeping_one_person",
            "households_one_complete_family_with_dependent_children",
            "couple_households_without_dependent_children",
            "households_one_family_with_dependent_children",
            "households_housekeeping_members",
            "dwellings_occupied",
        )
        obs = [
            item(rows, municipality_code=focus, year=year, indicator=k).get("value") for k in fields
        ]
        selections.append(
            (
                year,
                *(number(v) for v in obs),
                number(obs[0] / obs[-1], 3) if obs[0] is not None and obs[-1] else "—",
            )
        )
    sharing = national["national_shared_dwellings"] / national["national_occupied"]
    return [
        "# Household formation and occupancy",
        "",
        *markdown_table(
            (
                "Census",
                "Housekeeping households",
                "Singles",
                "Couples with dependent children",
                "Couples without dependent children",
                "One-family with dependent children",
                "Household members",
                "Occupied dwellings",
                "Effective households per dwelling",
            ),
            selections,
        ),
        "",
        f"National Census 2021 Table 34 counted {number(national['national_shared_dwellings'])} "
        f"occupied dwellings ({sharing:.1%}) with two or more housekeeping households. Table 49 "
        f"counted {number(national['national_age_65_plus_singles'])} "
        "one-person households aged 65+ "
        "nationally. The national age profile supports separate treatment "
        "of young adults and older "
        "adults. Local age-specific headship of all household types remains unknown.",
        "",
        "The town's observed household total, people in housekeeping households, single-person "
        "count and occupied-dwelling total anchor the model. A transferred sex- and age-specific "
        "single-person profile responds to age structure. A separately varied mean size accounts "
        "for other household members. Effective households per occupied dwelling allows for shared "
        "occupancy and households outside dwellings. Its local census ratio does not measure "
        "the proportion of multi-household dwellings.",
        "",
        "[Table data and local anchors](../exports/housing_parameter_ledger.json) · ",
    ]


def requirements_report(tables, config, coverage, town):
    horizon = config["end_year"]
    focus = config["focus"]
    annual = tables["housing_requirements_annual"]
    rows = []
    for scenario in (*config["scenarios"], config["family_stabilization"]):
        assumptions = [
            item(annual, municipality_code=focus, scenario=scenario, year=horizon, assumption=k)
            for k in ("reference", "lower_build_pressure", "higher_build_pressure")
        ]
        base = assumptions[0]
        if not base:
            continue
        endpoints = [r["cumulative_gross_new_construction"] for r in assumptions if r]
        rows.append(
            (
                scenario,
                number(base["population"]),
                number(base["households"]),
                number(base["occupied_change_from_2025"]),
                number(base["total_stock_if_requirements_met"]),
                number(base["cumulative_reuse"]),
                number(base["cumulative_conversion_additions"]),
                number(base["cumulative_losses"]),
                number(base["cumulative_gross_new_construction"]),
                f"{number(min(endpoints))}–{number(max(endpoints))}",
            )
        )
    actual = item(
        tables["housing_migration_history"],
        municipality_code=focus,
        first_year=2020,
        last_year=2024,
        scope="combined",
        age_group="total",
    )
    completions = actual.get("completed_dwellings")
    observed = (
        f"{town} completed {number(completions / 5, 1)} dwellings per year in 2020–2024."
        if completions is not None
        else ""
    )
    return [
        "# Conditional housing requirements to 2040",
        "",
        "Stocks are year-end. Construction, reuse, conversions and losses "
        "are cumulative 2026–2040. "
        "Reference estimates and two combined housing contrasts use the "
        "same demographic trajectory. "
        "Model-generated construction refers to new units after existing "
        "vacancy activation and conversions.",
        "",
        *markdown_table(
            (
                "Scenario",
                "Residents",
                "Households",
                "Net occupied change",
                "Physical stock",
                "Reuse",
                "Conversions",
                "Losses",
                "New construction reference",
                "New construction range",
            ),
            rows,
        ),
        "",
        observed,
        "That historical construction series can include conversions and other additions. "
        "Model new construction is narrower. Use new construction plus modeled conversions as an "
        "addition comparator, while preserving the original statistical method flag.",
        "",
        "**Coverage.** "
        + "; ".join(
            f"{code}: {', '.join(v.get('available_scenarios', [])) or v['status']}"
            for code, v in coverage.items()
        ),
        "",
        "All scenario estimates use physical dwelling stocks and modeled values. They assume the "
        "selected reusable stock and replacement units can operate at the required times, prices "
        "and locations. Feasibility requires unit-level evidence.",
        "",
        "[Annual scenarios](../exports/housing_requirements_annual.csv) · "
        "[Sensitivity](housing-sensitivity.md) · [Retaining versus "
        "attracting residents](housing-retention-attraction.md)",
    ]


def retention_report(tables, focus, horizon, family):
    turnover = tables["housing_retention_turnover"]
    stock = tables["housing_requirements_annual"]
    outcomes = []
    for scenario in ("D", "F", family):
        reference = [
            r
            for r in turnover
            if r["municipality_code"] == focus
            and r["scenario"] == scenario
            and r["scope"] == "domestic"
            and r["assumption"] == "reference"
        ]
        for label in sorted({r["assumption"] for r in turnover}):
            rr = [
                r
                for r in turnover
                if r["municipality_code"] == focus
                and r["scenario"] == scenario
                and r["scope"] == "domestic"
                and r["assumption"] == label
            ]
            if rr:
                outcomes.append(
                    (
                        scenario,
                        label,
                        number(fsum(r["arrivals"] for r in reference) / len(reference), 1),
                        number(fsum(r["departures"] for r in reference) / len(reference), 1),
                        number(
                            fsum(r["assumed_independent_dwelling_takeup_equivalents"] for r in rr)
                            / len(rr),
                            1,
                        ),
                        number(
                            fsum(r["assumed_dwelling_release_equivalents"] for r in rr) / len(rr), 1
                        ),
                    )
                )
    compare = []
    for label in ("D", "F", family):
        r = item(
            stock, municipality_code=focus, scenario=label, assumption="reference", year=horizon
        )
        if r:
            compare.append(
                (
                    label,
                    number(r["population"]),
                    number(r["households"]),
                    number(r["occupied_change_from_2025"]),
                    number(r["cumulative_gross_new_construction"]),
                )
            )
    return [
        "# Retention and attraction",
        "",
        "Scenario D combines improved domestic arrival and departure "
        "components, with a large retention "
        "component relative to B. F solves for higher domestic arrivals "
        "while holding B departures fixed. "
        "Both approach the same 2040 population. Different age "
        "compositions can imply different household "
        "totals despite similar net migration.",
        "",
        *markdown_table(
            (
                "Scenario",
                "Residents",
                "Households",
                "Net occupied change",
                "Cumulative construction",
            ),
            compare,
        ),
        "",
        *markdown_table(
            (
                "Scenario",
                "Moving-group assumption",
                "Domestic arrivals/yr",
                "Domestic departures/yr",
                "Potential take-up equivalents/yr",
                "Potential release equivalents/yr",
            ),
            outcomes,
        ),
        "",
        "Turnover equivalents express the size of an assumed directional matching flow. They are "
        "neither observed households nor add-ons to dwelling requirements. Departing residents can "
        "leave an occupied dwelling behind. Arrivals can join existing "
        "households. Within-town moves, "
        "household dissolution and independent household formation events "
        "cannot be counted from these "
        "records. Births and deaths already change the projected population.",
        "",
        "Smaller single-person units and larger family dwellings could "
        "serve different mixes. Historical "
        "completions identify building type but do not identify who moved "
        "into each home. The cases "
        "therefore keep both building types open and provide no allocation "
        "ratio or tenure prescription.",
        "",
        "[Gross and scope-separated turnover](../exports/housing_retention_turnover.csv) · "
        "[Historical types and movements](housing-migration-calibration.md)",
    ]


def sensitivity_report(tables, focus, horizon):
    all_rows = tables["housing_sensitivity"]
    rows = []
    for scenario in ("B", "D", "F"):
        r0 = item(
            all_rows,
            municipality_code=focus,
            scenario=scenario,
            year=horizon,
            assumption="reference",
        )
        values = [
            r
            for r in all_rows
            if r["municipality_code"] == focus
            and r["scenario"] == scenario
            and r["year"] == horizon
        ]
        for r in values:
            if r["assumption"] == "reference":
                continue
            rows.append(
                (
                    scenario,
                    r["assumption"],
                    number(r["occupied_dwellings"] - r0["occupied_dwellings"]),
                    number(
                        r["cumulative_gross_new_construction"]
                        - r0["cumulative_gross_new_construction"]
                    ),
                    number(r["cumulative_losses"] - r0["cumulative_losses"]),
                )
            )
    commitments = [
        (r["project"], r["status"], "unknown")
        for r in tables["housing_commitment_evidence"]
        if r["municipality_code"] == focus
    ]
    return [
        "# Housing sensitivity and feasibility",
        "",
        "Contrasts below are against the reference housing assumptions for "
        "the same demographic trajectory. "
        "The combined contrasts describe selected conditional input sets. "
        "They do not provide confidence "
        "intervals or guarantee a lower or upper limit to observed demand.",
        "",
        *markdown_table(
            (
                "Demography",
                "Housing assumption",
                "Occupied delta in 2040",
                "Cumulative construction delta",
                "Cumulative loss delta",
            ),
            rows,
        ),
        "",
        "Household formation and sharing influence the occupied "
        "requirement. Reusable vacancies, released "
        "units, conversion and physical losses influence how much of that "
        "requirement is met by new "
        "construction. The opening stock bridge and reserve size carry separate uncertainty.",
        "",
        "## Documented project evidence",
        "",
        *markdown_table(
            ("Project", "Recorded evidence status", "Verified future units credited"), commitments
        ),
        "",
        "A sale, clearance contract or planning designation does not "
        "establish a committed dwelling "
        "delivery schedule. Prior site geometry and engineering "
        "constraints are outside this model's "
        "unit accounting. Before allocating demand spatially, establish "
        "usable vacant units, approved "
        "and funded commitments, demolition and conversion coverage, and feasible delivery timing.",
        "",
        "[Housing contrasts](../exports/housing_sensitivity.csv) · "
        "[Commitment evidence](../exports/housing_commitment_evidence.csv)",
    ]
