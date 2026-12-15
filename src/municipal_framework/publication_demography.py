"""Build a local Czech review site from a verified autonomous demography checkpoint."""

import hashlib
import html
import json
import math
import re
from pathlib import Path
from shutil import copyfile
from statistics import mean
from urllib.parse import urlsplit

from municipal_framework.cz.demography_labels import SCENARIOS_CS
from municipal_framework.profile import sha256
from municipal_framework.publication import copy_publication_assets, read_rows, review_manifest
from municipal_framework.publication_edition import explorer_html, page, table_html
from municipal_framework.publication_edition_interactive import _variant, write
from municipal_framework.publication_render import cz_number, markdown_body

REQUIRED = {"annual.csv", "evidence.json", "validation.json", "sources.json", "report.md",
            "run_identity.json"}
OPTIONAL = {"projection.csv", "projection_groups.csv", "opening_stock.csv",
            "scenario_parameters.json", "backtest.csv"}
STATES = {"complete", "complete_with_limitations", "complete_with_projection_limitations",
          "history_only_projection_unavailable"}
METHOD = "zdroje-metodika-a-omezeni"
METRICS = {
    "population": ("Počet obyvatel k 31. 12.", "osob", 0),
    "births": ("Narození", "osob", 0),
    "deaths": ("Zemřelí", "osob", 0),
    "immigration": ("Přistěhovalí", "osob", 0),
    "emigration": ("Vystěhovalí", "osob", 0),
    "natural_change": ("Přirozená měna", "osob", 0),
    "net_migration": ("Saldo stěhování", "osob", 0),
    "statistical_residual": ("Statistické reziduum", "osob", 0),
    "age_0_14_pct": ("Věk 0–14", "%", 1),
    "age_15_64_pct": ("Věk 15–64", "%", 1),
    "age_65_plus_pct": ("Věk 65+", "%", 1),
    "average_age": ("Průměrný věk", "let", 2),
    "completed_dwellings": ("Dokončené byty", "bytů", 0),
}


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def verified_run(run):
    checkpoint = load_json(run / "checkpoint.json")
    digest = checkpoint.get("fingerprint", "")
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("Invalid demographic checkpoint fingerprint")
    relative = f"results/{digest}"
    if checkpoint.get("state") not in STATES or checkpoint.get("result_directory") != relative:
        raise ValueError("Expected a completed autonomous demographic run")
    directory = run / relative
    if directory.resolve() != run.resolve() / relative:
        raise ValueError("Result directory must not be a symbolic link")
    inventory = checkpoint.get("files", {})
    if not isinstance(inventory, dict) or not REQUIRED <= inventory.keys():
        raise ValueError("Incomplete demographic checkpoint")
    for name, expected in inventory.items():
        if Path(name).name != name or name in {".", ".."}:
            raise ValueError("Invalid checkpoint file name")
        path = directory / name
        if path.is_symlink() or not path.is_file() or sha256(path) != expected:
            raise ValueError(f"Analysis output hash differs: {name}")
    identity = load_json(directory / "run_identity.json")
    actual = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    if actual != digest:
        raise ValueError("Run identity fingerprint differs from checkpoint")
    if (
        load_json(directory / "evidence.json")["municipality"]
        != identity["request"]["municipality"]
    ):
        raise ValueError("Evidence describes a different municipality from the run identity")
    if load_json(directory / "validation.json")["status"] != checkpoint["state"]:
        raise ValueError("Validation status differs from checkpoint")
    return checkpoint, directory


def number(row, field):
    value = row.get(field)
    if value in (None, ""):
        return None
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"Non-finite value in {field}")
    return result


