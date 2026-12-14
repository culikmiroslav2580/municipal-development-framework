"""Reproduce the national benchmark from two official PDF transcriptions."""

import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path
from statistics import quantiles

from municipal_framework.ingest import checksum

STOCKS = ("population", "men", "women")
FIELDS = (
    "municipality_code",
    "municipality",
    "district_code",
    *STOCKS,
    "average_age",
    "source_page",
)
STEM = "municipality_population_2025-01-01"
LEXICON = "municipality_lexicon_2025"
DWELLINGS = "dwellings_2015_2024"
HOUSING = (DWELLINGS, "dwellings_family_2015_2024", "dwellings_apartment_2015_2024")
LEXICON_VALUES = ("area_hectares", "age_0_14", "age_65_plus", *HOUSING)
METRICS = (
    "population",
    "average_age",
    "age_0_14_pct",
    "age_15_64_pct",
    "age_65_plus_pct",
    "age_dependency_pct",
    "annualized_completions_per_1000_end_2024",
)


def verified_csv(directory, stem):
    source = directory / f"{stem}.csv"
    metadata = directory / f"{stem}.provenance.json"
    provenance = json.loads(metadata.read_text(encoding="utf-8"))
    if checksum(source) != provenance["csv_sha256"]:
        raise ValueError(f"{stem}: transcription checksum mismatch")
    return source, provenance


def load_population(directory):
    source, provenance = verified_csv(directory, STEM)
    totals = Counter()
    municipalities = {}
    with source.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError("Unexpected municipality reference schema")
        for raw in reader:
            code = raw["municipality_code"]
            if not re.fullmatch(r"[0-9]{6}", code) or code in municipalities:
                raise ValueError(f"Invalid or duplicate municipality code {code!r}")
            counts = {field: int(raw[field]) for field in STOCKS}
            age = float(raw["average_age"]) if raw["average_age"] else None
            if (
                min(counts.values()) < 0
                or counts["population"] != counts["men"] + counts["women"]
                or (age is not None and not 0 <= age <= 125)
            ):
                raise ValueError(f"Impossible values for municipality {code}")
            municipalities[code] = {
                **raw,
                **counts,
                "average_age": age,
                "source_page": int(raw["source_page"]),
            }
            totals.update(counts)
    expected = provenance["reconciliation"]
    if len(municipalities) != expected["municipalities"] or any(
        totals[field] != expected[field] for field in STOCKS
    ):
        raise ValueError("Municipality reference totals disagree with the ČSÚ yearbook")
    return municipalities, provenance


def merge_lexicon(directory, municipalities):
    source, provenance = verified_csv(directory, LEXICON)
    totals = Counter()
    seen = set()
    with source.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != (
            "municipality_code",
            "population",
            *LEXICON_VALUES,
            "source_page",
        ):
            raise ValueError("Unexpected Small Lexicon schema")
        for raw in reader:
            code = raw["municipality_code"]
            if code not in municipalities or code in seen:
                raise ValueError(f"Unknown or duplicate Small Lexicon municipality {code}")
            seen.add(code)
            municipality = municipalities[code]
            population = int(raw["population"])
            if municipality["population"] != population:
                raise ValueError(f"Population differs between official tables for {code}")
            values = {field: int(raw[field]) for field in LEXICON_VALUES[:3]}
            values.update(
                {field: None if raw[field] == "-" else int(raw[field]) for field in HOUSING}
            )
            if any(value < 0 for value in values.values() if value is not None):
                raise ValueError(f"Negative Small Lexicon count for {code}")
            children, older = values["age_0_14"], values["age_65_plus"]
            working = population - children - older
            known_components = sum(values[field] or 0 for field in HOUSING[1:])
            if working < 0 or known_components > (values[DWELLINGS] or 0):
                raise ValueError(f"Inconsistent Small Lexicon counts for {code}")
            totals.update({field: value for field, value in values.items() if value is not None})
            totals["population"] += population
            municipality.update(values)
            municipality.update(
                lexicon_source_page=int(raw["source_page"]),
                age_15_64=working,
                age_0_14_pct=100 * children / population if population else None,
                age_15_64_pct=100 * working / population if population else None,
                age_65_plus_pct=100 * older / population if population else None,
                age_dependency_pct=100 * (children + older) / working if working else None,
                annualized_completions_per_1000_end_2024=(
                    100 * values[DWELLINGS] / population
                    if population and values[DWELLINGS] is not None
                    else None
                ),
            )
    if seen != municipalities.keys() or any(
        totals[field] != expected
        for field, expected in provenance["reconciliation"]["totals"].items()
    ):
        raise ValueError("Small Lexicon counts disagree with independent ČSÚ totals")
    return provenance


def benchmark(directory, focus, minimum=5000, maximum=15000):
    municipalities, provenance = load_population(directory)
    lexicon = merge_lexicon(directory, municipalities)
    municipality = municipalities[focus]
    peers = [
        row
        for code, row in municipalities.items()
        if code != focus and minimum <= row["population"] <= maximum
    ]
    metrics = {}
    for field in METRICS:
        values = [row[field] for row in peers if row[field] is not None]
        quartiles = (
            quantiles(values, n=4, method="inclusive")
            if len(values) > 1
            else [next(iter(values), None)] * 3
        )
        metrics[field] = {
            "focus_value": municipality[field],
            "observed_peer_count": len(values),
            "peer_q1": quartiles[0],
            "peer_median": quartiles[1],
            "peer_q3": quartiles[2],
        }

    return {
        "reference_date": provenance["reference_date"],
        "focus": municipality,
        "peer_population_range_inclusive": [minimum, maximum],
        "peer_count": len(peers),
        "metrics": metrics,
        "peers": peers,
        "provenance": {"population": provenance, "small_lexicon": lexicon},
        "housing_rate_definition": (
            "2015–2024 completions divided by ten and by end-2024 population, times 1,000"
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--research-dir", type=Path, default=Path("research"))
    parser.add_argument("--out", type=Path, help="Defaults to standard output")
    parser.add_argument("--code", required=True)
    args = parser.parse_args()
    rendered = (
        json.dumps(benchmark(args.research_dir, args.code), ensure_ascii=False, indent=2) + "\n"
    )
    if args.out:
        args.out.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
