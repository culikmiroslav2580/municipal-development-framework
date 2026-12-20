"""Generate the narrow Handlová portal extract from pinned project audit reports."""

import argparse
import hashlib
import json
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "sk"
PORTAL = ROOT / "portal"
SOURCES = {
    "demography": ("PHASE_2_PROJECTION.md", "https://www.handlova.sk/fakty",
                   "Mestská evidencia a fáza 2", "2021–2040"),
    "balance": ("HANDLOVA_DEMOGRAPHY_SOURCES.md",
                "https://www.handlova.sk/novinka/126280/pocet-obyvatelov-z-roka-na-rok-klesa",
                "Mestské bilancie", "2023, 2025"),
    "finance": ("PHASE_4_FINANCE.md",
                "https://www.handlova.sk/zverejnovanie/detail/523730/zaverecny-ucet-mesta-za-rok-2025",
                "Záverečné účty, fáza 4", "2021–2025"),
    "housing": ("PHASE_5_HOUSING.md", "https://www.scitanie.sk/statisticky-lexikon-obci",
                "SODB a fáza 5", "1970–2021"),
    "capacity": ("PHASE_6_CAPACITY.md",
                 "https://www.handlova.sk/9236/uzemny-plan",
                 "Územný plán a návrh ZaD 4, fáza 6", "2020; návrh ZaD 4"),
    "labour": ("PHASE_7_LABOUR.md",
               "https://www.upsvr.gov.sk/statistiky/mesacne-statistiky-miest-a-obci/2025.html?page_id=1419220",
               "ÚPSVaR, mesačná štatistika obcí", "2025"),
    "mining": ("PHASE_7_MINING.md",
               "https://www.handlova.sk/data/news_files/handlova.sk/113655/"
               "rozhodnutie-ou-pd-strategicky-dokument.pdf",
               "Rozhodnutie OÚ Prievidza, s. 2 a 4", "2025; stanovisko 2024"),
    "strategy": ("PHASE_3_STRATEGY_AUDIT.md",
                 "https://www.handlova.sk/14480/prm-mesta-handlova-2022-2030",
                 "Program rozvoja, výberový audit", "2022–2030"),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def table(text, header):
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(header))
    result = []
    for line in lines[start + 2:]:
        if not line.startswith("|"):
            break
        result.append([cell.strip() for cell in line.strip("|").split("|")])
    if not result:
        raise ValueError(f"No data after {header}")
    return result


def integer(s):
    return int(s.replace(" ", "").replace("−", "-"))


def money(s):
    return int(Decimal(s.replace(" ", "").replace("−", "-").replace(",", ".")) * 100)


def derive(pins):
    texts = {}
    evidence = {}
    for key, (filename, url, title, period) in SOURCES.items():
        raw = (DOCS / filename).read_bytes()
        if sha(raw) != pins[filename]:
            raise ValueError(f"Audit report changed: {filename}")
        texts[key] = raw.decode()
        evidence[key] = dict(title=title, url=url, period=period,
                             report=filename, report_sha256=sha(raw))

    history_rows = table(texts["balance"], "| Dátum | Muži")
    history = [[int(r[0][:4]), integer(r[3])] for r in history_rows]
    assert [r[0] for r in history] == list(range(2021, 2027))
    projection = [[integer(x) for x in r] for r in table(texts["demography"], "| Rok | Nižší")]
    assert [r[0] for r in projection] == list(range(2026, 2041))
    opening = history[-1][1]
    assert all(r[1:] == [opening + (r[0] - 2026) * rate for rate in (-152, -165, -197)]
               for r in projection)
    balance = [[2023, 93, 228, 191, 253], [2025, 79, 201, 197, 240]]
    for year, born, died, arrivals, departures in balance:
        assert dict(history)[year + 1] - dict(history)[year] == born - died + arrivals - departures

    finance = [[int(r[0]), *[money(x) for x in r[1:5]]]
               for r in table(texts["finance"], "| Rok | Celkové príjmy")]
    assert len(finance) == 5 and all(r[1] - r[2] == r[3] for r in finance)
    fiscal_scenarios = [[r[0], *[money(v) for v in r[1:]]] for r in
                        table(texts["finance"], "| Variant · variabilná časť")]
    assert len(fiscal_scenarios) == 3
    housing_table = table(texts["housing"], "| Rok | 1970")
    stock = list(zip([1970, 1980, 1991, 2001, 2011, 2021],
                     [integer(v) for v in housing_table[0][1:]], strict=True))
    labour = [[i, integer(r[1]), *[int(Decimal(v.replace(",", ".")) * 100) for v in r[2:4]]]
              for i, r in enumerate(table(texts["labour"], "| Mesiac 2025"), 1)]
    assert len(labour) == 12
    assert labour[-1] == [12, 727, 617, 428]
    locations = table(texts["capacity"], "| FPB | Lokalita")
    assert [integer(r[5]) for r in locations] == [14, 128, 142]
    # Explicit, narrow facts from the hash-pinned reports. Changed text requires review.
    anchors = {
        "finance": ("95,6 %", "95,0 %", "14 619 €", "523 842", "509 223",
                    "6 251 000", "6 126 167", "6 242 952,33", "542 700,89"),
        "capacity": ("196 bytov", "588 obyvateľov", "9-1-66", "99,96 %"),
        "strategy": ("17 záznamov", "cieľ 3", "cieľ 1", "cieľ 10 km"),
        "mining": ("26 a 27", "PD (004)", "PD (005)", "HTTP 503"),
        "labour": ("6,64 %",),
    }
    for key, needles in anchors.items():
        if not all(s in texts[key] for s in needles):
            raise ValueError(f"Missing reviewed selector in {key}")
    return dict(
        edition="2026-12-19", municipality="513997", horizon=2040,
        evidence=evidence, history=history, projection=projection, balance=balance,
        finance=finance, fiscal_scenarios=fiscal_scenarios, stock=stock, labour=labour,
        finance_checks=dict(approved_reported_cents=50922300, approved_sum_cents=52384200,
                            published_pct_tenths=956, calculated_pct_tenths=950,
                            debt_reported_cents=54270089,
                            dpfo_initial_cents=625100000, dpfo_june_cents=612616700,
                            dpfo_actual_cents=624295233),
        housing_assumptions=[2, 2.5, 3], historical_units=integer(locations[-1][5]),
        historical_localities=[
            dict(block=r[0], name=r[1], residential_ha=r[2], units=integer(r[5]), people=integer(r[6]))
            for r in locations[:-1]
        ],
        draft=dict(blocks=16, units_in_network_table=196, residents=588,
                   missing_block="9-1-66", sheets=19),
        capacity_available=None, geology_counts=None, verified_geology_coverage=None,
        annual_construction=None, age_projection=None, legal_debt_assessment=None,
        women_pdu_bp=664, strategy=dict(sample=17, measures=[
            ["1.1.1", "Sociálne zariadenia", 3, "zariadenia", "67, 102"],
            ["2.1.1", "Revitalizácia banského areálu", 1, "areál", "71, 105"],
            ["3.1.1", "Rekonštrukcia miestnych ciest", 10, "km", "72, 107"],
        ]),
        geology=dict(deposits=["26", "27"], burdens=["PD (004)", "PD (005)"],
                     spatial_layers_available=0, spatial_layers_requested=4),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=PORTAL / "data" / "evidence.json")
    args = parser.parse_args()
    pins = json.loads((PORTAL / "data" / "report-pins.json").read_text())
    args.out.write_text(json.dumps(derive(pins), ensure_ascii=False, sort_keys=True, indent=2)
                        + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
