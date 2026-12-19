"""Reproducible municipal labour-market pilot using pinned ÚPSVaR workbooks."""

import argparse
import hashlib
import json
from decimal import ROUND_HALF_UP, Decimal
from importlib.resources import files
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook

MONTHS = tuple(f"2025-{month:02}" for month in range(1, 13))
HEADER = (
    "Okres                               Obec",
    None,
    "Stav UoZ ku koncu mesiaca",
    "z toho ",
    None,
    None,
    "Počet nedisponibilných UoZ",
    "OPV",
    "Počet disponibilných UoZ v PV",
    "PU (v %)",
    "PDU (v %)",
)


def ratio(numerator, denominator):
    if denominator <= 0:
        raise ValueError("Non-positive OPV")
    return float(
        (Decimal(numerator) * 100 / denominator).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    )


def count(value):
    if type(value) is not int or value < 0:
        raise ValueError("Invalid or missing count")
    return value


def indicators(row):
    total, disability, minors, graduates, unavailable, opv, available = map(count, row[2:9])
    if max(disability, minors, graduates, unavailable + available) > total:
        raise ValueError("Inconsistent counts")
    pu, pdu = row[9:11]
    if type(pu) not in (int, float) or not 0 <= pu <= 100:
        raise ValueError("Invalid published PU")
    if type(pdu) not in (int, float) or pdu != ratio(available, opv):
        raise ValueError("PDU does not reconcile")
    return dict(
        registered=total,
        unavailable=unavailable,
        opv=opv,
        available_pv=available,
        pu_reported_pct=pu,
        pdu_pct=pdu,
    )


def district_rows(sheet, month, municipality_names):
    rows = iter(sheet.values)
    headers = [next(rows) for _ in range(9)]
    if headers[5][0] != f"Obdobie: {month.replace('-', '/')}":
        raise ValueError("Wrong reporting period")
    if tuple(headers[7]) != HEADER:
        raise ValueError("Changed column layout")
    district = None
    results = {}
    finished = False
    for row in rows:
        if row[0] is not None:
            district = row[0]
        if district != "Prievidza":
            if results:
                finished = True
            continue
        if finished or row[1] in results:
            raise ValueError("Repeated district or municipality")
        results[row[1]] = indicators(row)
    if set(results) != set(municipality_names):
        raise ValueError("Changed district municipality coverage")
    return results


def workbook_month(raw, month, names):
    workbook = load_workbook(BytesIO(raw), read_only=True, data_only=True)
    try:
        total = district_rows(workbook["Tab01_3"], month, names)
        women = district_rows(workbook["Tab02_zeny_4"], month, names)
        for name in names:
            for field in ("registered", "unavailable", "opv", "available_pv"):
                if women[name][field] > total[name][field]:
                    raise ValueError("Women exceed all persons")
        city = total["Handlová"]
        aggregate = {
            field: sum(row[field] for row in total.values())
            for field in ("registered", "unavailable", "opv", "available_pv")
        }
        aggregate["pdu_pct"] = ratio(aggregate["available_pv"], aggregate["opv"])
        return dict(
            handlova=city,
            handlova_women=women["Handlová"],
            district_municipality_aggregate=aggregate,
            pdu_gap_pp=round(city["pdu_pct"] - aggregate["pdu_pct"], 2),
        )
    finally:
        workbook.close()


def review(directory, manifest):
    observations = []
    missing = []
    for month in MONTHS:
        entry = manifest["months"].get(month)
        file = directory / f"{month}.xlsx"
        if entry is None or not file.is_file():
            missing.append(month)
            observations.append(dict(month=month, status="unavailable", values=None))
            continue
        raw = file.read_bytes()
        if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
            raise ValueError(f"Changed workbook: {month}")
        observations.append(
            dict(
                month=month,
                status="observed",
                values=workbook_month(raw, month, manifest["municipalities"]),
            )
        )
    return dict(
        method="labour-sk/1.0.0",
        municipality="513997",
        district="Prievidza",
        period="2025",
        status="partial" if missing else "pass",
        missing_months=missing,
        observations=observations,
        scope="Registered jobseekers; no employment or causal estimate",
        sources=manifest,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    args = parser.parse_args()
    manifest = json.loads(
        files("municipal_framework").joinpath("assets", "sk-labour-2025.json").read_bytes()
    )
    print(json.dumps(review(args.inputs, manifest), sort_keys=True, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