def safe_inline(text, downloads):
    """Render simple emphasis and links; never interpret raw HTML or active URL schemes."""
    pattern = r"\[([^\]\n]+)\]\(([^)\n]+)\)|\*\*([^*\n]+)\*\*|`([^`\n]+)`"
    parts, start = [], 0
    for match in re.finditer(pattern, text):
        parts.append(html.escape(text[start:match.start()]))
        label, target, strong, code = match.groups()
        if target is not None:
            parsed = urlsplit(target)
            if target in downloads or (parsed.scheme in {"https", "http"} and parsed.netloc):
                parts.append(f'<a href="{html.escape(target)}">{html.escape(label)}</a>')
            else:
                parts.append(html.escape(label + " (" + target + ")"))
        elif strong is not None:
            parts.append(f"<strong>{html.escape(strong)}</strong>")
        else:
            parts.append(f"<code>{html.escape(code)}</code>")
        start = match.end()
    parts.append(html.escape(text[start:]))
    return "".join(parts)


def narrative(text, downloads):
    # The shared Markdown parser supports headings, tables, lists and paragraphs.
    # Demote document headings so the generated page keeps one primary heading.
    text = re.sub(r"^(#{1,3}) ", r"#\1 ", text, flags=re.MULTILINE)
    rendered = markdown_body(text, inline_renderer=lambda s: safe_inline(s, downloads))
    return rendered.replace("<table>", '<div class="table-wrap"><table>').replace(
        "</table>", "</table></div>"
    )


def dataset(years, entities, featured, indicators, source):
    return {"years": years, "entities": entities, "featured": featured, "highlight": featured[0],
            "dims": [{"id": "unit", "label": "Jednotka", "options": [["abs", "Hodnota"]]}],
            "groups": {}, "source": source, "indicators": indicators}


def indicator(label, unit, digits, values, years, zero=False):
    return {"label": label, "zero": zero,
            "variants": {"abs": _variant(values, {}, years, unit, digits, groups=False)}}


def explorer(name, data, title, label):
    return explorer_html({"dataset": name, "id": name, "title": title,
                          "intro": "Zvolte ukazatel a období. Tabulky fungují i bez skriptů.",
                          "indicators": list(data["indicators"]), "entity_label": label,
                          "defaults": {"indicator": next(iter(data["indicators"])),
                                       "entities": [data["highlight"]], "dims": {"unit": "abs"}}},
                         {name: data})


def historical(rows, code, town):
    indexed = {int(row["year"]): row for row in rows}
    if not rows or len(indexed) != len(rows) or any(r["municipality_code"] != code for r in rows):
        raise ValueError("Annual rows do not describe a single municipality and unique years")
    years = list(range(min(indexed), max(indexed) + 1))
    indicators = {}
    for key, (label, unit, digits) in METRICS.items():
        series = [number(indexed.get(y, {}), key) for y in years]
        if any(v is not None for v in series):
            indicators[key] = indicator(label, unit, digits, {code: series}, years,
                                        zero=key != "population")
    if "population" not in indicators:
        raise ValueError("No observed population in the verified run")
    tables = []
    for caption, keys in (
        ("Stavy a pohyb obyvatel", list(METRICS)[:8]),
        ("Věkové složení a bytová výstavba", list(METRICS)[8:]),
    ):
        tables.append(table_html(caption, [("Rok", "num"), *[
            (f"{METRICS[k][0]} ({METRICS[k][1]})", "num") for k in keys]],
            [[year, *[cz_number(number(indexed.get(year, {}), k), METRICS[k][2])
                      for k in keys]] for year in years]))
    return dataset(years, {code: town}, [code], indicators, "ČSÚ – roční údaje"), "".join(tables)


def scenarios(rows, code):
    index = {(r["scenario"], int(r["reference_date"][:4])): r for r in rows}
    if len(index) != len(rows) or any(r["municipality_code"] != code for r in rows):
        raise ValueError("Projection rows have duplicate keys or a different municipality")
    names = sorted({key[0] for key in index}, key=lambda name: (name != "recent", name))
    if any(name not in SCENARIOS_CS for name in names):
        raise ValueError("Unknown demographic scenario label")
    start, end = min(y for _, y in index), max(y for _, y in index)
    years = list(range(start, end + 1))
    fields = {"closing_population": "Počet obyvatel k 31. 12.", "births": "Narození",
              "deaths": "Zemřelí", "arrivals": "Přistěhovalí", "departures": "Vystěhovalí",
              "net_migration": "Saldo stěhování"}
    indicators = {key: indicator(label, "osob", 0, {
        name: [number(index.get((name, y), {}), key) for y in years] for name in names},
        years, zero=key != "closing_population") for key, label in fields.items()}
    table = table_html("Podmíněné scénáře – počet obyvatel k 31. 12.",
                       [("Rok", "num"), *[(SCENARIOS_CS[n], "num") for n in names]],
                       [[y, *[cz_number(number(index.get((n, y), {}), "closing_population"))
                              for n in names]] for y in years])
    return dataset(years, {n: SCENARIOS_CS[n] for n in names}, names, indicators,
                   "Podmíněný kohortní výpočet"), table


