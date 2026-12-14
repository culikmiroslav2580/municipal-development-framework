"""Read the pinned ČSÚ demographic schemas without inferring missing values."""

import re

import polars as pl

AGES = range(101)
BANDS = {"total": range(101), "0_14": range(15), "15_64": range(15, 65), "65_plus": range(65, 101)}
CENSUS_DATE = "2021-03-26"
SEX = {"0": "total", "1": "male", "2": "female"}


def select(path, geographic, places, columns, **filters):
    data = pl.scan_csv(path, infer_schema=False).filter(pl.col(geographic).is_in(places))
    for field, values in filters.items():
        data = data.filter(pl.col(field).is_in(values))
    return data.select(geographic, *columns).collect().iter_rows()


def unique_map(rows):
    result = {}
    for *key, value in rows:
        key = tuple(key)
        if key in result:
            raise ValueError(f"Duplicate statistical observation {key}")
        result[key] = value
    return result


def numeric(value):
    return float(value) if value is not None else None


def count(value, *, signed=False):
    if value is None:
        return None
    if not re.fullmatch(r"-?\d+", value) or (not signed and int(value) < 0):
        raise ValueError(f"Invalid event or population count {value!r}")
    return int(value)


def total(values):
    values = list(values)
    return sum(values) if values and all(value is not None for value in values) else None


def exact_age(label):
    if label is None or label == "Celkem":
        return "total"
    if label.startswith("100 a více"):
        return 100
    match = re.fullmatch(r"(\d+)(?: (?:let|rok|roky))?", label)
    return int(match[1]) if match else "unknown"


def read_population(
    paths, places, regions, *, census_codes, last_year=2025, census_date=CENSUS_DATE
):
    broad = {"VEKC": "total", "VEK014": "0_14", "VEK1564": "15_64", "VEK65AV": "65_plus"}
    rows = select(
        paths["OBY02E"],
        "UZ01234596C",
        places,
        ["IndicatorType", "CasRB", "POHL2", "VekSkupZakl", "Hodnota"],
    )
    municipal = unique_map(
        (code, int(year), indicator, SEX.get(sex, "unknown"), broad[age], count(value))
        for code, indicator, year, sex, age, value in rows
        if int(year) <= last_year
    )
    rows = select(
        paths["OBY02B"],
        "UZ01234B",
        regions,
        ["IndicatorType", "CasRB", "POHL2", "Věk (roky)", "Hodnota"],
    )
    regional = unique_map(
        (code, int(year), indicator, SEX.get(sex, "unknown"), exact_age(age), count(value))
        for code, indicator, year, sex, age, value in rows
        if int(year) <= last_year
    )
    rows = select(
        paths["ql_csu_population_age"],
        "uzemi_kod",
        census_codes,
        ["pohlavi_kod", "vek_txt", "hodnota"],
        uzemi_cis=["43"],
        ukaz_kod=["3162"],
        sldb_datum=[census_date],
    )
    census = unique_map(
        (code, SEX.get(sex or "0", "unknown"), exact_age(age), count(value))
        for code, sex, age, value in rows
    )
    return municipal, regional, census
