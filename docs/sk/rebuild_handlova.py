"""Rebuild only the audited 1C subset from local originals. No download or repinning."""

import json
import re
from pathlib import Path

from municipal_framework.sk import demography as d
from municipal_framework.sk import sources, territory
from municipal_framework.sk.demography_cli import json_payload
from municipal_framework.sk.demography_input import Original


def main():
    HERE = Path(__file__).parent
    config = json.loads((HERE / "handlova-2040.json").read_text())
    snapshot, _ = sources.load(Path("territory"), config["territory"])
    place = territory.identity(
        territory.resolve(
            snapshot,
            code=config["code"],
            registry=config["registry"],
            territory_type="municipality",
        )["territory"]
    )
    docs = {}
    series = {}
    rows = []
    balances = []
    ages = []
    comparisons = []
    urls = re.findall(r"\((https:[^)]+)\) \|", (HERE / "PHASE_1C_DEMOGRAPHY.md").read_text())
    objects = {}

    def add(key, selector, metric, sex, **kwargs):
        rows.append(
            dict(
                id=key,
                series=name,
                document=name,
                metric=metric,
                sex=sex,
                release=pub or "SODB 2021 IV",
                revision=sha,
                selector=selector,
                expected=doc.cell(selector),
                **kwargs,
            )
        )
        return key

    def csv(c):
        return dict(mode="csv_cell", row=2498, column=c, label="2496")

    for i, name, pub in [
        (0, "stocks", "2026-03-02"),
        (1, "balance2023", "2024-01-16"),
        (2, "balance2025", "2026-01-15"),
        (5, "lexicon", None),
    ]:
        lex = i == 5
        ext = "csv" if lex else "html"
        raw = Path(name + "." + ext).read_bytes()
        sha = sources.sha(raw)
        objects[sha] = raw
        publisher = "ŠÚ SR" if lex else "Mesto Handlová"
        spec = docs[name] = dict(
            publisher=publisher,
            official_host=urls[i].split("/")[2],
            url=urls[i],
            sha256=sha,
            format=ext,
            encoding="cp1250" if lex else "utf-8",
            mime="text/" + ext,
            publication_date=pub,
            rights="local analysis only; distribution not cleared",
            scope_evidence=[],
        )
        if lex:
            spec.update(partial_range="bytes=0-900000", delimiter=";")
        doc = Original(spec, raw)
        for sel in (
            [csv(c) for c in [4, 5, 6, 28, 29, 30, 31, 32, 33]]
            if lex
            else [
                dict(
                    mode="text",
                    quote=[
                        "Počet obyvateľov v meste Handlová",
                        "malo trvalý pobyt v Handlovej",
                        "v Handlovej evidovaný trvalý pobyt",
                    ][i],
                )
            ]
        ):
            spec["scope_evidence"].append(dict(selector=sel, expected=doc.cell(sel)))
        first, last = [(2021, 2026), (2023, 2024), (2025, 2026), (2021, 2021)][min(i, 3)]
        definition = (
            "SODB 2021, trvalý pobyt"
            if lex
            else ("Mesto, počet obyvateľov" if not i else "Mesto, evidovaný trvalý pobyt")
        )
        series[name] = dict(
            kind="census" if lex else "municipal_register",
            publisher=publisher,
            definition_id="sodb" if lex else ("permanent" if i else "web"),
            definition=definition,
            metric_definitions={m: definition + " / " + m for m in [d.STOCK, d.AGE, *d.FLOWS]},
            balance_comparable=i in (1, 2),
            sex_comparable=True,
            legend={},
            mapping=dict(
                territory=place,
                source_registry="SODB" if lex else "city publication",
                source_code="513997" if lex else "Handlová",
                first_date=f"{first}-01-01",
                last_date=f"{last}-01-01",
                verified=True,
                historical_continuity="unverified",
                proof=[dict(x, document=name) for x in spec["scope_evidence"]],
            ),
        )
        for j, sex in enumerate(["male", "female", "total"]):
            if lex:
                add(name + sex, csv([11, 12, 10][j]), d.STOCK, sex, date="2021-01-01")
                continue
            cells = {}
            for k in range(6):
                t = 1 if i else 2
                r = k + 1 if i else k + 2
                sel = dict(
                    mode="html_cell",
                    table=t,
                    row=r,
                    column=j + 2,
                    label=doc.data.tables[t - 1][r - 1][0],
                )
                if not i:
                    add(f"web{2026 - k}" + sex, sel, d.STOCK, sex, date=f"{2026 - k}-01-01")
                    continue
                if not k:
                    sel["prefix"] = ["Muži", "Ženy", "Spolu"][j]
                role = ["opening", *d.FLOWS, "closing"][k]
                attrs = (
                    dict(period=[f"{first}-01-01", f"{last}-01-01"])
                    if role in d.FLOWS
                    else dict(date=f"{last if k else first}-01-01")
                )
                cells[role] = add(
                    name + sex + role, sel, role if role in d.FLOWS else d.STOCK, sex, **attrs
                )
            if i:
                balances.append(dict(id=name + sex, year=first, cells=cells))
        if lex:
            groups = [
                add(
                    f"age{k}",
                    csv(13 + k),
                    d.AGE,
                    "total",
                    date="2021-01-01",
                    age=dict(lower=a, upper=b),
                )
                for k, (a, b) in enumerate([(0, 14), (15, 64), (65, None)])
            ]
            ages.append(dict(id="profile", total="lexicontotal", groups=groups))
    for y in [2021, 2022, 2024]:
        balances.append(dict(id=f"gap{y}", year=y, cells={}))
    comparisons.append(
        dict(id="gap", left="web2021total", right="lexicontotal", reason="distinct definitions")
    )
    payload = json_payload(
        dict(
            version="demography-input/1.0.0",
            synthetic=False,
            territory=place,
            requested=dict(from_year=2021, to_year=2025),
            documents=docs,
            series=series,
            observations=rows,
            balances=balances,
            age_checks=ages,
            comparisons=comparisons,
        )
    )
    if sources.sha(payload) != config["manifest"]:
        raise ValueError("Changed source or selector. Review the release before pinning.")
    Path("objects").mkdir(exist_ok=True)
    for sha, raw in objects.items():
        sources.atomic_write(Path("objects", sha), raw)
    sources.atomic_write(Path("manifest.json"), payload)


if __name__ == "__main__":
    main()
