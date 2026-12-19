"""Reproducible municipality-only housing indicators and conditional scenarios."""

import csv
import hashlib
import io
import json
import re
from importlib.resources import files

from .housing import audit, count

YEARS = (2021, 2011, 2001, 1991, 1980, 1970)


def history(raw, baseline):
    rows = csv.reader(io.StringIO(raw.decode("cp1250")), delimiter=";")
    header = next(rows)
    matches = [r for r in rows if r[-2:] == ["513997", "mesto"]]
    if len(matches) != 1 or matches[0][1] != "Handlová":
        raise ValueError("Invalid city")
    row = matches[0]
    stock = {}
    for i, year in enumerate(YEARS):
        column = 4 + 3 * i
        if header[column].split() != ["Byty", str(year)]:
            raise ValueError("Wrong census column")
        stock[year] = count(row[column])
    if stock[2021] != baseline:
        raise ValueError("Lexicon mismatch")
    return dict(
        record=row[0],
        flats_as_reported=stock,
        comparability="unverified",
        annual_completions=None,
        vacancy=None,
    )


def annual_flow(rows):
    """Validated single-series supplement, never inferred from stock differences."""
    observations = {}
    for row in rows:
        year = row["year"]
        value = row["completed_flats"]
        if (
            row["municipality"] != "513997"
            or type(year) is not int
            or not 1970 <= year <= 2025
            or year in observations
            or not row["selector"].strip()
            or (value is not None and (type(value) is not int or value < 0))
        ):
            raise ValueError("Invalid or duplicate completion")
        observations[year] = dict(count=value, selector=row["selector"], method_review=year >= 2025)
    return observations


def demand(text):
    rows = re.findall(r"^\| (20\d\d) \| (\d+) \| (\d+) \| (\d+) \|$", text, re.M)
    if [int(row[0]) for row in rows] != list(range(2026, 2041)):
        raise ValueError("Incomplete projection")
    result = []
    for year, *numbers in rows:
        a, b, c = map(int, numbers)
        if not a >= b >= c > 0:
            raise ValueError("Invalid population scenario")
        for label, n in zip(("lower_loss", "reference", "higher_loss"), (a, b, c), strict=True):
            for tenths in (20, 25, 30):
                result.append(
                    dict(
                        year=int(year),
                        scenario=label,
                        population=n,
                        persons_per_flat_tenths=tenths,
                        flats=(10 * n + tenths - 1) // tenths,
                    )
                )
    return result


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(name, raw):
    if name.endswith(".json"):
        data = json.loads(raw)
        data.pop("timeStamp", None)
        return json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    if name.endswith(".gml"):
        return re.sub(rb' timeStamp="[^"]+"', b"", raw, count=1)
    return raw


def run(folder, flow=None, expected=None):
    from .housing_space import spatial

    pins = json.loads(files("municipal_framework").joinpath("assets/sk-housing.json").read_bytes())

    def read(name):
        raw = (folder / name).read_bytes()
        if digest(canonical(name, raw)) != pins[name]["content_sha256"]:
            raise ValueError(f"Unexpected edition: {name}")
        return raw

    census = audit(read("SLO2021IV.csv"))
    city = census["records"]["513997"]
    result = dict(
        contract="sk-housing/v1",
        status="partial",
        municipality="513997",
        census_2021=census["records"],
        sources=pins,
        history=history(read("SLO2021II.csv"), city["occupied_flats"]),
        illustrative_demand=demand(read("PHASE_2_PROJECTION.md").decode()),
        spatial=spatial(read, pins),
        construction_gap=None,
    )
    if flow is not None:
        raw = flow.read_bytes()
        if digest(raw) != expected:
            raise ValueError("Unexpected flow edition")
        data = json.loads(raw)
        if not data["source"].startswith("https://") or not data["rows"]:
            raise ValueError("Missing completion evidence")
        result["supplement"] = dict(
            source=data["source"],
            sha256=expected,
            status="user_supplied",
            annual_completions=annual_flow(data["rows"]),
        )
    result["fingerprint"] = digest(json.dumps(result, sort_keys=True).encode())
    return result


def cli(args):
    try:
        if bool(args.flow) != bool(args.flow_sha256):
            raise ValueError("Provide both flow and SHA-256")
        result = run(args.inputs, args.flow, args.flow_sha256)
        with args.out.open("x", encoding="utf-8") as file:
            json.dump(result, file, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False)
            file.write("\n")
    except (FileNotFoundError, ImportError) as exc:
        print(json.dumps(dict(status="unavailable", reason=str(exc))))
        return 7
    except (ValueError, TypeError, KeyError, OSError, csv.Error) as exc:
        print(json.dumps(dict(status="invalid", reason=str(exc))))
        return 6
    print(json.dumps(dict(status=result["status"], fingerprint=result["fingerprint"])))
    return 5
