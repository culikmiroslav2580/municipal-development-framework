"""Evaluate fixed cohort scenarios from information dated at or before each origin."""

from statistics import median

from polars.exceptions import PolarsError

from municipal_framework.cz.demography_model import calculate


def evaluate(paths, municipality, panel, closing, broad):
    """Retrospective origin splits on revised observations, not a vintage forecast archive."""
    code = municipality["code"]
    outcomes, skipped = [], []
    # The opening alternative uses a census release from after older origins.
    # Exclude it at every origin to keep the tested model specification comparable.
    paths = {key: value for key, value in paths.items() if key != "ql_csu_population_age"}
    for year in (closing - 10, closing - 6, closing - 3):
        origin_row = panel.get((code, year), {})
        if (
            origin_row.get("population") is None
            or origin_row.get("orp") != municipality["orp_name"]
        ):
            skipped.append({"origin": year, "reason": "Missing same-ORP opening observation"})
            continue
        training = {key: row for key, row in panel.items() if key[1] <= year}
        training_age = {key: value for key, value in broad.items() if key[1] <= year}
        try:
            predictions, groups, _, _ = calculate(
                paths, municipality, training, year, year + 3, training_age
            )
        except (ValueError, KeyError, PolarsError) as error:
            skipped.append({"origin": year, "reason": str(error)})
            continue
        stock = origin_row["population"]
        reference = [
            (training[code, y]["population"] - training[code, y - 1]["population"])
            for y in range(year - 4, year + 1)
            if training.get((code, y), {}).get("population") is not None
            and training.get((code, y - 1), {}).get("population") is not None
            and not (training[code, y]["territorial_break"] or training[code, y]["census_break"])
        ]
        for horizon in (1, 2, 3):
            target = year + horizon
            actual = panel.get((code, target), {})
            if actual.get("population") is None:
                continue
            boundary_break = any(
                panel.get((code, y), {}).get("territorial_break")
                for y in range(year + 1, target + 1)
            )
            candidates = [
                ("persistence", "population", stock),
                *(
                    [("median_stock_change", "population", stock + horizon * median(reference))]
                    if reference
                    else []
                ),
            ]
            for row in predictions:
                if row["reference_date"] != f"{target}-12-31":
                    continue
                scenario = row["scenario"]
                candidates.extend(
                    (scenario, metric, row[export])
                    for metric, export in (
                        ("population", "closing_population"),
                        ("births", "births"),
                        ("deaths", "deaths"),
                    )
                )
            for row in groups:
                if (
                    row["reference_date"] == f"{target}-12-31"
                    and row["age_group"] == "age_65_plus"
                    and row["sex"] == "all"
                ):
                    candidates.append((row["scenario_or_method"], "age_65_plus", row["population"]))
            for scenario, metric, prediction in candidates:
                observed = actual.get(metric)
                if observed is not None:
                    outcomes.append(
                        {
                            "municipality_code": code,
                            "origin": year,
                            "evaluation_year": target,
                            "horizon": horizon,
                            "scenario": scenario,
                            "metric": metric,
                            "forecast": prediction,
                            "observed": observed,
                            "signed_error": prediction - observed,
                            "absolute_error": abs(prediction - observed),
                            "evaluation_territorial_break": boundary_break,
                            "evaluation_census_break": any(
                                panel.get((code, y), {}).get("census_break")
                                for y in range(year + 1, target + 1)
                            ),
                        }
                    )
    return outcomes, {
        "skipped_origins": skipped,
        "training_cutoff": "Inputs and observations reference-dated through each origin only",
        "vintage_limit": "Latest pinned releases can retrospectively revise the observations",
        "census_detail": "Excluded for this validation across all origins",
        "scenario_selection": "All feasible predeclared scenarios; evaluation years held out",
    }
