"""Reproduce the published ZaD 4 design rows from the pinned proposal PDF."""

import argparse
import hashlib
import json
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from pypdf import PdfReader

from municipal_framework.sk.plan_review import network_inputs, proposed

ROOT = Path(__file__).resolve().parents[1]


def verify(archive_path, evidence):
    pins = json.loads((ROOT / "src/municipal_framework/assets/sk-zad4.json").read_text())
    name = next(name for name in pins["members"] if "sprievodna" in name)
    with ZipFile(archive_path) as archive:
        if archive.namelist().count(name) != 1:
            raise ValueError("Missing or repeated source PDF")
        raw = archive.read(name)
    if hashlib.sha256(raw).hexdigest() != pins["members"][name]:
        raise ValueError("Source PDF changed; review the new edition")
    pages = PdfReader(BytesIO(raw)).pages
    blocks = proposed(pages[15].extract_text())
    values = network_inputs(blocks, pages[20].extract_text(), pages[22].extract_text())
    report = evidence["draft"]
    published = report["localities"]
    if ([row["block"] for row in published] != blocks
            or {row["block"]: row["units_in_power_table"] for row in published}
            != values["power_units_p23"]
            or {row["block"]: row["residents_in_water_table"] for row in published}
            != values["water_residents_p21"]
            or report["units_in_network_table"] != values["listed_power_units"]
            or report["residents"] != values["listed_water_residents"]
            or report["adoption"] != "unverified"
            or report["available_units"] is not None
            or any(row["available_units"] is not None for row in published)):
        raise ValueError("Published rows differ from source or assert unavailable capacity")
    return len(blocks), len(blocks) - len(values["missing_power"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    evidence = json.loads((ROOT / "portal/data/evidence.json").read_text())
    total, quantified = verify(args.archive, evidence)
    print(f"PASS: {total} proposal blocks, {quantified} quantified design rows; capacity unknown")


if __name__ == "__main__":
    main()
