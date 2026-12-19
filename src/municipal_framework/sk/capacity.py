"""Handlová plan evidence and guarded capacity calculations."""

import hashlib
import json
from importlib.resources import files
from io import BytesIO

from pypdf import PdfReader

TERRITORY = "513997"
# Reviewed page 1 of directional table and page 24 of binding amendment.
# Areas in square metres; historical planning estimates, not remaining supply.
PLAN = {
    "3-2-1": dict(
        name="Malá Hôrka",
        residential_m2=3000,
        plot_m2=6000,
        floors=4,
        building_pct=40,
        assumed_pct=24,
        units=14,
        people=54,
    ),
    "5-2-5": dict(
        name="Pstruháre",
        residential_m2=146800,
        plot_m2=146800,
        floors=2,
        building_pct=40,
        assumed_pct=24,
        units=128,
        people=514,
    ),
}
CONSTRAINTS = {
    "flood": "https://minzp.sk/voda/ochrana-pred-povodnami/manazment-povodnovych-rizik/povodnove-mapy.html",
    "nature": "https://data.slovensko.sk/datasety/145d3631-52d2-43ec-bf19-d4f38f77f310",
    "soil": "https://www.vupop.sk/",
    "heritage": "https://www.pamiatky.sk/online-sluzby/poskytovanie-udajov",
    "landslide": "https://www.geology.sk/",
    "infrastructure": "b3.pdf, physical page 19",
    "existing_buildings": "phase-5 SK-13",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_inputs(folder):
    pins = json.loads(files("municipal_framework").joinpath("assets/sk-capacity.json").read_bytes())
    data = {}
    for name, pin in pins.items():
        raw = (folder / name).read_bytes()
        if sha(raw) != pin["sha256"]:
            raise ValueError(f"Unexpected edition: {name}")
        data[name] = raw
    return pins, data


def historical():
    rows = []
    for key, p in PLAN.items():
        rows.append(
            dict(
                id=key,
                **p,
                source="tab3.pdf",
                selector="page 1, table 1",
                regulation_source="b3.pdf, physical page 24, table 1",
                gross_floor_m2=p["residential_m2"] * p["building_pct"] * p["floors"] // 100,
                illustrative_floor_m2=p["residential_m2"] * p["assumed_pct"] * p["floors"] // 100,
                remaining_units=None,
            )
        )
    return dict(
        year=2020,
        status="historical",
        zones=rows,
        residential_m2=sum(r["residential_m2"] for r in rows),
        planned_units=sum(r["units"] for r in rows),
        planned_people=sum(r["people"] for r in rows),
        gross_floor_m2=sum(r["gross_floor_m2"] for r in rows),
        illustrative_floor_m2=sum(r["illustrative_floor_m2"] for r in rows),
    )


def verify_binding(raw):
    page = PdfReader(BytesIO(raw)).pages[23].extract_text(extraction_mode="layout")
    flat = " ".join(page.split())
    for needle in ("3-2-1", "5-2-5", "0,3 40 20 20 4", "14,68 40 20 40 2", "14,98"):
        if needle not in flat:
            raise ValueError("Binding table mismatch")


def compare(housing):
    if housing["municipality"] != TERRITORY or housing["contract"] != "sk-housing/v1":
        raise ValueError("Incompatible housing")
    rows = [r for r in housing["illustrative_demand"] if r["year"] == 2040]
    if len(rows) != 9:
        raise ValueError("Missing 2040 scenarios")
    return dict(
        status="unavailable",
        reason="historical_2020_vs_2040_total_demand",
        demand_year=2040,
        demand=rows,
        supply_year=None,
        usable_supply=None,
        planned_additions=None,
        gap=None,
    )


def run(folder, supplement=None, expected=None):
    pins, data = read_inputs(folder)
    verify_binding(data["b3.pdf"])
    report = dict(
        contract="sk-capacity/v1",
        municipality=TERRITORY,
        status="partial",
        sources=pins,
        plan=dict(
            edition="ZaD 3",
            effective_from="2013-03-04",
            present_effect="unverified",
            amendment4="SEA concluded; adoption unverified",
            excluded=["11-1-1 Hanpark: proposed change rejected"],
            source="city.html",
        ),
        historical=historical(),
        constraints={k: dict(source=v, coverage="unavailable") for k, v in CONSTRAINTS.items()},
        capacity=dict(
            status="unavailable",
            gross_units=None,
            net_units=None,
            reason="Current regulation, georeferenced zones and restrictions missing",
        ),
        comparison=compare(json.loads(data["housing.json"])),
    )
    if supplement is not None:
        from .capacity_space import calculate

        raw = supplement.read_bytes()
        if sha(raw) != expected:
            raise ValueError("Unexpected supplement edition")
        report["supplement"] = dict(sha256=expected, **calculate(json.loads(raw)))
    report["fingerprint"] = sha(json.dumps(report, sort_keys=True).encode())
    return report


def cli(args):
    try:
        if bool(args.supplement) != bool(args.supplement_sha256):
            raise ValueError("Provide supplement and SHA-256")
        result = run(args.inputs, args.supplement, args.supplement_sha256)
        with args.out.open("x", encoding="utf-8") as file:
            json.dump(result, file, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
            file.write("\n")
    except (FileNotFoundError, ImportError) as exc:
        print(json.dumps(dict(status="unavailable", reason=str(exc))))
        return 7
    except (ValueError, TypeError, KeyError, OSError) as exc:
        print(json.dumps(dict(status="invalid", reason=str(exc))))
        return 6
    print(json.dumps(dict(status=result["status"], fingerprint=result["fingerprint"])))
    return 5
