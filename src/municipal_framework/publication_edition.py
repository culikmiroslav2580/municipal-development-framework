"""Shared components extracted from edition."""

from __future__ import annotations

import csv
import html
import json
import re
from pathlib import Path

from municipal_framework.publication_render import _inline

TERM = re.compile(r"\[\[([a-z0-9-]+)(?:\|([^\]]+))?\]\]")

GLOSSARY_PAGE = "zdroje-metodika-a-omezeni.html"


def term_class(html_text: str) -> str:
    return html_text.replace(
        f'<a href="{GLOSSARY_PAGE}#pojem-', f'<a class="term" href="{GLOSSARY_PAGE}#pojem-'
    )


def paragraphs(markdown: str) -> list[str]:
    return [
        # Collapse ASCII whitespace only: str.split() would turn no-break spaces in numbers
        # ("7 906") into ordinary spaces that wrap inside a number.
        " ".join(re.split(r"[ \t\r\n]+", block.strip()))
        for block in re.split(r"\n\s*\n", markdown.strip())
        if block.strip()
    ]


def md_html(markdown: str) -> str:
    text = TERM.sub(
        lambda m: f"[{m.group(2) or m.group(1)}]({GLOSSARY_PAGE}#pojem-{m.group(1)})", markdown
    )
    return term_class("\n".join(f"<p>{_inline(p)}</p>" for p in paragraphs(text)))


def inline(text: str) -> str:
    text = TERM.sub(
        lambda m: f"[{m.group(2) or m.group(1)}]({GLOSSARY_PAGE}#pojem-{m.group(1)})", text
    )
    return term_class(_inline(" ".join(re.split(r"[ \t\r\n]+", text.strip()))))


def table_html(caption: str, columns: list, rows: list, ident: str = "") -> str:
    head = "".join(
        f'<th scope="col"{" class=num" if kind == "num" else ""}>{html.escape(name)}</th>'
        for name, kind in columns
    )
    body = []
    for row in rows:
        cells = []
        for i, (cell, (_, kind)) in enumerate(zip(row, columns, strict=True)):
            cls = ' class="num"' if kind == "num" else ""
            text = _inline(str(cell))
            cells.append(f'<th scope="row"{cls}>{text}</th>' if i == 0 else f"<td{cls}>{text}</td>")
        body.append("<tr>" + "".join(cells) + "</tr>")
    attr = f' id="{ident}"' if ident else ""
    return (
        f'<div class="table-wrap"><table{attr}><caption>{html.escape(caption)}</caption>'
        f"<thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table></div>"
    )


def table_md(caption: str, columns: list, rows: list) -> str:
    marks = ["---:" if kind == "num" else "---" for _, kind in columns]
    lines = [
        f"*{caption}*",
        "",
        "| " + " | ".join(n for n, _ in columns) + " |",
        "| " + " | ".join(marks) + " |",
    ]
    lines += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join(lines)


def write_table_csv(out: Path, name: str, columns: list, rows: list) -> str:
    path = out / "data" / f"{name}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow([n for n, _ in columns])
        writer.writerows(rows)
    return f"data/{name}.csv"


def page(
    nav: list,
    current: str,
    title: str,
    body: str,
    identity: str,
    scripts: tuple = (),
    *,
    publication_title: str,
    subtitle: str,
    edition_label: str,
    municipality: str,
    method_label: str = "oddíl 10",
    body_class: str = "",
) -> str:
    items = []
    for slug, number, label, proposal in nav:
        cur = ' aria-current="page"' if slug == current else ""
        cls = ' class="proposal"' if proposal else ""
        prefix = f"{number}. " if number is not None else ""
        items.append(f'<li{cls}><a href="{slug}.html"{cur}>{prefix}{html.escape(label)}</a></li>')
    tags = "".join(f'\n<script src="{src}" defer></script>' for src in scripts)
    body_attr = f' class="{html.escape(body_class)}"' if body_class else ""
    return f"""<!DOCTYPE html>
<html lang="cs">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} – {html.escape(publication_title)}</title>
<link rel="stylesheet" href="styles.css">{tags}
</head>
<body{body_attr}>
<a class="skip" href="#obsah">Přeskočit na obsah</a>
<header class="site"><a class="name" href="index.html">{html.escape(publication_title)}</a>
<p>{html.escape(subtitle)}. {html.escape(edition_label)}.</p>
<p class="links"><a href="tisk.html">Verze k tisku</a></p></header>
<nav class="sections" aria-label="Oddíly vydání"><ol>{"".join(items)}</ol></nav>
<main id="obsah">
{body}
</main>
<footer><p>{identity}</p><p>Zdroje, podmínky užití a postup ověření:
<a href="zdroje-metodika-a-omezeni.html">{html.escape(method_label)}</a>.
Vydání nevydává obec {html.escape(municipality)} a není jeho oficiálním dokumentem.</p></footer>
</body>
</html>
"""


def explorer_html(spec: dict, datasets: dict) -> str:
    data = datasets[spec["dataset"]]
    for key in spec["indicators"]:
        if key not in data["indicators"]:
            raise KeyError(f"{spec['id']}: unknown indicator {key}")
    config = {
        "dataset": spec["dataset"],
        "indicators": spec["indicators"],
        "defaults": spec["defaults"],
    }
    if spec.get("entity_label"):
        config["entityLabel"] = spec["entity_label"]
    if spec.get("max_extra"):
        config["maxExtra"] = spec["max_extra"]
    payload = html.escape(json.dumps(config, ensure_ascii=False, separators=(",", ":")))
    return (
        f'<section class="lvd-explorer" id="{spec["id"]}" data-config="{payload}" '
        f'aria-labelledby="{spec["id"]}-h">'
        f'<h3 id="{spec["id"]}-h">{html.escape(spec["title"])}</h3>'
        f'<p class="lvd-intro">{inline(spec["intro"])}</p>'
        '<p class="lvd-nojs">Interaktivní graf potřebuje JavaScript. Zjištění výše jsou úplná '
        "i bez "
        f'něj; data grafu si můžete stáhnout jako <a href="assets/data/{spec["dataset"]}.json">'
        "JSON</a>.</p></section>"
    )
