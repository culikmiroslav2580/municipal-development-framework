"""Small analytical edition composed from the shared static publication components."""

import csv
import html
import json
from importlib.metadata import distribution
from importlib.resources import files
from pathlib import Path
from shutil import copyfile

from municipal_framework.profile import load, sha256
from municipal_framework.publication_edition import explorer_html, page, table_html
from municipal_framework.publication_edition_interactive import _variant, write
from municipal_framework.publication_render import cz_number


def read_rows(path: Path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def copy_publication_assets(out: Path):
    assets = files("municipal_framework").joinpath("assets")
    for name, target in (
        ("lvd.js", "assets/lvd.js"),
        ("styles.css", "styles.css"),
        ("lvd.js", "software-source/lvd.js"),
        ("styles.css", "software-source/styles.css"),
    ):
        path = out / target
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(assets.joinpath(name).read_bytes())
    licence_dir = out / "LICENSES"
    licence_dir.mkdir(exist_ok=True)
    metadata = distribution("municipal-development-framework")
    for licence in ("AGPL-3.0-only.txt", "CC-BY-SA-4.0.txt"):
        member = next(p for p in metadata.files or () if p.name == licence)
        copyfile(metadata.locate_file(member), licence_dir / licence)
    (out / "software-source/README.md").write_text(
        "Editable JavaScript and CSS correspond to the assets served by this edition. "
        "Original software uses AGPL-3.0-only. Source datasets retain their applicable terms.\n",
        encoding="utf-8",
    )


def review_manifest(
    out: Path, *, status: str = "review_candidate", publisher_authorized: bool = False, **metadata
):
    inventory = {
        p.relative_to(out).as_posix(): {"sha256": sha256(p), "bytes": p.stat().st_size}
        for p in sorted(out.rglob("*"))
        if p.is_file()
    }
    manifest = {
        **metadata, "status": status, "publisher_authorized": publisher_authorized,
        "files": inventory,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    return manifest


def publish(profile_path: Path, analysis: Path, out: Path) -> dict:
    cfg = load(profile_path)
    evidence = json.loads((analysis / "evidence.json").read_text(encoding="utf-8"))
    project = cfg["focus"]
    if evidence["municipality"]["code"] != project["code"]:
        raise ValueError("The evidence and publication profiles describe different municipalities")
    for rel, digest in evidence["outputs"].items():
        if sha256(analysis / rel) != digest:
            raise ValueError(f"Analysis output hash differs: {rel}")
    if out.resolve() == analysis.resolve() or (out.exists() and any(out.iterdir())):
        raise ValueError("Choose an empty directory for the publication")
    out.mkdir(parents=True, exist_ok=True)
    town = project["name"]
    title = cfg.get("publication", {}).get("title_cs", f"{town} v datech")
    code = project["code"]
    first = cfg["periods"]["first_year"]
    years = list(range(first, cfg["periods"]["last_complete_year"] + 1))
    by_year = {
        int(r["year"]): r
        for r in read_rows(analysis / "annual.csv")
        if r["municipality_code"] == code
    }
    names = {
        "population": "Počet obyvatel k 31. 12.",
        "immigration": "Přistěhovalí",
        "emigration": "Vystěhovalí",
        "net_migration": "Saldo stěhování",
    }
    dataset = {
        "years": years,
        "entities": {code: town},
        "featured": [code],
        "highlight": code,
        "dims": [{"id": "unit", "label": "Jednotka", "options": [["abs", "Osoby"]]}],
        "groups": {},
        "source": "ČSÚ, bilance obyvatelstva",
        "indicators": {
            key: {
                "label": label,
                "zero": key == "net_migration",
                "variants": {
                    "abs": _variant(
                        {
                            code: [
                                float(by_year[y][key]) if by_year[y][key] else None for y in years
                            ]
                        },
                        {},
                        years,
                        "osob",
                        0,
                        groups=False,
                    )
                },
            }
            for key, label in names.items()
        },
    }
    write(out, {"demografie": dataset})
    copy_publication_assets(out)
    for name in ("evidence.json", "comparison.csv", "projection.csv"):
        copyfile(analysis / name, out / name)

    endpoints = [
        [item["id"].removeprefix("SCENARIO-"), item["year"], cz_number(item["value"])]
        for item in evidence["findings"]
        if item["kind"] == "conditional_scenario"
    ]
    tools = cfg.get("publication", {}).get("ai_tools", ())
    ai_note = (
        "<p>Při sestavení ukázky byly použity nástroje AI: "
        + (", ".join(html.escape(tool) for tool in tools) + ".</p>")
        if tools
        else ""
    )
    method = (
        "<h2>Jak číst výsledky</h2>"
        "<p>Stavy obyvatel a události vycházejí z bilance ČSÚ. Srovnání zahrnuje jen obce "
        "obsažené ve vstupní tabulce. Podmíněné scénáře posouvají rekonstruovanou věkovou "
        "strukturu podle zadaných předpokladů. Výsledek scénáře nevyjadřuje pravděpodobnost "
        "ani doporučení pro město.</p>"
        "<p>Výpočty a sestavení stránek provádí program. "
        "Programové ověření lze zopakovat ze zaznamenaných vstupů a jejich otisků.</p>"
        '<p><a href="evidence.json">Podklady, definice a otisky</a> · '
        '<a href="comparison.csv">Srovnání (CSV)</a> · '
        '<a href="projection.csv">Podmíněné scénáře (CSV)</a></p>'
    )
    method += ai_note
    table = table_html(
        "Zaznamenaný počet obyvatel a pohyb v posledních úplných letech",
        [("Rok", "num"), *[(label, "num") for label in names.values()]],
        [
            [
                year,
                *[
                    cz_number(float(by_year[year][key]) if by_year[year][key] else None)
                    for key in names
                ],
            ]
            for year in years[-5:]
        ],
    )
    table += table_html(
        "Podmíněné výpočty na konci výhledu",
        [("Scénář", "text"), ("Rok", "num"), ("Obyvatelé", "num")],
        endpoints,
    )
    explorer = explorer_html(
        {
            "dataset": "demografie",
            "id": "pruzkumnik",
            "title": "Obyvatelstvo a stěhování",
            "intro": "Přepněte ukazatel a zvolte období. Přesné hodnoty jsou dostupné v tabulce.",
            "indicators": list(names),
            "defaults": {"indicator": "population", "entities": [code], "dims": {"unit": "abs"}},
        },
        {"demografie": dataset},
    )
    heading = f"<h1>{html.escape(title)}</h1>"
    common = {
        "publication_title": title,
        "subtitle": "Analytická ukázka",
        "edition_label": "Ukázkové vydání",
        "municipality": town,
    }
    nav = [("index", None, "Přehled", False)]
    for slug, body, scripts in (
        (
            "index",
            heading + explorer + table + method,
            ("assets/data/demografie.js", "assets/lvd.js"),
        ),
        ("tisk", heading + table + method, ()),
    ):
        (out / f"{slug}.html").write_text(
            page(nav, slug, title, body, "Deterministická analytická ukázka", scripts, **common),
            encoding="utf-8",
        )
    return review_manifest(out)
