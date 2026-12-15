"""Public-source discovery and parsing for Czech municipal finance."""

import csv
import json
import math
import re
from importlib.resources import files

from municipal_framework.cz import normalize
from municipal_framework.cz.demography_sources import identify

FIRST_MONITOR_YEAR = 2010
CPI_INDICATOR = "6134J06"
POPULATION_INDICATOR = "2406K2"
POPULATION_OPENING_INDICATOR = "2406P"
POPULATION_REFERENCE_DATE = "12-31"


def catalogue(first, last):
    raw = json.loads(
        files("municipal_framework")
        .joinpath("schemas/cz-finance-sources.json")
        .read_text(encoding="utf-8")
    )
    sources = raw["sources"]
    templates = {
        key: sources.pop(key) for key in ("monitor_finm_{year}", "monitor_rozv_{year}")
    }
    for year in range(first, last + 1):
        for prefix, spec in templates.items():
            sources[f"{prefix.removesuffix('_{year}')}_{year}"] = {
                **spec,
                "url": spec["url"].format(year=year),
                "reference_period": [year, year],
            }
    return sources


def identify_municipality(path, query, district, year):
    territories = normalize.territory_years(path, year, year)
    return identify(territories, query, district, year)


def load_cpi(path, years):
    """Read the annual average CPI series in percent for the requested years."""
    years = sorted(set(years))
    wanted = set(years)
    values = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"IndicatorType", "CASRMX", "Uz0", "Hodnota"}
        if reader.fieldnames is None or not required <= set(reader.fieldnames):
            raise ValueError("Unexpected ČSÚ CPI schema")
        for row in reader:
            if row["IndicatorType"] != CPI_INDICATOR or row["Uz0"] != "CZ":
                continue
            period = row["CASRMX"].strip()
            if not re.fullmatch(r"[0-9]{4}", period):
                continue
            year = int(period)
            if year not in wanted:
                continue
            try:
                value = float(row["Hodnota"])
            except ValueError as error:
                raise ValueError(f"Invalid CPI value for {year}: {row['Hodnota']!r}") from error
            if not math.isfinite(value) or value <= -100:
                raise ValueError(f"Invalid CPI value for {year}: {value}")
            if year in values and values[year] != value:
                raise ValueError(f"Conflicting CPI values for {year}")
            values[year] = value
    missing = [year for year in years if year not in values]
    if missing:
        raise ValueError(f"Missing CPI years: {missing}")
    return values


def load_population_table(path, years, *, indicator=POPULATION_INDICATOR):
    """Read total-sex municipal population stocks for all municipalities."""
    wanted = set(years)
    values = {}
    required = {"IndicatorType", "POHL2", "UZ01234596C", "CasR", "Hodnota"}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None or not required <= set(reader.fieldnames):
            raise ValueError("Unexpected ČSÚ population schema")
        for row in reader:
            if row["IndicatorType"] != indicator or row["POHL2"] != "0":
                continue
            code = row["UZ01234596C"].strip()
            if not re.fullmatch(r"[0-9]{6}", code):
                continue
            period = row["CasR"].strip()
            if not re.fullmatch(r"[0-9]{4}", period):
                continue
            year = int(period)
            if year not in wanted:
                continue
            raw = row["Hodnota"].strip()
            if not re.fullmatch(r"[0-9]+", raw):
                raise ValueError(f"Invalid population value for {code}/{year}: {raw!r}")
            value = int(raw)
            by_year = values.setdefault(code, {})
            if year in by_year and by_year[year] != value:
                raise ValueError(f"Conflicting population values for {code}/{year}")
            by_year[year] = value
    return values


def load_opening_population_table(path, years):
    """Read ČSÚ total-sex municipal opening stocks at 1 January."""
    return load_population_table(path, years, indicator=POPULATION_OPENING_INDICATOR)


def load_population(path, municipality_code, years):
    """Read ČSÚ total-sex municipal closing stock at 31 December for each year."""
    table = load_population_table(path, years)
    return table.get(municipality_code, {})


def municipality_directory(path, first, last):
    """Return official municipality names and assignments across the requested years."""
    territories = normalize.territory_years(path, first, last)
    directory = {}
    latest = {}
    for (code, year), (name, district, orp) in sorted(territories.items()):
        entry = directory.setdefault(
            code,
            {"code": code, "name": name, "district": district, "orp_name": orp, "years": []},
        )
        entry["years"].append(year)
        if year >= latest.get(code, -1):
            entry.update(name=name, district=district, orp_name=orp)
            latest[code] = year
    for entry in directory.values():
        entry["years"] = sorted(set(entry["years"]))
    return directory
