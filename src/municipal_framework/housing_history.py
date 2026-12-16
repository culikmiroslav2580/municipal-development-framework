"""Compile public census, dwelling and historical mobility evidence."""

import csv
import io
import json
from collections import defaultdict
from math import fsum
from pathlib import Path
from statistics import correlation
from zipfile import ZipFile

from municipal_framework.cz.city_demography import xlsx_cells
from municipal_framework.cz.demographic_sources import count, exact_age, select, unique_map
from municipal_framework.cz.projection_inputs import SEX_CODES
from municipal_framework.ingest import checksum

COMPLETIONS = ("completed_dwellings", "completed_dwellings_family", "completed_dwellings_apartment")


def csv_rows(path):
    with path.open(newline="", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def read_json(path):
    return json.loads(Path(path).read_bytes())


def named_snapshot(raw, manifest, entries):
    found = {name: read_json(manifest)[name] for name in entries}
    paths = {}
    for name, metadata in found.items():
        path = raw / "sha256" / metadata["sha256"]
        if not path.is_file() or checksum(path) != metadata["sha256"]:
            raise ValueError(f"Restore pinned housing observation {name}: {path.name}")
        paths[name] = path
    return paths, found


def band_of(age):
    if age < 80:
        start = age // 5 * 5
        return f"{start}_{start + 4}"
    return "80_plus"


def grouped_census_ages(path, codes):
    municipalities = defaultdict(dict)
    observations = unique_map(
        (code, SEX_CODES[sex], exact_age(label), count(value))
        for code, sex, label, value in select(
            path,
            "uzemi_kod",
            codes,
            ["pohlavi_kod", "vek_txt", "hodnota"],
            uzemi_cis=["43", "97"],
            ukaz_kod=["3162"],
            sldb_datum=["2021-03-26"],
            pohlavi_kod=list(SEX_CODES),
        )
        if exact_age(label) in range(101) or exact_age(label) == "total"
    )
    for (code, sex, age), value in observations.items():
        municipalities[code][sex, age] = value
    expected = {(sex, age) for sex in SEX_CODES.values() for age in (*range(101), "total")}
    result = {}
    for code, cells in municipalities.items():
        if cells.keys() != expected or None in cells.values():
            continue
        grouped = defaultdict(int)
        for sex in SEX_CODES.values():
            detailed = sum(cells[sex, a] for a in range(101))
            if detailed != cells[sex, "total"]:
                raise ValueError(
                    f"Census age profile does not reconcile to the total for {code}/{sex}"
                )
            for age in range(101):
                grouped[sex, band_of(age)] += cells[sex, age]
        result[code] = dict(grouped)
    return result


def national_households(ages, single_workbook, sharing_workbook):
    singles = xlsx_cells(single_workbook.read_bytes(), worksheet=2)
    sharing = xlsx_cells(sharing_workbook.read_bytes(), worksheet=2)
    if (singles.get("L3"), sharing.get("L3")) != ("Česká republika",) * 2:
        raise ValueError("Unexpected geography in official household profiles")
    if (singles.get("L2"), sharing.get("L2")) != ("44281",) * 2:
        raise ValueError("Unexpected reference date in official household profiles")
    groups = {}
    for row in range(8, 22):
        band = "80_plus" if row == 21 else singles[f"A{row}"].replace("–", "_")
        for sex, col in (("male", "C"), ("female", "I")):
            groups[sex, band] = int(singles[f"{col}{row}"])
    if sum(groups.values()) != int(singles["B7"]):
        raise ValueError("National one-person households do not reconcile")
    rates = {k: (groups[k] / n if k in groups else 0.0) for k, n in ages.items()}
    for key in groups:
        if key not in ages or not 0 <= rates[key] <= 1:
            raise ValueError("Incompatible national singleton rate denominators")
    shared, single, occupied = (int(sharing[f"{c}7"]) for c in ("J", "C", "B"))
    if shared + single != occupied or int(sharing["D7"]) != int(singles["B23"]):
        raise ValueError("National occupied dwelling tables do not reconcile")
    return rates, dict(
        national_occupied=occupied,
        national_shared_dwellings=shared,
        national_singles=int(singles["B7"]),
        national_singles_sharing=int(singles["B38"]),
        national_age_65_plus_singles=sum(
            v for (_, band), v in groups.items() if int(band[:2]) >= 65
        ),
    )


def census_records(codes, supplemental, household_baseline):
    items = {}
    for row in csv_rows(household_baseline):
        if row["municipality_code"] not in codes or row["concept"] in (
            "annual_completions",
            "RUIAN_method_break",
        ):
            continue
        key = row["municipality_code"], int(row["year"]), row["indicator"]
        items[key] = {**row, "year": key[1], "value": float(row["value"]) if row["value"] else None}
    old_path = supplemental["census_households_2011"]
    with ZipFile(old_path) as archive:
        members = [x for x in archive.namelist() if x.lower().endswith(".csv")]
        if len(members) != 1:
            raise ValueError("Unexpected 2011 household archive")
        with archive.open(members[0]) as member:
            for n, raw in enumerate(csv.DictReader(io.TextIOWrapper(member, encoding="cp1250")), 2):
                code = raw["uzkod"]
                if raw["uzcis"] == "43" and code in codes:
                    value = raw["vse10131"]
                    add_census(
                        items,
                        code,
                        2011,
                        "couple_households_without_dependent_children",
                        float(value) if value else None,
                        "census_households_2011",
                        f"{members[0]}:{n}:vse10131",
                    )
    source = "census_households_children_2021"
    couples = defaultdict(list)
    for r in csv_rows(supplemental[source]):
        if (
            r["uzemi_kod"] not in codes
            or r["uzemi_cis"] != "43"
            or r["typ_cis"] != "3303"
            or r["typ_kod"] != "14"
            or r["ukaz_kod"] != "2423"
            or r["sldb_datum"] != "2021-03-26"
        ):
            continue
        if r["deti_cis"] == "7600" and r["deti_kod"] == "0":
            add_census(
                items,
                r["uzemi_kod"],
                2021,
                "couple_households_without_dependent_children",
                int(r["hodnota"]),
                source,
                r["idhod"],
            )
        else:
            couples[r["uzemi_kod"]].append((r["deti_kod"], int(r["hodnota"]), r["idhod"]))
    for code, data in couples.items():
        if {r[0] for r in data} == {"1", "2", "00039999"} and len(data) == 3:
            add_census(
                items,
                code,
                2021,
                "households_one_complete_family_with_dependent_children",
                sum(v for _, v, _ in data),
                source,
                ";".join(k for _, _, k in data),
            )
    return items


def add_census(items, code, year, indicator, value, source, record):
    key = code, year, indicator
    if key in items:
        raise ValueError(f"Duplicate household observation: {key}")
    items[key] = dict(
        municipality_code=code,
        year=year,
        indicator=indicator,
        value=value,
        unit="count",
        status="observed" if value is not None else "unavailable",
        concept="usual_residence",
        source_id=source,
        source_record=record,
    )


def value(items, code, year, indicator):
    return items.get((code, year, indicator), {}).get("value")


def dwelling_stock_intervals(codes, census, panel):
    for code in codes:
        for first, last in ((2001, 2011), (2011, 2021)):
            opening = value(census, code, first, "dwellings_total")
            closing = value(census, code, last, "dwellings_total")
            years = [panel.get((code, y), {}) for y in range(first, last + 1)]
            complete = [r.get("completed_dwellings") for r in years[1:-1]]
            interior = fsum(complete) if None not in complete else None
            edges = (years[0].get("completed_dwellings"), years[-1].get("completed_dwellings"))
            upper = interior + fsum(edges) if interior is not None and None not in edges else None
            delta = closing - opening if closing is not None and opening is not None else None
            for y in (first, last):
                obs = [
                    value(census, code, y, i)
                    for i in ("dwellings_total", "dwellings_occupied", "dwellings_unoccupied")
                ]
                if None not in obs and obs[0] != obs[1] + obs[2]:
                    raise ValueError(f"Census dwelling occupancy does not reconcile for {code}/{y}")
            yield dict(
                municipality_code=code,
                opening_census_year=first,
                closing_census_year=last,
                opening_stock=opening,
                closing_stock=closing,
                observed_net_change=delta,
                opening_occupied=value(census, code, first, "dwellings_occupied"),
                closing_occupied=value(census, code, last, "dwellings_occupied"),
                opening_unoccupied=value(census, code, first, "dwellings_unoccupied"),
                closing_unoccupied=value(census, code, last, "dwellings_unoccupied"),
                completions_complete_calendar_years=interior,
                completions_timing_upper=upper,
                other_net_change_lower=delta - upper
                if upper is not None and delta is not None
                else None,
                other_net_change_upper=delta - interior
                if interior is not None and delta is not None
                else None,
                demolitions_observed=None,
                conversion_net_observed=None,
                changes_of_use_observed=None,
                residence_concept_break=first == 2001,
                territorial_break=any(r.get("territorial_break") for r in years),
                status="census_stock_change_and_unresolved_flow_residual",
            )


def migration_observations(codes, migration_path):
    indexed = {}
    for r in csv_rows(migration_path):
        if (
            r["geography"] not in codes
            or r["geographic_level"] != "municipality"
            or r["start_year"] != r["end_year"]
            or r["sex"] != "total"
        ):
            continue
        key = r["geography"], int(r["start_year"]), r["age_group"], r["scope"]
        if key in indexed:
            raise ValueError(f"Duplicate historical migration row {key}")
        indexed[key] = r
    return indexed


def historical_rows(codes, panel, moves, windows):
    for code in codes:
        for first, last in windows:
            years = list(range(first, last + 1))
            records = [panel.get((code, y), {}) for y in years]
            vol = {}
            for field in COMPLETIONS:
                obs = [r.get(field) for r in records]
                vol[field + "_observations"] = sum(x is not None for x in obs)
                vol[field] = fsum(obs) if None not in obs else None
            pops = [r.get("population_midyear") for r in records]
            exposure = fsum(pops) if None not in pops and all(p > 0 for p in pops) else None
            before, after = (
                panel.get((code, first - 1), {}).get("population"),
                records[-1].get("population"),
            )
            for scope in ("combined", "domestic", "international_remainder"):
                for age in ("total", "0_14", "15_64", "65_plus"):
                    counts = [moves.get((code, y, age, scope), {}) for y in years]
                    gross = {}
                    for direction in ("arrivals", "departures"):
                        observed = [float(r[direction]) for r in counts if r.get(direction)]
                        gross[direction] = fsum(observed) if len(observed) == len(years) else None
                        gross[f"{direction}_observations"] = len(observed)
                    yield dict(
                        municipality_code=code,
                        first_year=first,
                        last_year=last,
                        years=len(years),
                        scope=scope,
                        age_group=age,
                        **gross,
                        population_change=float(after - before)
                        if None not in (before, after)
                        else None,
                        **vol,
                        population_exposure=exposure,
                        completions_per_1000=vol[COMPLETIONS[0]] * 1000 / exposure
                        if exposure and vol[COMPLETIONS[0]] is not None
                        else None,
                        housing_method_break=any(r.get("housing_method_break") for r in records),
                        territorial_break=any(r.get("territorial_break") for r in records),
                        census_break=any(r.get("census_break") for r in records),
                    )


def lag_associations(codes, panel, moves, *, first_year=2011, last_year=2024):
    for code in codes:
        for scope, _default_first in (("combined", 2011), ("domestic", 2021)):
            for lag in (-1, 0, 1, 2):
                for outcome in ("arrivals", "departures", "net"):
                    pairs = []
                    for year in range(first_year, last_year + 1):
                        outcome_year = year + lag
                        then = panel.get((code, year), {})
                        future = panel.get((code, outcome_year), {})
                        dwelling, base = (
                            then.get("completed_dwellings"),
                            then.get("population_midyear"),
                        )
                        exposure = future.get("population_midyear")
                        observed = moves.get((code, outcome_year, "total", scope), {})
                        if (
                            not first_year <= outcome_year <= last_year
                            or dwelling is None
                            or base is None
                            or base <= 0
                            or exposure is None
                            or exposure <= 0
                            or then.get("territorial_break")
                            or future.get("territorial_break")
                            or then.get("housing_method_break")
                            or future.get("housing_method_break")
                            or outcome not in observed
                            or observed.get(outcome) is None
                        ):
                            continue
                        pairs.append(
                            (
                                int(year),
                                float(dwelling / base) * 1000,
                                float(observed[outcome]) / float(exposure) * 1000,
                            )
                        )
                    x, y = ([r[1] for r in pairs], [r[2] for r in pairs])
                    result = (
                        correlation(x, y)
                        if len(x) >= 5 and len(set(x)) > 1 and len(set(y)) > 1
                        else None
                    )
                    yield dict(
                        municipality_code=code,
                        scope=scope,
                        outcome=outcome,
                        migration_lag=lag,
                        n=len(pairs),
                        period_first_year=first_year,
                        period_last_year=last_year,
                        construction_years=";".join(str(r[0]) for r in pairs),
                        pearson=result,
                        status="descriptive" if result is not None else "insufficient_pairs",
                    )