def opening_pyramid(rows):
    """Aggregate the reconstructed single-age opening stock, preserving a text fallback."""
    bins = {age: {"male": 0.0, "female": 0.0} for age in range(0, 101, 5)}
    seen = set()
    for row in rows:
        sex, age = row["sex"], int(row["age"])
        value = number(row, "population")
        if (sex, age) in seen or sex not in {"male", "female"} or not 0 <= age <= 100:
            raise ValueError("Invalid opening age stock")
        if value is None or value < 0:
            raise ValueError("Missing or negative opening age stock")
        seen.add((sex, age))
        bins[age // 5 * 5][sex] += value
    if len(seen) != 202:
        raise ValueError("Incomplete opening age stock")
    maximum = max(1, *(v for row in bins.values() for v in row.values()))
    shapes, data = [], []
    for i, (age, row) in enumerate(reversed(list(bins.items()))):
        y = 30 + 17 * i
        label = "100+" if age == 100 else f"{age}–{age + 4}"
        male, female = row["male"], row["female"]
        left, right = 190 * male / maximum, 190 * female / maximum
        shapes.append(f'<rect x="{220-left:.3f}" y="{y}" width="{left:.3f}" height="12" '
                      'fill="#28649b"/>')
        shapes.append(f'<rect x="280" y="{y}" width="{right:.3f}" height="12" fill="#a34964"/>')
        shapes.append(f'<text x="250" y="{y+11}" text-anchor="middle">{label}</text>')
        data.append([label, cz_number(male), cz_number(female)])
    svg = ('<figure><svg viewBox="0 0 500 398" width="100%" role="img" '
           'aria-label="Rekonstruovaná výchozí věková struktura podle pohlaví" font-size="12">'
           '<text x="125" y="16" text-anchor="middle">Muži</text>'
           '<text x="375" y="16" text-anchor="middle">Ženy</text>' + "".join(shapes) +
           '</svg><figcaption>Společná stupnice obou stran; podrobnost uvnitř pásem '
           'je rekonstruovaná, nikoli přímo pozorovaná.</figcaption></figure>')
    return svg + table_html("Výchozí věková struktura (rekonstrukce, osoby)",
                            [("Věk", "text"), ("Muži", "num"), ("Ženy", "num")], data)


def publish_demography(run: Path, out: Path, interpretation=None, ai_tools=()):
    checkpoint, directory = verified_run(run)
    if out.resolve().is_relative_to(run.resolve()) or (out.exists() and (
            not out.is_dir() or any(out.iterdir()))):
        raise ValueError("Choose a separate, empty publication directory outside the run")
    if interpretation is not None and (interpretation.resolve().is_relative_to(directory.resolve())
                                      or not ai_tools):
        raise ValueError("Supply separate AI interpretation and at least one --ai-tool")
    evidence = load_json(directory / "evidence.json")
    validation = load_json(directory / "validation.json")
    place = evidence["municipality"]
    code, town = place["code"], place["name"]
    downloads = sorted((REQUIRED | OPTIONAL) & checkpoint["files"].keys())
    history, tables = historical(read_rows(directory / "annual.csv"), code, town)
    datasets = {"historie": history}
    history_graph = explorer("historie", history, "Historické ukazatele", "Obec")
    projection_graph, projection_table = "", ""
    if "projection.csv" in downloads:
        projections = read_rows(directory / "projection.csv")
        if not projections:
            raise ValueError("Projection file has no scenario records")
        projection, projection_table = scenarios(projections, code)
        datasets["scenare"] = projection
        projection_graph = explorer("scenare", projection, "Vývoj podle scénářů", "Scénáře")
    else:
        projection_table = ("<p>Podmíněná projekce není součástí tohoto běhu. "
                            "Historická data zůstávají dostupná.</p>")
    if "opening_stock.csv" in downloads:
        projection_table += opening_pyramid(read_rows(directory / "opening_stock.csv"))
    if "projection_groups.csv" in downloads:
        rows = read_rows(directory / "projection_groups.csv")
        if rows:
            end = max(row["reference_date"] for row in rows)
            bands = {"school_6_14": "6–14", "working_age_15_64": "15–64", "age_65_plus": "65+",
                     "age_85_plus": "85+"}
            selection = [r for r in rows if r["reference_date"] == end and r["sex"] == "all"
                         and r["resolution"] == "policy" and r["age_group"] in bands]
            projection_table += table_html(f"Věkové skupiny na konci projekce ({end[:4]})",
                [("Scénář", "text"), ("Věk", "text"), ("Osoby", "num")], [
                    [SCENARIOS_CS[r["scenario_or_method"]], bands[r["age_group"]],
                     cz_number(number(r, "population"))] for r in selection])
    report_text = (directory / "report.md").read_text(encoding="utf-8")
    report_text = re.sub(r"^# [^\n]+\n+", "", report_text, count=1)
    report = narrative(report_text, downloads)
    # All links and figures are local except explicitly attributed source URLs.
    download_links = "".join(f'<li><a href="{name}">{name}</a></li>' for name in downloads)
    source_note = ('<h2>Zdroje a podklady</h2><p>Český statistický úřad: použitá vydání, '
                   'odkazy a otisky jsou v registru zdrojů. Podklady obsahují pouze výstupy '
                   'pro zvolenou obec, nikoli stažené celostátní tabulky ani cache.</p>'
                   f'<ul>{download_links}</ul>')
    sources = load_json(directory / "sources.json")
    if sources.get("verified_objects"):
        source_note += '<h3>Použité zdroje ČSÚ</h3><ul>'
        for name, info in sorted(sources["verified_objects"].items()):
            target = info.get("url", "")
            label = safe_inline(f"[{name}]({target})", downloads)
            source_note += (
                f'<li>{label} · {html.escape(str(info.get("downloaded_at", "")))} · '
                f'<code>{html.escape(str(info.get("sha256", "")))}</code></li>'
            )
        source_note += '</ul>'
    limitations = validation.get("projection_limitations", [])
    coverage = validation.get("annual_coverage", {})
    diagnostic_note = '<h2>Validace a omezení</h2><p>Pomlčka značí nedostupnou hodnotu.</p>'
    unavailable = validation.get("unavailable_sources", {})
    if unavailable:
        diagnostic_note += '<h3>Nedostupné zdroje</h3><ul>' + ''.join(
            f'<li>{html.escape(name)} – {html.escape(str(reason))}</li>'
            for name, reason in sorted(unavailable.items())
        ) + '</ul>'
    if "backtest.csv" in downloads:
        by_scenario = {}
        for row in read_rows(directory / "backtest.csv"):
            if row["metric"] == "population" and int(row["horizon"]) == 3:
                by_scenario.setdefault(row["scenario"], []).append(number(row, "absolute_error"))
        if by_scenario:
            baseline = {"persistence": "Konstantní populace", "median_stock_change": "Medián změn"}
            diagnostic_note += table_html(
                "Retrospektiva: tříletá chyba počtu obyvatel (osoby)",
                [("Scénář", "text"), ("Počet hodnocení", "num"),
                 ("Průměrná absolutní chyba", "num")],
                [[SCENARIOS_CS.get(name, baseline.get(name, "Další scénář")), len(errors),
                  cz_number(mean(errors), 1)] for name, errors in sorted(by_scenario.items())],
            )
            diagnostic_note += (
                '<p>Počty hodnocení se mohou lišit. Srovnejte shodné historické počátky '
                'v souboru backtest.csv. Použita jsou dnes připnutá vydání dat, která '
                'mohou obsahovat zpětné revize.</p>'
            )
    if coverage:
        diagnostic_note += '<ul>' + ''.join(
            f'<li>{html.escape(METRICS.get(key, (key,))[0])}: '
            f'{html.escape(", ".join(map(str, info["unavailable_years"])))}</li>'
            for key, info in sorted(coverage.items())) + '</ul>'
    if limitations:
        diagnostic_note += '<h3>Omezení projekce</h3><ul>' + ''.join(
            f'<li>{html.escape(str(item))}</li>' for item in limitations) + '</ul>'
    if validation.get("projection_error"):
        diagnostic_note += '<p>Projekci nebylo možné sestavit; viz soubor validace.</p>'
    diagnostic_note += ('<p>Scénáře jsou podmíněné výpočty, nikoli pravděpodobnostní předpovědi. '
                        'Opakování výpočtu dokládá reprodukovatelnost, nikoli jeho správnost. '
                        'Podrobnosti a případné retrospektivní kontroly jsou v podkladech.</p>')
    interpretation_html = ''
    interpretation_text = None
    if interpretation is not None:
        interpretation_text = interpretation.read_text(encoding="utf-8")
        interpretation_html = ('<h2>Interpretace s využitím AI</h2><p>Oddělený komentář; '
                               'nejde o deterministický výstup modelu.</p>' +
                               narrative(interpretation_text, downloads))
    method = source_note + diagnostic_note + (
        '<h2>Metoda a původ výstupu</h2><p>Číselné výsledky počítá program. '
        'Program a testy byly připravovány s využitím AI; testy nenahrazují odborné ověření. '
        'Interpretaci agenta nelze zaručeně zopakovat bajtově stejně.</p>'
        '<p>Software: <a href="LICENSES/AGPL-3.0-only.txt">AGPL-3.0-only</a>; '
        'původní metodika a dokumentace: <a href="LICENSES/CC-BY-SA-4.0.txt">CC BY-SA 4.0</a>. '
        'Zdrojová data mají vlastní podmínky užití. Rozsah a práva distribuce '
        'vyžadují posouzení před externím vydáním.</p>')
    if ai_tools:
        method += '<p>Uvedené nástroje AI: ' + html.escape(', '.join(ai_tools)) + '.</p>'
    out.mkdir(parents=True, exist_ok=True)
    copy_publication_assets(out)
    for name in downloads:
        copyfile(directory / name, out / name)
    if interpretation_text is not None:
        (out / "interpretation.md").write_text(interpretation_text, encoding="utf-8")
        method += '<p><a href="interpretation.md">Samostatný text interpretace (Markdown)</a></p>'
    write(out, datasets)
    title = f"{town} · Vývoj obyvatelstva"
    heading = f'<h1>{html.escape(title)}</h1>'
    summary = (f'<p>Obec ČSÚ {html.escape(code)}, okres {html.escape(place["district"])}.</p>'
               '<h2>Výsledky výpočtu</h2>' + report)
    nav = [("index", None, "Přehled", False), (METHOD, None, "Zdroje a metodika", False)]
    common = dict(publication_title=title, subtitle="Demografická analýza", edition_label="MDF",
                  municipality=town, method_label="zdroje a metodika",
                  body_class="demography-publication")
    scripts = tuple(f"assets/data/{name}.js" for name in datasets) + ("assets/lvd.js",)
    for slug, body, js in (
        ("index", heading + summary + history_graph + tables + projection_graph + projection_table
         + interpretation_html, scripts),
        (METHOD, '<h1>Zdroje, metodika a omezení</h1>' + method, ()),
        ("tisk", heading + summary + tables + projection_table + interpretation_html + method, ()),
    ):
        (out / f"{slug}.html").write_text(page(nav, slug, title, body,
            "Municipal Development Framework", js, **common), encoding="utf-8")
    return review_manifest(out, analysis_fingerprint=checkpoint["fingerprint"],
                           analysis_outputs={name: checkpoint["files"][name] for name in downloads},
                           interpretation_sha256=sha256(out / "interpretation.md")
                           if interpretation_text is not None else None,
                           ai_tools=list(ai_tools))
