"""Interpretable diagnostics for the autonomous demographic scenarios."""

from statistics import median

from municipal_framework.cohort_model import BAND_CELLS
from municipal_framework.cohort_reconstruction import profiles
from municipal_framework.projection import AGE_BANDS, CELLS, SEXES, census_shape, within_margins


def jump_off(annual, projections, code, closing):
    result, flags = {}, []
    for row in projections:
        if int(row["reference_date"][:4]) != closing + 1:
            continue
        scenario = row["scenario"]
        result[scenario] = {}
        for field in ("births", "deaths"):
            observed = {
                year: annual.get((code, year), {}).get(field)
                for year in range(closing - 4, closing + 1)
            }
            available = [value for value in observed.values() if value is not None]
            last = observed[closing]
            model = row[field]
            pct = 100 * (model - last) / last if last else None
            outside = bool(available and not min(available) <= model <= max(available))
            flagged = outside or (pct is not None and abs(pct) > 10)
            result[scenario][field] = {
                "observed_latest": last,
                "observed_latest_year": closing,
                "observed_window": observed,
                "projected_first_year": model,
                "difference": model - last if last is not None else None,
                "difference_pct": pct,
                "outside_recent_range": outside,
                "relative_threshold_pct": 10,
                "flagged": flagged,
            }
            if flagged:
                flags.append(f"jump_off/{scenario}/{field}")
    return result, flags


def migration_context(panel, code, closing):
    """Report outlier signals and changes in levels, not inferred dates or causes."""
    totals = {
        year: (row["immigration"], row["emigration"])
        for (area, year), row in sorted(panel.items())
        if area == code
        and year <= closing
        and row["immigration"] is not None
        and row["emigration"] is not None
    }
    signals = []
    for year in totals:
        if not all(y in totals for y in range(year - 5, year)):
            continue
        for direction, index in (("arrivals", 0), ("departures", 1)):
            history = [totals[y][index] for y in range(year - 5, year)]
            center = median(history)
            mad = median(abs(n - center) for n in history)
            # Absolute floor prevents isolated events in tiny municipalities dominating the screen.
            threshold = max(5, 0.30 * center, 3 * 1.4826 * mad)
            difference = totals[year][index] - center
            if abs(difference) > threshold:
                signals.append(
                    {
                        "year": year,
                        "direction": direction,
                        "observed": totals[year][index],
                        "prior_median": center,
                        "screening_threshold": threshold,
                    }
                )
    return totals, signals


def age_diagnostics(path, code, orp, donor, margins, closing):
    """Compare same-date census age shares, then offer a separate stock sensitivity."""
    diagnostics = {
        "opening_status": "reconstructed_annual_ages",
        "validation_status": "census_detail_unavailable",
        "source": "ql_csu_population_age",
        "concept": "Census usual residence, 2021-03-26; annual opening remains separate",
    }
    if path is None or closing < 2022:
        return diagnostics, None
    census = profiles(path)
    local, regional = census.get(("43", code)), census.get(("65", orp))
    if local is None or regional is None:
        return diagnostics, None
    # Compare against a same-day ORP-minus-target profile using the census margins.
    peer = {k: regional[k] - local[k] for k in CELLS}
    if (
        any(v < 0 for v in peer.values())
        or any(not sum(peer[k] for k in cells) for cells in BAND_CELLS)
        or any(
            not sum(peer[sex, age] for age in ages) for sex in SEXES for ages in AGE_BANDS.values()
        )
    ):
        diagnostics["validation_status"] = "disjoint_orp_census_unavailable"
        return diagnostics, None
    local_margins = {
        (sex, band): sum(local[sex, age] for age in ages)
        for sex in SEXES
        for band, ages in AGE_BANDS.items()
    }
    reconstructed = within_margins(local_margins, peer)
    bands = []
    total = sum(local.values())
    if not total:
        return diagnostics, None
    for start in range(0, 101, 5):
        cells = [(s, a) for s in SEXES for a in range(start, min(start + 5, 101))]
        observed = sum(local[k] for k in cells)
        model = sum(reconstructed[k] for k in cells)
        bands.append(
            {
                "first_age": start,
                "last_age": min(start + 4, 100),
                "observed": observed,
                "reconstructed": model,
                "difference_people": model - observed,
                "difference_pp": 100 * (model - observed) / total,
            }
        )
    diagnostics.update(
        validation_status="compared_same_date_excluding_target_from_orp",
        census_population=total,
        age_band_differences=bands,
        single_age_reallocation_share=(
            sum(abs(local[k] - reconstructed[k]) for k in CELLS) / (2 * total)
        ),
    )
    aged = census_shape(local, donor, closing - 2021, 77)
    diagnostics["alternative_opening_method"] = "shifted_municipal_census_constrained_to_margins"
    return diagnostics, within_margins(margins, aged)
