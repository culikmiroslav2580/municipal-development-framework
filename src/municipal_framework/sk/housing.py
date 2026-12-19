"""Offline Handlová pilot. Lexicon 2021 IV, not a vacancy or demand estimate."""

import argparse
import csv
import hashlib
import io
import json
import re
from pathlib import Path

URL = "https://www.scitanie.sk/storage/app/media/dokumenty/SLO2021IV.csv"
SHA = "a66f163401e9a55e6f785fb5dadbe8e1b72b5923b6616f0ec6a2289acdbbb46b"
PARTS = {"403120": "Handlová", "406338": "Morovno", "406867": "Nová Lehota"}
FIELDS = {"occupied_houses": 20, "occupied_flats": 21, "census_households_sp": 26}


def count(token):
    if not re.fullmatch(r"[0-9]+(?: [0-9]{3})*", token):
        raise ValueError("Missing or invalid count")
    return int(token.replace(" ", ""))


def summarize(rows):
    records = {}
    for row in rows:
        if len(row) < 33 or row[29] != "513997":
            continue
        level = row[32]
        if level == "základná sídelná jednotka":
            continue
        if row[2:4] != ["Prievidza", "Handlová"] or row[31]:
            raise ValueError("Incompatible territory")
        if level == "obec" and not row[30] and not row[4]:
            code = "513997"
        elif level == "časť obce" and PARTS.get(row[30]) == row[4]:
            code = row[30]
        else:
            raise ValueError("Unexpected level or part")
        if code in records:
            raise ValueError("Duplicate territory")
        records[code] = dict(
            name=row[4] or row[3],
            level=level,
            record=row[0],
            **{k: count(row[i]) for k, i in FIELDS.items()},
        )
    if set(records) != {"513997", *PARTS}:
        raise ValueError("Incomplete coverage")
    for field in FIELDS:
        if sum(records[k][field] for k in PARTS) != records["513997"][field]:
            raise ValueError(f"Part totals disagree for {field}")
    return records


def audit(raw):
    if hashlib.sha256(raw).hexdigest() != SHA:
        raise ValueError("Unexpected Lexicon IV edition")
    rows = csv.reader(io.StringIO(raw.decode("cp1250")), delimiter=";")
    next(rows)
    return dict(
        contract="sk-housing-pilot/v1",
        year=2021,
        status="partial",
        source=URL,
        sha256=SHA,
        columns={k: v + 1 for k, v in FIELDS.items()},
        records=summarize(rows),
        unavailable=["vacancy", "construction", "geometry", "demand"],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    try:
        result = audit(args.csv.read_bytes())
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
