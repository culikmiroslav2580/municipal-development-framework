"""Build the Slovak, offline-first Handlová publication from reviewed extracts."""
# ruff: noqa: E501
import argparse
import hashlib
import html
import json
import math
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import urlsplit

BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))
import data_health  # noqa: E402
import search_index  # noqa: E402
import grant_radar as grants  # noqa: E402
from legislative_relevance import PRIORITIES, canonical_url, triage, working_queue  # noqa: E402

D = json.loads((BASE / "data/evidence.json").read_text())
B = json.loads((BASE / "data/boundary.json").read_text())
REPO = "https://github.com/culikmiroslav2580/municipal-development-framework"
# Shared presentation identity and information architecture; analytical inputs stay separate.
UI = {"name": "Handlová 2040", "municipality": "Handlová", "edition": "19. 12. 2026"}
PAGE_LABELS = {"index":"Úvod","analytika":"Mesto v číslach","demografia":"Obyvatelia","financie":"Financie","byvanie":"Bývanie","uzemie":"Územie a geológia","praca":"Trh práce","legislativa":"Zákony a termíny","kalkulacky":"Kalkulačky","strategia":"Plány a dotácie","metodika":"Metodika a zdroje"}
SECTIONS = [["index","Úvod",[]],["analytika","Mesto v číslach",["demografia","financie","byvanie","uzemie","praca"]],["legislativa","Zákony a termíny",[]],["kalkulacky","Kalkulačky",[]],["strategia","Plány a dotácie",["metodika"]]]


RADAR_URL = "https://handlova-2040.vercel.app/legislativa.html"
ALERT_FEED = "legislative-alerts.xml"
ALERT_LIMIT = 40
COLORS = ["#237765", "#176d81", "#a45e20"]
SCENARIOS = ["Nižší úbytok", "Referenčný", "Vyšší úbytok"]
MONTHS = ["Január", "Február", "Marec", "Apríl", "Máj", "Jún", "Júl", "August", "September", "Október", "November", "December"]


def esc(value):
    return html.escape(str(value), quote=True)


def num(n):
    return f"{n:,}".replace(",", " ").replace("-", "−")


def euro(cents):
    return f"{cents / 100:,.2f}".replace(",", " ").replace(".", ",").replace("-", "−") + " €"


def pct(bp):
    return f"{bp / 100:.2f}".replace(".", ",") + " %"


def table(title, cols, rows, numeric=()):
    th = "".join(f'<th scope="col" class="{"num" if i in numeric else ""}">{esc(c)}</th>' for i, c in enumerate(cols))
    tr = "".join("<tr>" + "".join(f'<td class="{"num" if i in numeric else ""}">{esc(v)}</td>' for i, v in enumerate(row)) + "</tr>" for row in rows)
    return f'<p class="scroll-hint">V prípade potreby posuňte tabuľku vodorovne.</p><div class="table-scroll" tabindex="0" role="region" aria-label="{esc(title)}"><table><caption class="sr-only">{esc(title)}</caption><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'


def source(*keys):
    links = " · ".join(f'<a href="{esc(D["evidence"][k]["url"])}">{esc(D["evidence"][k]["title"])}</a>' for k in keys)
    return f'<p class="source">Zdroje: {links} · <a href="metodika.html#zdroje">register zdrojov</a></p>'


def badge(label, kind="context"):
    return f'<span class="badge {kind}">{label}</span>'


def metric(label, value, detail, emphasis=False, ident=""):
    return f'<div class="metric{" emphasis" if emphasis else ""}"><span class="label">{label}</span><strong class="value"{" id="+chr(34)+ident+chr(34) if ident else ""}>{value}</strong><span class="detail">{detail}</span></div>'


def card(content, title=None, ident=""):
    anchor = f' id="{esc(ident)}"' if ident else ""
    return f'<section class="card"{anchor}>' + (f"<h2>{title}</h2>" if title else "") + content + "</section>"


def note(content, warning=False):
    return f'<aside class="note{" warning" if warning else ""}">{content}</aside>'


def heading(title, intro):
    return f'<h1>{title}</h1><p class="intro">{intro}</p>'


def chart(title, labels, series, lo, hi, ticks, formatter=num, ident="", marker=False):
    # A true shared scale. None skips unavailable positions, and cannot be rendered as zero.
    x = lambda i: 54 + i / (len(labels) - 1) * 626  # noqa: E731
    y = lambda n: 205 - (n - lo) / (hi - lo) * 174  # noqa: E731
    parts = [f'<svg class="chart" id="{ident}" viewBox="0 0 700 245" role="img" aria-label="{esc(title)}"><title>{esc(title)}</title>']
    for tick in ticks:
        pos = y(tick)
        parts.append(f'<line class="gridline" x1="54" x2="680" y1="{pos:.2f}" y2="{pos:.2f}"/><text x="49" y="{pos+4:.2f}" text-anchor="end">{esc(formatter(tick))}</text>')
    for i, label in enumerate(labels):
        if i in (0, len(labels)-1) or i % max(1, math.ceil(len(labels)/6)) == 0:
            parts.append(f'<text x="{x(i):.2f}" y="229" text-anchor="middle">{esc(label)}</text>')
    legends = []
    for name, values, color, dashed, idx in series:
        coords = " ".join(f"{x(i):.2f},{y(v):.2f}" for i, v in enumerate(values) if v is not None)
        extra = f' data-series="{idx}"' if idx is not None else ""
        parts.append(f'<polyline points="{coords}" stroke="{color}" class="{"conditional-line" if dashed else ""}"{extra}/>')
        legends.append(f'<span><i style="background:{color}"></i>{esc(name)}{" (scenár)" if dashed else ""}</span>')
    if marker:
        parts.append('<line class="marker" x1="680" x2="680" y1="31" y2="205" hidden/>')
    return '<div class="legend">' + "".join(legends) + f'</div><p class="scroll-hint">Graf môžete posúvať vodorovne.</p><div class="chart-scroll" tabindex="0" role="region" aria-label="{esc(title)}">' + "".join(parts) + "</svg></div>"


def scenario_chart():
    return chart("Tri podmienené populačné scenáre, hodnoty v tabuľke", [r[0] for r in D["projection"]],
                 [(name, [r[i] for r in D["projection"]], COLORS[i-1], True, i) for i, name in enumerate(SCENARIOS, 1)],
                 12000, 16000, range(12000, 16001, 1000), ident="scenario-chart", marker=True)


def projection_controls(housing=False):
    options = "".join(f'<option value="{i}"{" selected" if i == 2 else ""}>{name}</option>' for i, name in enumerate(SCENARIOS, 1))
    occupancy = '<label>Osoby na byt<select id="occupancy"><option value="2">2</option><option value="2.5" selected>2,5</option><option value="3">3</option></select></label>' if housing else ""
    end = D["projection"][-1][2]
    return f'<div class="controls js-only" data-enhance hidden><label>Scenár<select id="scenario">{options}</select></label><label>Rok <output id="year-value">2040</output><input id="year" type="range" min="2026" max="2040" value="2040"></label>{occupancy}</div><div class="hero-metrics" aria-live="polite">{metric("Obyvatelia v zvolenom roku", num(end), '<span id="projection-delta">−2 310 osôb od 1. 1. 2026</span>', True, "projection-result")}{metric("Ilustračný počet obývaných bytov", num(math.ceil(end/2.5)), "Pri zvolenom predpoklade obsadenosti", ident="housing-result") if housing else metric("Východisko 1. 1. 2026", num(D["history"][-1][1]), "Mestská evidencia")}</div><noscript><p class="hint">Zobrazený referenčný scenár 2040; všetky hodnoty sú v tabuľke.</p></noscript>'


def projection_table():
    return table("Stav k 1. januáru, 2026–2040", ["Rok", *SCENARIOS], [[r[0], *[num(v) for v in r[1:]]] for r in D["projection"]], (1, 2, 3))


def overview():
    h = D["history"]
    p = D["projection"]
    labels = [r[0] for r in h] + [r[0] for r in p[1:]]
    graph = chart("Pozorovaný stav 2021–2026 a podmienené scenáre do 2040", labels,
                  [("Mestská evidencia", [r[1] for r in h]+[None]*14, "#153a37", False, None),
                   *[(n, [None]*5+[r[i] for r in p], COLORS[i-1], True, None) for i,n in enumerate(SCENARIOS,1)]],
                  12000, 17000, range(12000,17001,1000), ident="overview-chart")
    topics = [("financie", "Rozpočet a financie", "5 rokov účtov, kontrolné rozdiely a bežné saldo."),
              ("byvanie", "Bývanie", "Historický fond a citlivosti obsadenosti."),
              ("uzemie", "Územie a geológia", "Mapa hranice mesta, plánovacie a geologické podklady."),
              ("praca", "Trh práce", "Mesačný vývoj a historické údaje."),
              ("strategia", "Program rozvoja", "Výberový audit cieľov PRM 2022–2030."),
              ("metodika", "Naša metodika", "Postupy fáz 0–8, dôkazy, zdroje a obmedzenia.")]
    return '<div class="lead"><div>' + heading("Handlová 2040", "Analytický portál rozvoja mesta. Demografia, verejné financie, bývanie, územné plánovanie a pracovný trh v jednom prehľade.") + '</div><div class="hero-metrics">' + metric("Obyvatelia · 1. 1. 2026", num(h[-1][1]), "Pozorovaný stav", True) + metric("Obyvatelia · 1. 1. 2040", num(p[-1][2]), "Referenčný scenár") + '</div></div>' + card('<div class="section-label"><h2>Vývoj počtu obyvateľov</h2>'+badge("Podmienené scenáre", "conditional")+'</div>'+ graph + '<details><summary>Presné hodnoty grafu</summary>'+table("Pozorované stavy",["Rok","Obyvatelia"],[[r[0],num(r[1])] for r in h],(1,))+projection_table()+'</details>' + '<p class="hint">Plné čiary označujú skutočný počet obyvateľov, prerušované čiary možné scenáre po 1. 1. 2026.</p><a class="button" href="demografia.html">Preskúmať scenáre →</a>'+source("demography","balance")) + '<h2>Oblasti rozvoja</h2><div class="grid three">'+ "".join(f'<a class="topic-card" href="{k}.html"><h3>{t}<span aria-hidden="true">→</span></h3><p>{d}</p></a>' for k,t,d in topics) + '</div>' + note("Dátový stav niektorých modulov je čiastočný. Aktuálna disponibilná stavebná kapacita a geologické priestorové metriky zostávajú neurčené.", True)


def demography():
    history = D["history"]
    worst = min(b[1] - a[1] for a, b in zip(history, history[1:]))
    stressed = history[-1][1] + (2040-history[-1][0])*worst
    stress = card(metric("Stresový variant · 2040", num(stressed), f"Opakovanie najväčšieho pozorovaného ročného úbytku ({num(worst)} osôb)") + note("Samostatná citlivosť, nie pravdepodobnostný interval ani prognóza. Neprenáša sa automaticky do rozpočtového simulátora. Bez vekových kohort nemožno spoľahlivo odhadnúť štruktúru obyvateľstva.") + source("demography"), "Citlivosť na silnejší úbytok")
    return heading("Obyvatelia Handlovej", "Koľko ľudí v meste žije, ako sa počet menil a aký by mohol byť v roku 2040. Scenáre závisia od predpokladaného ročného úbytku, nie sú predpoveďou.") + card(projection_controls()+scenario_chart()+note("Ročné úbytky −152, −165 a −197 osôb. Scenáre nie sú intervalom spoľahlivosti. Vekové projekcie nie sú k dispozícii.")+projection_table()+source("demography"), "Scenáre 2026–2040") + stress + card(table("Pozorované stavy", ["Rok", "Obyvatelia"], [[r[0],num(r[1])] for r in D["history"]],(1,))+table("Doložené ročné bilancie", ["Rok","Narodení","Zomretí","Prisťahovaní","Odsťahovaní","Zmena"], [[*r,r[1]-r[2]+r[3]-r[4]] for r in D["balance"]],(1,2,3,4,5))+source("balance"),"Pozorované stavy a pohyb", ident="pohyb-obyvatelov")


def finance_chart(f):
    return chart("Celkové príjmy a výdavky v miliónoch eur", [r[0] for r in f],[(name,[r[i]/1e8 for r in f],COLORS[i-1],False,None) for i,name in [(1,"Príjmy"),(2,"Výdavky")]],0,22,[0,5,10,15,20],lambda x:f"{x} M",ident="finance-chart",marker=True)


def finance():
    f=D["finance"]
    options="".join(f'<option{" selected" if r[0]==2025 else ""}>{r[0]}</option>' for r in f)
    controls=f'<div class="controls js-only" data-enhance hidden><label>Rozpočtový rok<select id="finance-year">{options}</select></label></div>'
    values='<div class="grid" aria-live="polite">'+"".join(metric(label,euro(f[-1][i]),detail,i==3,ident) for i,label,detail,ident in [(1,"Celkové príjmy","Vrátane finančných operácií","fin-income"),(2,"Celkové výdavky","Vrátane finančných operácií","fin-expense"),(3,"Hrubé saldo","Rozdiel celkových príjmov a výdavkov","fin-balance"),(4,"Bežné saldo","Bežné príjmy mínus výdavky","fin-current")])+'</div>'
    graph=finance_chart(f)
    c=D["finance_checks"]
    checks=table("Kontrolné rozdiely účtu 2025",["Kontrola","Publikované","Prepočet","Rozdiel"],[["Schválené príjmy RO, s. 9",euro(c["approved_reported_cents"]),euro(c["approved_sum_cents"]),euro(c["approved_reported_cents"]-c["approved_sum_cents"])],["Plnenie RO, s. 3","95,6 %","95,0 %","+0,6 p. b."],["Plnenie ZŠ, s. 9","100,9 %","100,8 %","+0,1 p. b."]],(1,2,3))
    return heading("Ako mesto hospodári","Príjmy, výdavky a ich rozdiel v rokoch 2021–2025. Sumy sú v eurách daného roka, bez prepočtu na dnešné ceny. Nie všetky údaje sú dostupné.")+'<p><a class="button secondary" href="kalkulacky.html#budget-impact">Vyskúšať rozpočtový simulátor →</a></p>'+card(controls+values+graph+table("Skutočnosť, €",["Rok","Celkové príjmy","Celkové výdavky","Hrubé saldo","Bežné saldo"],[[r[0],*[euro(v) for v in r[1:]]] for r in f],(1,2,3,4))+source("finance"),"Rozpočtová bilancia", ident="rozpoctova-bilancia")+card(checks+note("Rezíduum −14 619 € sa týka schváleného plánu; skutočnosť RO je na oboch stranách 650 409,80 €. Plnenie je podiel skutočnosti a upraveného rozpočtu. Rozdiely vyžadujú vysvetlenie mesta a samy nedokazujú stratu peňazí.",True)+source("finance"),"Nezrovnalosti v záverečnom účte 2025", ident="kontrolne-rozdiely")+card(table("DPFO a dlh",["Ukazovateľ","Hodnota"],[["DPFO · pôvodná prognóza",euro(c["dpfo_initial_cents"])],["DPFO · júnová prognóza",euro(c["dpfo_june_cents"])],["DPFO · vykázaná skutočnosť",euro(c["dpfo_actual_cents"])],["Vykázaný dlh podľa správy",euro(c["debt_reported_cents"])],["Nezávislé zákonné posúdenie dlhu","Nedostupné"]],(1,))+note("Rozsah prognózy a skutočnosti DPFO nie je nezávisle zjednotený. Úplná právna rekonciliácia chýba.")+source("finance"),"Podielové dane a dlh", ident="podielove-dane-dlh")+card('<p>Porovnajte štyri rozpočtové scenáre s podielovými daňami podľa podkladov MF SR a s citlivosťou príjmov aj výdavkov na populáciu.</p><a href="kalkulacky.html#budget-impact">Otvoriť rozpočtový simulátor</a>', "Finančné citlivosti 2040")


def housing():
    rows=[[r[0],name,*[num(math.ceil(r[i]/o)) for o in D["housing_assumptions"]]] for r in D["projection"] for i,name in enumerate(SCENARIOS,1)]
    graph=chart("Historické záznamy bytov", [r[0] for r in D["stock"]],[("Vykázané počty",[r[1] for r in D["stock"]],COLORS[0],False,None)],0,7000,[0,2000,4000,6000],ident="stock-chart")
    return heading("Bývanie","Koľko bytov bolo evidovaných a ako sa môže meniť počet obývaných bytov podľa počtu ľudí v domácnosti. Nejde o predpoveď novej výstavby.")+card(graph+table("Historické údaje",["Rok sčítania","Vykázaný počet bytov"],[[r[0],num(r[1])] for r in D["stock"]],(1,))+note("V roku 2021 ide o 6 032 obývaných bytov. Staršie definície nemusia byť porovnateľné; štatistika novej výstavby a použiteľný fond chýbajú.")+source("housing"),"Bytový fond", ident="bytovy-fond")+card(projection_controls(True)+scenario_chart()+note("Výpočet zaokrúhľuje obyvateľov / predpokladanú obsadenosť nahor. Ide o ilustračný počet obývaných bytov, nie o počet nových potrebných bytov ani predpoveď domácností.")+table("Citlivosť obývaných bytov",["Rok","Scenár","2 osoby","2,5 osoby","3 osoby"],rows,(2,3,4))+source("housing","demography"),"Model obsadenosti", ident="model-obsadenosti")


def historical_localities():
    rows = [[r["name"], r["block"], r["residential_ha"], num(r["units"]), num(r["people"])]
            for r in D["historical_localities"]]
    return card(
        table("Rozvojové lokality v plánovacom horizonte 2020",
              ["Lokalita", "Funkčný blok", "Obytná plocha (ha)", "Plánované byty", "Osoby"],
              rows, (2, 3, 4))
        + note("Počty pochádzajú zo smernej tabuľky 1 pre horizont 2020. "
               "Na určenie zostávajúcej kapacity treba overiť realizovanú výstavbu, "
               "účinné regulatívy a dostupnosť sietí. Pre Pstruháre plán vyžaduje "
               "nad 520 m n. m. riešiť zásobovanie vodou dotláčacou stanicou.")
        + source("capacity"), "Lokality historického plánu", ident="historicke-lokality")


def proposed_localities():
    draft = D["draft"]
    rows = [[r["block"],
             num(r["units_in_power_table"]) if r["units_in_power_table"] is not None else "Neznáme",
             num(r["residents_in_water_table"]) if r["residents_in_water_table"] is not None else "Neznáme",
             "Neurčená"] for r in draft["localities"]]
    rows.append(["Spolu (15 blokov)", num(draft["units_in_network_table"]),
                 num(draft["residents"]), "Neurčená"])
    return card(
        note("Návrh ZaD 4 – účinnosť nepotvrdená. "
             "Bilancie na s. 21 a 23 uvádzajú spolu 196 bytov, 588 obyvateľov "
             "a 646,8 kW návrhového súčasného zaťaženia (196 × 11 kW × 0,3). "
             "Nejde o potvrdenú rezervu sietí ani počet realizovateľných bytov.", True)
        + table("Navrhované FPB pre rodinné domy", ["FPB", "Byty – bilancia elektriny",
              "Osoby – bilancia vody", "Disponibilná kapacita"], rows, (1, 2))
        + note("S. 16 sprievodnej správy: 16 navrhovaných FPB; "
               "15 je uvedených v bilanciách, 9-1-66 nie. "
               "Zdrojové PDF a hodnoty oboch tabuliek boli overené 29. 12. 2026. "
               "Mapové rámy 19 výkresov zasahujú približne 99,96 % plochy mesta, "
               "čo nie je pokrytie účinnými regulatívmi.")
        + source("capacity_localities", "capacity"), "Lokality návrhu ZaD 4", ident="navrh-lokality")


def capacity_requirements():
    return card(table("Podklady potrebné na výpočet", ["Podklad", "Stav"],
        [["Úplné účinné znenie a schvaľovací akt ZaD 4", "Nepotvrdené"],
         ["Vektorové hranice FPB a záväzné regulatívy", "Neoverené"],
         ["Povodne, pôda, ochrana prírody, pamiatky, geológia", "Pokrytie neoverené"],
         ["Realizovaná výstavba, existujúce budovy", "Neoverené"],
         ["Disponibilná kapacita vody, kanalizácie a elektriny", "Neoverená"]])
        + note("Chýbajúci podklad neznamená nulové obmedzenie. "
               "Aktuálny počet dostupných bytov zostáva neurčený (PARTIAL).", True)
        + source("capacity"), "Čo ešte treba overiť")



def geology_registry():
    data = D["geology"]
    rows = []
    for layer in data["registry_screen"]:
        area = layer["overlap_m2_cents"]
        km2 = f"{area / 100_000_000:.2f}".replace(".", ",") if area is not None else "—"
        rows.append([layer["name"], num(layer["envelope_records"]),
                     num(layer["intersecting_records"]), km2])
    return card(
        table("Register – zosúladené dotazy", ["Vrstva ŠGÚDŠ", "Záznamy v obálke",
              "Záznamy s prienikom do obce", "Plocha prieniku (km²)"], rows, (1, 2, 3))
        + note("Overené 29. 12. 2026: 4 zo 4 dotazov. Nula pri líniách znamená "
               "nulový počet záznamov v tomto dotaze, nie absenciu banských diel. "
               "Plochy dvoch mierok zosuvov sa nesčítavajú. Nejde o výmeru "
               "nebezpečných ani nezastavateľných pozemkov.", True)
        + note("Geometrie nezverejňujeme. Úplnosť a aktuálnosť registra, aktivita "
               "jednotlivých javov, prienik s účinnými FPB a odborné posúdenie "
               "konkrétneho miesta ostávajú neoverené.")
        + source("mining_recovery"), "Priestorový výrez geologického registra", ident="geologicky-register")



def territory():
    layer=f'<svg id="boundary-map" class="map-svg" viewBox="{B["viewBox"]}" tabindex="0" role="img" aria-label="Zjednodušená administratívna hranica mesta Handlová. Šípky posúvajú mapu, plus a mínus približujú, Enter vyberie obec."><title>Administratívna hranica obce 513997</title><path id="boundary-path" d="{esc(B["path"])}"/></svg>'
    controls='<div class="map-tools js-only" data-enhance hidden><button id="map-plus" aria-label="+ Priblížiť mapu" title="Priblížiť">+</button><button id="map-minus" aria-label="− Oddialiť mapu" title="Oddialiť">−</button><button id="map-reset" aria-label="↺ Obnoviť rozsah mapy" title="Obnoviť rozsah">↺</button></div>'
    area = f'{B["area_m2"]/1e6:.2f}'.replace(".", ",")
    info=f'<div class="map-details"><h3>Vrstvy mapy</h3><div data-enhance hidden><label><input id="boundary-toggle" type="checkbox" checked> Hranica obce 513997</label><form id="map-search"><label for="map-query">Vyhľadať obec</label><input id="map-query" type="search" placeholder="Handlová alebo 513997"><button class="button" type="submit">Hľadať</button></form></div><p id="map-result" aria-live="polite">Handlová · obec 513997</p><p>{badge("Dostupná","observed")} Hranica obce</p><p>{badge("Nezobrazené","unavailable")} FPB, parcely, geologické geometrie</p><p class="hint" data-enhance hidden>Mapu priblížite tlačidlami + a −, klávesnicou alebo dvoma prstami. Na posun stránky potiahnite jedným prstom zvislo. Koliesko myši približuje až po kliknutí na mapu.</p><p class="hint">Bez podkladovej mapy. Plocha pripnutej geometrie {area} km²; zjednodušenie 25 m. Nepoužívať na meranie, parcelné alebo právne posúdenie.</p><p class="source">{esc(B["attribution"])} · <a href="{esc(B["source"])}">ZBGIS WFS</a> · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>; upravená geometria.</p></div>'
    return heading("Územie a geológia","Pozrite si mapu hranice mesta a dostupné podklady o tom, kde sa uvažovalo o výstavbe a kde môžu byť geologické obmedzenia. Mapa nepotvrdzuje stavebné povolenie ani bezpečnosť parcely.")+card('<div class="map-layout"><div class="map-stage">'+layer+controls+'<div class="map-label">Handlová · administratívna hranica · orientačné zobrazenie</div></div>'+info+'</div>')+card(table("Územný plán – oddelené podklady",["Podklad","Počet bytov","Rozsah"],[["Historický horizont 2020",D["historical_units"],"Plánovaný súčet"],["Návrh ZaD 4, bilancia sietí",D["draft"]["units_in_network_table"],f'{sum(r["design_table_entry"] for r in D["draft"]["localities"])} zo {D["draft"]["blocks"]} blokov, {D["draft"]["residents"]} obyvateľov'],["Aktuálna disponibilná kapacita","Neurčená","Neúplné a časovo nezhodné podklady"]],(1,))+note("Blok 9-1-66 chýba v oboch bilanciách sietí. Návrh nie je potvrdený ako účinný plán. Hodnoty 142 a 196 sa nesčítavajú.",True)+source("capacity"),"Územný plán a kapacita", ident="uzemny-plan")+historical_localities()+proposed_localities()+capacity_requirements()+card(table("Geologický dokument a priestorové pokrytie",["Jav","Dokumentovaný stav"],[["Ložiská uhlia","26, 27"],["Evidované sanované záťaže","PD (004), PD (005)"],["Staré banské diela, zosuvy, radón","Uvedené v stanovisku"],["Register odborných vrstiev","4 zo 4 dotazov zosúladené 29. 12. 2026"],["Úplný rozsah rizík a vhodnosť výstavby","Neurčené"]])+note("Chýbajúce vrstvy neznamenajú neprítomnosť javov. Z dokumentu ani z mapy nemožno odvodiť individuálne geologické riziko.",True)+source("mining"),"Geologické podmienky", ident="geologicke-podmienky")+geology_registry()


def labour_snapshot():
    path = BASE / "data/labour-snapshot.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def current_labour():
    snap = labour_snapshot()
    picks = snap.get("observations", [])
    if not picks:
        return note("Novšie údaje nie sú overené. Nižšie je historický prehľad za rok 2025.", True)
    last = picks[-1]
    values = last["values"]
    city = values["handlova"]
    district = values["district_municipality_aggregate"]
    status = "Posledná úspešná kontrola " + esc(snap.get("last_success") or "neznáma")
    if snap.get("status") != "success":
        status += " · Posledný zber " + esc(snap.get("checked_on")) + " neúspešný; zachované staršie overené údaje."
    detail = note(f"Referenčné obdobie: {esc(last['month'])}. {status}. Údaj nie je aktuálny stav v reálnom čase.", snap.get("status") != "success")
    metrics = '<div class="grid">' + metric("Evidovaní uchádzači", num(city["registered"]), "Počet osôb", True) + metric("PDU Handlová", pct(round(city["pdu_pct"] * 100)), "Disponibilní UoZ v produktívnom veku") + metric("PDU súhrn obcí okresu", pct(round(district["pdu_pct"] * 100)), "52 obcí vrátane Handlovej") + '</div>'
    rows = [[r["month"], num(r["values"]["handlova"]["registered"]), pct(round(r["values"]["handlova"]["pdu_pct"]*100)), pct(round(r["values"]["district_municipality_aggregate"]["pdu_pct"]*100))] for r in picks]
    sources = '<p class="source">' + radar_link(last["url"], "Originálny XLSX posledného obdobia") + ' · <a href="source/data/labour-snapshot.json">Všetky obdobia, odkazy a SHA-256</a></p>'
    return card(detail + metrics + table("Novšie mesačné údaje ÚPSVaR", ["Mesiac","UoZ","PDU Handlová","PDU okres"], rows, (1,2,3)) + sources, "Najnovšie overené údaje")


def labour():
    rows=D["labour"]
    options="".join(f'<option value="{i}"{" selected" if i==12 else ""}>{m}</option>' for i,m in enumerate(MONTHS,1))
    metrics='<div class="grid" aria-live="polite">'+metric("Evidovaní uchádzači",num(rows[-1][1]),"Počet osôb",True,"labour-count")+metric("PDU Handlová",pct(rows[-1][2]),"Disponibilní UoZ v produktívnom veku",ident="labour-city")+metric("PDU súhrn obcí okresu",pct(rows[-1][3]),"52 obcí vrátane Handlovej",ident="labour-district")+metric("Rozdiel","1,89 p. b.","Handlová mínus súhrn obcí",ident="labour-gap")+'</div>'
    graph=chart("PDU v Handlovej a súhrne okresu po mesiacoch", [m[:3] for m in MONTHS],[(s,[r[i]/100 for r in rows],COLORS[i-2],False,None) for i,s in [(2,"Handlová"),(3,"Súhrn obcí okresu")]],0,8,[0,2,4,6,8],lambda n:f"{n} %",ident="labour-chart",marker=True)
    return heading("Práca a nezamestnanosť","Mesačné údaje úradu práce o evidovaných uchádzačoch v Handlovej a v okrese Prievidza. Ukazovateľ PDU je podiel disponibilných uchádzačov v produktívnom veku, nie všeobecná miera nezamestnanosti.")+current_labour()+card(f'<div class="controls js-only" data-enhance hidden><label>Mesiac 2025<select id="labour-month">{options}</select></label></div>'+metrics+graph+table("Mesačný prehľad 2025",["Mesiac","UoZ","PDU Handlová","PDU okres"],[[MONTHS[r[0]-1],num(r[1]),pct(r[2]),pct(r[3])] for r in rows],(1,2,3))+note("PDU je podiel registrovaných disponibilných uchádzačov v produktívnom veku na obyvateľoch v produktívnom veku. Nejde o výberovú mieru nezamestnanosti VZPS. Súhrn okresu je vážený obyvateľstvom, nie priemer percent.")+source("labour"),"Historický prehľad · 2025")


def strategy():
    return heading("Plány, investície a dotácie","Čo je doložené v dokumentoch mesta, aké investície sú sledované a ktoré možnosti financovania stoja za preverenie. Oznámená priorita ani dotačná výzva ešte neznamená schválený projekt.")+card(table("Vybrané plánované indikátory PRM",["Kód","Opatrenie","Plánovaný cieľ","Fyzické strany PDF"],[[r[0],r[1],f"{r[2]} {r[3]}",r[4]] for r in D["strategy"]["measures"]])+note("Ide o ciele programu, nie doklad realizovaných projektov. Schvaľovacie uznesenie, dodatky a ročné vyhodnotenia treba doplniť.",True)+source("strategy"),"Ciele a dôkazy", ident="program-rozvoja")


def methodology():
    sections = [
        ("Fázy 0–1 · identita a dáta", "Pilot používa obec Handlová (513997), okres Prievidza. Najprv identifikujeme územie, platnosť a definície ukazovateľov. Surové zdroje, kontrakty, výstupy a verzie metodiky v analytických moduloch sa evidujú SHA-256. Portál číta úzky výrez z pripnutých správ; nepredstavuje nový nezávislý replay všetkých originálov."),
        ("Fáza 2 · demografia", "P(t+1) = P(t) + narodení − zomretí + prisťahovaní − odsťahovaní + korekcia. Doložené bilancie za 2023 a 2025 majú nulové rezíduum; korekcie a úplné toky ostatných rokov nie sú doložené. Východisko 15 595 k 1. 1. 2026; P(t) = 15 595 + (t − 2026) × d, kde d = −152, −165 alebo −197. Holdout 2025–2026 z tréningu 2023–2024: lineárna chyba −45 a −77 osôb; dva kroky nevalidujú dlhý horizont. Bez vekových kohort, pravdepodobností a intervalov spoľahlivosti."),
        ("Fáza 3 · program rozvoja", "Jednotkou auditu je tvrdenie, dôkaz (fyzická strana PDF), verdikt a väzba opatrenia na indikátor a rozpočet. Vzorka 17 záznamov, tri opatrenia; plánovaný cieľ je odlišný od realizácie. Bez kompletných dodatkov, uznesenia a nezávislej recenzie ostáva výberový audit čiastočný."),
        ("Fáza 4 · financie", "Rozlišujeme schválený rozpočet, upravený rozpočet a skutočnosť. Hodnoty portálu sú nominálne, bez CPI. Celkové saldo vrátane finančných operácií = príjmy − výdavky; bežné saldo je samostatné. Plnenie = 100 × skutočnosť / upravený rozpočet toho istého riadka, zaokrúhľovanie ROUND_HALF_UP na jedno desatinné miesto. Uchovávame pôvodné aj prepočítané čísla, vrátane −14 619 €, 95,6 % oproti 95,0 % a 100,9 % oproti 100,8 %. Pri DPFO nezamieňame prognózu so skutočnosťou; bez porovnateľných menovateľov a právnej rekonciliácie nehodnotíme zákonnosť dlhu. Rozpočtový simulátor P0.1 používa podklady MF SR pre DPFO 2026 a 2027. Pre ďalšie roky modeluje demografickú citlivosť s ročným posunom, tri zložky príjmov a oddelené nákladové indexy. Vzorce a zdroje sú priamo v simulátore."),
        ("Fáza 5 · bývanie a priestor", "Fond a tok výstavby sú odlišné. Ilustrácia obsadenosti = ceil(P / q), q = 2, 2,5 alebo 3 osoby na byt. Nie je to odhad dopytu, pretože chýba použiteľný fond a kompatibilné domácnosti. Mapový výrez tvorí hranica z pripnutého ZBGIS v EPSG:5514, zjednodušená o 25 m a transformovaná na zobrazovacie súradnice SVG. Katastrálne registre C a E sa nesčítavajú. Mapové metriky sa nepočítajú zo zjednodušeného obrázku."),
        ("Fáza 6 · kapacita", "Historický plánovací horizont 2020 a návrh ZaD 4 sú samostatné súbory. Číslo 196 je neúplná bilancia 15 blokov zo 16, nie disponibilná kapacita. Účinné regulatívy, vektorové FPB, obmedzenia, siete, budovy a vhodná ponuka bývania sú otvorené. Až po ich overení možno alokovať jedinečné stavby a rozlíšiť hrubú a čistú kapacitu."),
        ("Fáza 7 · trh práce a geológia", "PDU = 100 × disponibilní registrovaní UoZ v produktívnom veku / obyvatelia produktívneho veku. Súhrn 52 obcí sa počíta zo súčtov čitateľov a menovateľov a zahŕňa Handlovú. PDU nie je VZPS. Geológia oddeľuje dokumentované javy od priestorového inventára: 29. 12. 2026 sa zosúladili štyri dotazy na odborné vrstvy. Prieniky sa počítajú so skutočnou pripnutou hranicou v EPSG:5514, polygóny sa zjednocujú samostatne pre každú mierku. Samotné null ID nie je nula; prázdny výsledok vyžaduje potvrdenie počtom. Úplné pokrytie a parcelné riziko ostávajú neurčené."),
        ("Fáza 8 · publikácia a overenie", "Statický portál je odvodený deterministicky z úzkych výrezov dôkazov. Rozlišuje pozorované, podmienené, dokumentované a nedostupné hodnoty. Tabuľky, zdroje a metodika fungujú bez JavaScriptu a sieťových požiadaviek, s interaktívnym výberom scenára, mapou a tlačou. ChatGPT/Codex pomáhal pri vývoji, extrakcii a overovaní implementácie na základe používateľského zadania. Nezávislá odborná recenzia výsledkov je samostatnou úlohou fázy 9. Automatické testy kontrolujú implementáciu a nenahrádzajú posúdenie zdrojov ani predpokladov. Portál nie je oficiálne stanovisko mesta."),
    ]
    content = heading("Metodika a zdroje","Ako vznikli analýzy Handlovej, aké údaje používame a ako interpretovať výsledky.")
    law_registry, law_snapshot = radar_data()
    grant_registry, _reviewed, grant_snapshot = grants.inputs()
    content += data_health.render(D, law_registry, law_snapshot, grant_registry,
                                  grant_snapshot, labour_snapshot())
    content += '<section class="card reading-guide" id="ako-citat"><h2>Ako čítať údaje</h2><dl><div><dt>Skutočný údaj</dt><dd>Hodnota z evidencie alebo dokumentu za uvedené obdobie. Aj pri nej môže existovať chyba alebo neúplnosť.</dd></div><div><dt>Scenár alebo model</dt><dd>Výsledok výpočtu za zvolených predpokladov. Ukazuje, čo by sa mohlo stať, nie čo sa určite stane.</dd></div><div><dt>Nedostupné alebo neoverené</dt><dd>Nemáme dostatočný podklad na uvedenie hodnoty. Neznamená to nulu.</dd></div><div><dt>Signál na preverenie</dt><dd>Odkaz alebo informácia zo sledovaného zdroja, ktorú musí odborník overiť. Nie je to potvrdená povinnosť ani nárok na dotáciu.</dd></div></dl><p><a href="#zdroje">Prejsť na pôvodné zdroje →</a></p></section>'
    content += '<article class="card method">' +"".join(f"<h2>{esc(title)}</h2><p>{esc(body)}</p>" for title,body in sections)
    content += '<h2 id="zdroje">Register zdrojov</h2><p>Správy pôvodných fáz sú pripnuté kontrolným súčtom SHA-256; originály tretích strán sa nepribaľujú. Rozsah práv je samostatne zaznamenaný v manifeste.</p>'
    for v in D["evidence"].values():
        content += f'<h3>{esc(v["title"])}</h3><p>Obdobie {esc(v["period"])} · <a href="{esc(v["url"])}">Primárny zdroj</a> · <a href="{REPO}/blob/main/docs/sk/{esc(v["report"])}">Správa a selektory</a><br><code>{esc(v["report_sha256"])}</code></p>'
    content += f'<h3>Administratívna hranica obce</h3><p>{esc(B["attribution"])} · <a href="{esc(B["source"])}">ZBGIS WFS</a> · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. Zjednodušenie a zobrazovacia transformácia. Pin normalizovanej geometrie: <code>{B["normalized_sha256"]}</code>.</p>'
    content += '<h2 id="prevadzka">Prevádzka a odborné overenie</h2><p>Handlová 2040 je nezávislý analytický pilot, nie oficiálny systém mesta ani služba s garantovanou dostupnosťou. Zatiaľ nie je určený zmluvný prevádzkovateľ, kontaktné miesto pre podporu ani SLA. Technické chyby možno hlásiť cez <a href="'+REPO+'/issues">verejný register GitHub</a>; nezadávajte tam osobné alebo dôverné údaje.</p><p>Kalkulačky pracujú lokálne v prehliadači; portál nemá účty ani serverové ukladanie ich vstupov. Nevkladajte osobné údaje. Hosting môže spracúvať technické údaje návštevy; toto nie je úplné vyhlásenie prevádzkovateľa o ochrane údajov.</p><p>Výpočty sú automaticky testované. Nezávislá odborná recenzia demografie, financií, SOZA a PPO stále čaká. <a href="'+REPO+'/blob/main/docs/sk/PILOT_READINESS.md">Register pripravenosti, kontrolný postup a verzie kalkulačiek</a>.</p>'
    content += '<h2>Reprodukcia a licencie</h2><p><a href="source/data/evidence.json">Dátový výrez JSON</a> · <a href="source/data/boundary.json">Mapová geometria JSON</a> · <a href="source/build.py">Generátor</a> · <a href="source/assets/site.js">JavaScript</a> · <a href="source/assets/site.css">CSS</a> · <a href="release.json">Manifest publikácie</a> · <a href="'+REPO+'">Úplný zdrojový repozitár</a>.</p><p>Pôvodný softvér <a href="LICENSES/AGPL-3.0-only.txt">AGPL-3.0-only</a>, pôvodná metodika <a href="LICENSES/CC-BY-SA-4.0.txt">CC BY-SA 4.0</a>. Práva tretích strán sa nepreberajú. Zverejňujeme vlastné agregované faktické výrezy a odvodenú licencovanú hranicu, bez kópií dokumentov tretích strán. Archívna fotografia na úvode je osobitne licencovaná pod <a href="https://creativecommons.org/licenses/by-sa/3.0/">CC BY-SA 3.0</a>; <a href="https://commons.wikimedia.org/wiki/File:Handlov%C3%A1_-_panoramio.jpg">Branik P, Handlová, 20. 8. 2010</a> (zmenšená, prekódovaná do WebP).</p></article>'
    return content


def radar_link(url, label):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        return esc(label)
    return f'<a href="{esc(url)}">{esc(label)}</a>'


def radar_data():
    registry = json.loads((BASE / "data/legislative-sources.json").read_text(encoding="utf-8"))
    path = BASE / "data/legislative-snapshot.json"
    return registry, json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def radar_health(registry, snapshot):
    """Report current monitoring gaps independently of legal findings."""
    states = {row["id"]: row for row in snapshot.get("sources", [])}
    return [(source, states.get(source["id"], {})) for source in registry["sources"]
            if states.get(source["id"], {}).get("status") not in ("baseline", "changed", "unchanged")]


def radar_health_alerts(registry, snapshot):
    alerts = []
    for source, row in radar_health(registry, snapshot):
        if row.get("status") != "error":
            continue
        # The first error after the last recovery is stable across failed retries.
        errors = [e["at"] for e in snapshot.get("history", [])
                  if e["id"] == source["id"] and e["status"] == "error"
                  and e["at"] > (row.get("last_success") or "")]
        at = min(errors) if errors else row.get("checked_at")
        if not at:
            continue
        identity = json.dumps([source["id"], at, "source_error"])
        alerts.append(dict(id="alert-" + hashlib.sha256(identity.encode()).hexdigest()[:24],
                           at=at, kind="source_error", title=f'Výpadok zdroja: {source["name"]}',
                           detail="Chýbajúci aktuálny zber; posledný úspech: " +
                           (row.get("last_success") or "žiadny") +
                           ". Overte zdroj ručne; neprítomnosť signálu neznamená neprítomnosť legislatívnej zmeny.",
                           source_url=source["url"]))
    return alerts


def radar_health_banner(registry, snapshot):
    gaps = radar_health(registry, snapshot)
    if not gaps:
        return ""
    errors = sum(row.get("status") == "error" for _, row in gaps)
    return ('<aside class="note warning" id="radar-coverage"><strong>Neúplné pokrytie zdrojov</strong> · '
            + str(errors) + ' neúspešných, ' + str(len(gaps)-errors) +
            ' čaká na úspešný zber. Neprítomnosť nového signálu nie je dôkaz, že sa legislatíva nezmenila. '
            '<a href="legislativa.html#radar-monitor">Stav zdrojov a posledný úspech</a>.</aside>')


def legislative_milestones(registry):
    return sorted([(case, milestone) for case in registry["review_cases"]
                   for milestone in case.get("milestones", [])],
                  key=lambda pair: (pair[1]["date"], pair[1]["id"]))


def legislative_calendar_html(template, registry):
    entries = []
    for case, m in legislative_milestones(registry):
        day = m["date"]
        entries.append(f'<article class="calendar-event" data-calendar-event data-date="{esc(day)}" '
                       f'data-kind="Legislatíva" id="event-{esc(m["id"])}"><div class="calendar-date">'
                       f'<time datetime="{esc(day)}">{datetime.fromisoformat(day):%d. %m. %Y}</time>'
                       f'<span data-calendar-days></span></div><div><h3>{esc(m["title"])}</h3>'
                       f'{badge(esc(m["status"]), "conditional")} <span class="hint">Legislatíva</span>'
                       f'<p>{esc(m["detail"])}</p><p class="source">'
                       + radar_link(case["references"][0]["url"], "Oficiálny zdroj") +
                       f' · <a href="#radar-case-{esc(case["id"])}">Prípad v radare</a></p></div></article>')
    result = grants.calendar_html(template.replace("<!-- legislative-deadlines -->", "".join(entries)))
    # Chronological order after joining the baseline, grants, and reviewed laws.
    marker = re.compile(r'<article class="calendar-event"[^>]*data-date="([^"]+)"[^>]*>.*?</article>', re.S)
    matches = list(marker.finditer(result))
    if matches:
        block = result[matches[0].start():matches[-1].end()]
        if not marker.sub("", block).strip():
            result = result[:matches[0].start()] + "\n".join(
                m.group() for m in sorted(matches, key=lambda m: m.group(1))) + result[matches[-1].end():]
    return result


def legislative_calendar_ics(template, registry):
    def safe(value):
        return value.replace(chr(92), chr(92)*2).replace(",", chr(92)+",").replace(";", chr(92)+";").replace("\n", chr(92)+"n").replace("\r", "")
    def fold_line(line):
        parts, width = [""], 0
        for char in line:
            size = len(char.encode())
            if width + size > 75:
                # Preserve a space at the break after the continuation marker,
                # rather than emitting literal trailing whitespace.
                trailing = len(parts[-1]) - len(parts[-1].rstrip(" "))
                parts[-1] = parts[-1].rstrip(" ")
                parts.append(" " + " " * trailing)
                width = 1 + trailing
            parts[-1] += char
            width += size
        return "\r\n".join(parts)
    lines = template.splitlines()
    events = []
    for case, m in legislative_milestones(registry):
        events.extend(["BEGIN:VEVENT", "UID:"+m["id"]+"@handlova-2040.vercel.app",
                       "DTSTAMP:"+case["checked_on"].replace("-", "")+"T000000Z",
                       "DTSTART;VALUE=DATE:"+m["date"].replace("-", ""),
                       "SUMMARY:"+safe(m["title"]), "DESCRIPTION:"+safe(m["status"]+" | "+m["detail"]),
                       "URL:"+case["references"][0]["url"],
                       "BEGIN:VALARM", "TRIGGER:-P7D", "ACTION:DISPLAY", "DESCRIPTION:"+safe(m["title"]),
                       "END:VALARM", "END:VEVENT"])
    return grants.calendar_ics("\r\n".join(lines[:-1]+[fold_line(line) for line in events]+["END:VCALENDAR", ""]))


def radar_alerts(registry, snapshot):
    """Stable alerts from monitoring history; never infer legal status or deadlines."""
    sources = {row["id"]: row for row in registry["sources"]}
    alerts = {}
    for event in snapshot.get("history", []):
        if event["status"] not in ("new_candidates", "targeted_changed") or event["id"] not in sources:
            continue
        source = sources[event["id"]]
        if event["status"] == "targeted_changed" and source.get("scope") == "targeted":
            identity = json.dumps([event["id"], event["at"], "targeted_changed"], ensure_ascii=False)
            ident = "alert-" + hashlib.sha256(identity.encode()).hexdigest()[:24]
            alerts[ident] = dict(id=ident, at=event["at"], kind="targeted_changed",
                                 title=f'Zmena sledovaného zdroja: {source["name"]}',
                                 detail="Zmenil sa text špecializovaného zdroja; obsah a právny význam treba overiť. Nejde o potvrdenú povinnosť.",
                                 source_url=source["url"])
            continue
        for item in event.get("items", []):
            priority, reason = triage(item, source, event["at"])
            if priority == "archive":
                continue
            url = canonical_url(item["url"])
            identity = json.dumps([event["id"], event["at"], url], ensure_ascii=False)
            ident = "alert-" + hashlib.sha256(identity.encode()).hexdigest()[:24]
            alerts[ident] = dict(id=ident, at=event["at"], kind="new_candidates",
                                 title=item["title"], detail=f'{PRIORITIES[priority]}: {reason}. Automatický signál, právny dopad a termín neoverené.',
                                 source_url=item["url"])
            if item.get("act_id"):
                alerts[ident]["detail"] += " Číslo predpisu: " + item["act_id"] + "; vyhlásené: " + (item.get("publication_date") or "neoverené") + "."
                if item.get("watched_relations"):
                    alerts[ident]["detail"] += " Vzťahy k sledovaným predpisom: " + ", ".join(item["watched_relations"]) + "."
    return sorted(list(alerts.values()) + radar_health_alerts(registry, snapshot), key=lambda row: (row["at"], row["id"]), reverse=True)[:ALERT_LIMIT]


def alert_feed(registry, snapshot):
    """Generate an RSS 2.0 feed with stable GUIDs and UTC publication timestamps."""
    root = ET.Element("rss", version="2.0")
    channel = ET.SubElement(root, "channel")
    for tag, value in (("title", "Handlová 2040 – legislatívny radar"),
                       ("link", RADAR_URL),
                       ("description", "Signály monitorovania zdrojov, nie overené právne povinnosti."),
                       ("language", "sk")):
        ET.SubElement(channel, tag).text = value
    if snapshot.get("checked_at"):
        ET.SubElement(channel, "lastBuildDate").text = format_datetime(datetime.fromisoformat(snapshot["checked_at"]))
    for alert in radar_alerts(registry, snapshot):
        item = ET.SubElement(channel, "item")
        for tag, value in (("title", alert["title"]),
                           ("link", RADAR_URL + "#" + alert["id"]),
                           ("description", alert["detail"] + " Zdroj: " + alert["source_url"]),
                           ("pubDate", format_datetime(datetime.fromisoformat(alert["at"])))):
            ET.SubElement(item, tag).text = value
        ET.SubElement(item, "guid", isPermaLink="false").text = RADAR_URL + "#" + alert["id"]
        ET.SubElement(item, "category").text = alert["kind"]
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def alert_panel(registry, snapshot):
    alerts = radar_alerts(registry, snapshot)
    entries = []
    for alert in alerts:
        entries.append(f'<li id="{alert["id"]}" data-radar-alert><strong>{badge("Technický výpadok" if alert["kind"] == "source_error" else "Signál na preverenie", "conditional")} {esc(alert["title"])}</strong><p>{esc(alert["detail"])}<br><time datetime="{esc(alert["at"])}">{esc(alert["at"])}</time> (UTC) · {radar_link(alert["source_url"], "Otvoriť zdroj")}</p></li>')
    body = '<p>Odber bez registrácie: pridajte <a id="radar-rss" href="' + ALERT_FEED + '">RSS kanál upozornení</a> do svojej RSS čítačky. Tá môže doručovať upozornenia podľa vlastného nastavenia. Priame e-maily a SMS portál neposiela.</p>'
    body += '<p>Kontrola prebieha denne. RSS obsahuje konkrétne nové kandidátske odkazy a zmeny textu špecializovaných zdrojov po prvom zbere. RSS a panel obsahujú aj otvorené výpadky zdrojov; všeobecné zmeny odtlačkov sú v technickej histórii. Najviac 40 posledných signálov. Nejde o potvrdené právne povinnosti.</p>'
    body += ('<ul class="radar-leads">' + "".join(entries) + '</ul>') if entries else '<p>Zatiaľ nie sú nové prioritizované signály. Prvé odtlačky zdrojov nie sú upozornenia.</p>'
    return card(body, "Automatické upozornenia")


def gazette_metadata(row):
    """Display provenance and clearly separated amendment vs citation signals."""
    if not row.get("act_id"):
        return ""
    fields = [f'<strong>Číslo predpisu:</strong> {esc(row["act_id"])}',
              f'<strong>Vyhlásené podľa Slov-Lexu:</strong> {esc(row.get("publication_date") or "—")}']
    if row.get("procedure_id"):
        fields.append("Legislatívny proces: " + esc(row["procedure_id"]))
    if row.get("effective_versions"):
        fields.append("Začiatky časových verzií (nie lehoty): " + esc(", ".join(row["effective_versions"])))
    if row.get("watched_relations"):
        fields.append("Sledované predpisy vo vzťahoch mení/ruší: " + esc(", ".join(row["watched_relations"])))
    if row.get("watched_mentions"):
        fields.append("Ďalšie citácie na preverenie (nie potvrdené novely): " + esc(", ".join(row["watched_mentions"])))
    if row.get("pdf_url"):
        fields.append(radar_link(row["pdf_url"], "Právne záväzný PDF"))
    return '<p class="hint">' + "<br>".join(fields) + '<br>Informatívne HTML; účinnosť jednotlivých ustanovení a miestny dopad vyžadujú kontrolu.</p>'


def gazette_coverage(registry, snapshot):
    source = next((s for s in registry["sources"] if s.get("format") == "gazette"), None)
    if not source:
        return ""
    state = next((s.get("gazette", {}) for s in snapshot.get("sources", []) if s["id"] == source["id"]), {})
    labels = {"missing_or_not_yet_published":"Číslo nedostupné / ešte nevyhlásené; medzera sa nepreskakuje",
              "request_limit":"Dosiahnutý limit zberu; pokračovanie nabudúce",
              "anchor_error":"Nepodarilo sa overiť predchádzajúci predpis",
              "document_error":"Chyba dokumentu; bez posunu cez chybu"}
    rows = [(year, f"{number}/{year}", labels.get(state.get("stop_by_year", {}).get(year), "Zatiaľ neoverené"))
            for year, number in sorted(state.get("next_by_year", {}).items(), reverse=True)]
    detail = table("Pokrytie po ročníkoch", ["Ročník", "Najbližšie číslo na kontrolu", "Hranica zberu"], rows) if rows else '<p>Čaká na prvú úspešnú kontrolu statických dokumentov.</p>'
    return card('<p>Nezávislý zber informatívnych vyhlásených znení Slov-Lexu od čísla ' +
                esc(str(source["start_number"])+"/"+str(source["start_year"])) +
                '. Čísla spracúva postupne, bez preskočenia chýbajúceho predpisu. '
                'Pokrýva len overený úsek; nejde o úplný register ani monitor návrhov zákonov.</p>' + detail,
                "Sekvenčný zber Zbierky zákonov")


def legislative_radar():
    registry, snapshot = radar_data()
    names = {source["id"]: source["name"] for source in registry["sources"]}
    results = {row["id"]: row for row in snapshot.get("sources", [])}
    labels = {"baseline": "Prvý odtlačok", "changed": "Zmena obsahu", "unchanged": "Bez zmeny", "error": "Nedostupný", "pending": "Čaká na prvú kontrolu", "new_leads": "Nové odkazy na preverenie", "recovered": "Monitorovanie obnovené", "new_candidates": "Nové prioritizované signály", "targeted_changed": "Zmena textu špecializovaného zdroja"}
    leads = working_queue(registry, snapshot)
    raw_count = len(snapshot.get("leads", []))
    statuses = [results.get(source["id"], {}).get("status", "pending") for source in registry["sources"]]
    success = sum(status in ("baseline", "changed", "unchanged") for status in statuses)
    errors = statuses.count("error")
    content = heading("Zákony a termíny", "Sledujte možné zmeny pravidiel pre samosprávu a dôležité termíny. Legislatívny radar je pomôcka na odborné preverenie, nie právne poradenstvo.")
    content += '<nav class="jump-nav" aria-label="Časti stránky Zákony a termíny"><a href="#kalendar">Kalendár termínov</a><a href="#radar-cases">Prípady na posúdenie</a><a href="#radar-alerts">Upozornenia</a><a href="#radar-archive">Pracovný prehľad</a><a href="#radar-monitor">Stav zberu</a><a href="#radar-history">História</a></nav>'

    content += note("Automatické nálezy sú iba odkazy na preverenie, nie potvrdené zmeny práva. Odtlačok stránky nezaručuje úplnosť. Právne povinnosti a miestne finančné dopady vyžadujú samostatnú odbornú kontrolu.")
    content += radar_health_banner(registry, snapshot)
    content += '<div class="grid three">' + metric("Signály na preverenie", num(len(leads)), f"Z {raw_count} surových odkazov; nie počet zákonov", True) + metric("Úspešný zber", f"{success}/{len(statuses)}", f"Nedostupné: {errors}; čakajú: {statuses.count('pending')}") + metric("Prípady na posúdenie", str(len(registry["review_cases"])), "Bez nezávislej odbornej recenzie") + '</div>'
    content += '<div id="radar-cases"><h2>Prioritné prípady na odborné posúdenie</h2>'
    for case in registry["review_cases"]:
        details = f'<p>{badge(PRIORITIES[case.get("priority", "review")], "conditional")} {badge(esc(case["status"]), "conditional")} {esc(case["kind"])}</p><p>{esc(case["summary"])}</p>'
        details += f'<p class="hint">{esc(case.get("priority_reason", ""))}</p><p><strong>{esc(case["date_label"])}:</strong> {esc(case["date"])} · Kontrola zdroja: {esc(case["checked_on"])}</p>'
        details += f'<p><strong>Možný dopad:</strong> {esc(case["impact"])}</p><p><strong>Navrhovaný gestor:</strong> {esc(case["owner"])}</p>'
        details += '<h3>Odporúčané kroky (nie potvrdené povinnosti)</h3><ul>' + "".join(f'<li>{esc(action)}</li>' for action in case["actions"]) + '</ul>'
        details += '<h3>Potrebné lokálne údaje</h3><ul>' + "".join(f'<li>{esc(item)}</li>' for item in case["required_inputs"]) + '</ul>'
        details += '<p><strong>Ročný finančný dopad:</strong> Nevyčíslený – chýbajú overené vstupy.</p>'
        if case.get("milestones"):
            details += '<h3>Termíny a míľniky</h3><ul>' + ''.join(
                f'<li><a href="#event-{esc(m["id"])}">{esc(m["date"])} · {esc(m["title"])}</a> – {esc(m["status"])}</li>'
                for m in case["milestones"]) + '</ul>'
        else:
            details += '<p><strong>Termín konkrétnej povinnosti:</strong> Neoverený.</p>'
        details += f'<p>{esc(case["review_status"])}</p><p class="source">Primárne zdroje: ' + " · ".join(radar_link(ref["url"], ref["label"]) for ref in case["references"]) + '</p>'
        content += card('<details class="review-detail" id="radar-case-' + esc(case["id"]) + '"><summary>' + esc(case["title"]) + '</summary>' + details + '</details>')
    content += '</div><div id="radar-alerts">' + alert_panel(registry, snapshot) + '</div>'
    content += '<div id="radar-archive">'
    topics = [topic["name"] for topic in registry["topics"]]
    controls = '<div class="controls" data-enhance hidden><label>Hľadať<input id="radar-query" type="search" placeholder="Napr. novela obce" autocomplete="off"></label><label>Oblasť<select id="radar-topic"><option value="">Všetky</option>' + "".join(f'<option>{esc(topic)}</option>' for topic in topics) + '</select></label><label>Priorita<select id="radar-priority"><option value="">Všetky</option><option value="high">Prednostne preveriť</option><option value="review">Na preverenie</option></select></label><label>Zdroj<select id="radar-source"><option value="">Všetky</option>' + "".join(f'<option value="{esc(key)}">{esc(name)}</option>' for key, name in names.items()) + '</select></label></div>'
    entries = []
    for row in leads:
        categories = row["categories"]
        anchor = "radar-lead-" + hashlib.sha256(canonical_url(row["url"]).encode()).hexdigest()[:20]
        entries.append(f'<li data-radar-lead id="{anchor}" data-priority="{esc(row["priority"])}" data-topic="{esc("|".join(categories))}" data-source="{esc(row["source"])}" data-title="{esc(row["title"])}" data-source-name="{esc(names.get(row["source"], row["source"]))}" data-first-seen="{esc(row["first_seen"])}" data-last-seen="{esc(row["last_seen"])}" data-act-id="{esc(row.get("act_id", ""))}" data-publication-date="{esc(row.get("publication_date", ""))}" data-law-relations="{esc(", ".join(row.get("watched_relations", [])))}" data-law-mentions="{esc(", ".join(row.get("watched_mentions", [])))}"><strong>{badge(PRIORITIES[row["priority"]], "conditional")} {radar_link(row["url"], row["title"])}</strong><p>{esc(row["reason"])}<br>{esc(names.get(row["source"], row["source"]))} · {esc(", ".join(categories))} · Neoverený odkaz<br>Prvý záchyt: {esc(row["first_seen"])} · Posledný záchyt: {esc(row["last_seen"])}</p>{gazette_metadata(row)}</li>')
    content += card('<p>Pracovný prehľad obsahuje len odkazy s konkrétnym signálom a tematickou väzbou. Výber je konzervatívny a môže vynechať relevantnú zmenu. Prvý záchyt nie je dátum zverejnenia. Úplná história vrátane vyradených odkazov zostáva v <a href="source/data/legislative-snapshot.json">surovom dátovom archíve (JSON)</a>.</p><details open><summary>Prehľad odkazov (' + str(len(leads)) + ')</summary>' + controls + f'<p id="radar-count" role="status">{len(leads)} záznamov</p><div class="controls radar-actions" data-enhance hidden><button type="button" class="button secondary" id="radar-reset">Zrušiť filtre</button><button type="button" class="button" id="radar-export">Export výsledkov (CSV)</button></div><p id="radar-empty" class="hint" hidden>Žiadny signál nezodpovedá vybraným filtrom.</p><ul class="radar-leads">' + "".join(entries) + '</ul></details>', "Pracovný prehľad automatických signálov")
    content += '</div>'
    content += legislative_calendar_html((BASE / "municipal-calendar.html").read_text(encoding="utf-8"), registry) + "<section class=\"card compact-card\" id=\"soza-impact\"><div class=\"section-label\"><h2>Finančné dopady SOZA</h2><span class=\"badge conditional\">2027 · návrh</span></div><p>Porovnanie odmien je v samostatnej sekcii Kalkulačky.</p><a class=\"button\" href=\"kalkulacky.html#soza-impact\">Otvoriť kalkulačku SOZA →</a></section>" + '<section class="card compact-card" id="ppo-impact"><div class="section-label"><h2>Finančné dopady reformy opatrovania</h2><span class="badge conditional">2027 · scenár</span></div><p>Porovnajte potrebu vlastného financovania obecnej terénnej služby.</p><a class="button" href="kalkulacky.html#ppo-impact">Otvoriť kalkulačku PPO →</a></section>' + '<div id="radar-monitor">'
    content += card("<p>Posledný pokus o zber (UTC): " + esc(snapshot.get("checked_at", "Zatiaľ bez výsledkov")) + "</p>" + table("Dostupnosť zdrojov", ["Zdroj", "Účel", "Stav", "Posledný úspech (UTC)", "Chyba"], [(source["name"], {"context":"Kontext", "targeted":"Špecializovaný", "legislative":"Legislatívny", "discovery":"Vyhľadávanie"}.get(source.get("scope"), "—"), labels.get(results.get(source["id"], {}).get("status", "pending"), "Neznámy"), results.get(source["id"], {}).get("last_success") or "—", results.get(source["id"], {}).get("error") or "—") for source in registry["sources"]]), "Stav automatického zberu")
    content += gazette_coverage(registry, snapshot)
    content += card("<ul>" + "".join(f'<li>{radar_link(source["url"], source["name"])}</li>' for source in registry["sources"]) + "</ul>", "Oficiálne zdroje")
    content += '</div>'
    content += '<div id="radar-history">'
    history = list(reversed(snapshot.get("history", [])))
    content += card(table("História kontroly", ["Zdroj", "Čas (UTC)", "Udalosť"], [(names.get(row["id"], row["id"]), row["at"], labels.get(row["status"], row["status"])) for row in history]) if history else "<p>Zatiaľ bez histórie.</p>", "História zmien zdrojov")
    return content + "</div>"


def ui_section(key):
    return next(section for section in SECTIONS if key == section[0] or key in section[2])


def ui_navigation(key):
    root, label, children = ui_section(key) if key != "vyhladavanie" else (None, "", [])
    primary = []
    for target, name, _nested in SECTIONS:
        active = ' class="nav-active"' if target == root else ''
        current = ' aria-current="page"' if key == target else ''
        primary.append(f'<a href="{target}.html" data-primary{active}{current}><span>{esc(name)}</span></a>')
    secondary = ''
    if children:
        links = [(root, "Všetky oblasti" if root == "analytika" else "Plány a dotácie")] + [(child, PAGE_LABELS[child]) for child in children]
        secondary = '<nav class="section-nav" aria-label="Sekcie ' + esc(label) + '">' + ''.join(
            f'<a href="{target}.html"{" aria-current="+chr(34)+"page"+chr(34) if key==target and key!=root else ""}{" class="+chr(34)+"tab-active"+chr(34) if key==target else ""}>{esc(name)}</a>'
            for target, name in links) + '</nav>'
    return '<nav class="nav" aria-label="Hlavná navigácia">' + ''.join(primary) + '</nav>', secondary


def ui_link(target, title, description):
    return f'<a class="topic-card" href="{target}"><h3>{esc(title)}<span aria-hidden="true">→</span></h3><p>{esc(description)}</p></a>'


ANALYTIC_TOPICS = [
    ("demografia.html", "Obyvatelia", "Koľko nás je a ako sa môže meniť počet obyvateľov do roku 2040."),
    ("financie.html", "Financie", "Príjmy, výdavky, dlh a výsledky hospodárenia mesta."),
    ("byvanie.html", "Bývanie", "Počet bytov v minulosti a model rôznej obsadenosti."),
    ("uzemie.html", "Územie a geológia", "Mapa mesta, územný plán a dostupné geologické podklady."),
    ("praca.html", "Práca a nezamestnanosť", "Vývoj evidovaných uchádzačov o zamestnanie."),
]


def analytics_hub():
    return heading("Mesto v číslach", "Vyberte oblasť, o ktorej sa chcete dozvedieť viac. Pri číslach vždy uvádzame ich zdroj a vysvetľujeme, čo z nich možno vyčítať.") + '<div class="grid three module-grid">' + ''.join(ui_link(*topic) for topic in ANALYTIC_TOPICS) + '</div>' + note('Skutočné údaje, modelové scenáre a nedostupné hodnoty majú odlišný význam. <a href="metodika.html#ako-citat">Ako čítať údaje?</a>')


def calculator_hub():
    content = heading("Kalkulačky samosprávy", "Praktické nástroje pre rozpočet a služby mesta. Vyberte kalkulačku podľa toho, čo potrebujete zistiť.") + (BASE / "calculator-catalog.html").read_text(encoding="utf-8")
    for ident, path in (("soza-impact", "soza-impact.html"), ("ppo-impact", "ppo-impact.html"), ("budget-impact", "budget-impact.html")):
        content += f'<div class="calculator-panel" data-calc-panel="{ident}"><a class="calc-back" href="#kalkulator-katalog">← Späť na výber kalkulačiek</a>' + (BASE / path).read_text(encoding="utf-8") + '</div>'
    return content + '<script src="assets/calculator-hub.js" defer></script>'


RESIDENT_TOPICS = (
    ("demografia.html", "Koľko nás bude v roku 2040?", "Obyvatelia a budúce scenáre"),
    ("financie.html", "Ako mesto hospodári?", "Rozpočet, príjmy a výdavky"),
    ("byvanie.html", "Ako sa mení bývanie?", "Počet bytov a obsadenosť"),
    ("uzemie.html", "Čo vieme o území mesta?", "Mapa, územný plán a geológia"),
    ("praca.html", "Aká je situácia na trhu práce?", "Evidovaní uchádzači"),
    ("strategia.html#monitor-projektov", "Aké projekty sa plánujú?", "Rozvoj a investície"),
    ("strategia.html#dotacny-radar", "Kde hľadať dotácie?", "Výzvy na preverenie"),
    ("legislativa.html#kalendar", "Kedy sú dôležité termíny?", "Kalendár samosprávy"),
    ("kalkulacky.html", "Ako si prepočítam scenár?", "Rozpočet a služby mesta"),
)


def resident_start():
    links = ''.join(f'<a href="{href}" class="resident-link"><span><strong>{esc(title)}</strong><small>{esc(desc)}</small></span><span class="link-arrow" aria-hidden="true">→</span></a>' for href, title, desc in RESIDENT_TOPICS)
    return ('<section class="resident-hero" aria-labelledby="resident-title"><div class="hero-copy">'
            '<h1 id="resident-title">Handlová dnes.<br>Handlová zajtra.</h1>'
            '<p>Zrozumiteľný pohľad na život, hospodárenie a budúcnosť nášho mesta. Preskúmajte dostupné údaje, plány a možné scenáre.</p>'
            '<div class="hero-actions"><a class="button hero-action" href="#co-vas-zaujima">Prezrieť témy <span aria-hidden="true">↓</span></a><a class="hero-summary" href="#mesto-v-cislach">Rýchly prehľad <span aria-hidden="true">↓</span></a></div>'
            '</div><figure class="hero-photo"><img src="assets/handlova-view.webp" width="1152" height="864" alt="Pohľad na Handlovú v údolí medzi zalesnenými vrchmi" fetchpriority="high"><figcaption>Handlová, archívna fotografia z roku 2010 · <a href="https://commons.wikimedia.org/wiki/File:Handlov%C3%A1_-_panoramio.jpg">Branik P</a> · <a href="https://creativecommons.org/licenses/by-sa/3.0/">CC BY-SA 3.0</a></figcaption></figure></section>'
            '<section id="co-vas-zaujima" class="resident-topics" aria-labelledby="topics-title"><h2 id="topics-title">Čo vás zaujíma?</h2>'
            '<div class="resident-links">' + links + '</div></section>')


def dashboard():
    h, p, f, labour_history = D["history"], D["projection"], D["finance"], D["labour"]
    labour_state = labour_snapshot()
    observations = labour_state.get("observations", [])
    labour_label, labour_value, labour_detail = "Podiel uchádzačov · december 2025", pct(labour_history[-1][2]), "Historický podiel (PDU)"
    if observations:
        last = observations[-1]
        labour_label = "Podiel uchádzačov · " + esc(last["month"])
        labour_value = pct(round(last["values"]["handlova"]["pdu_pct"] * 100))
        labour_detail = "Podiel (PDU) · kontrola " + esc(labour_state.get("last_success"))
        if labour_state.get("status") != "success":
            labour_detail += " · zber neúspešný"
    reg, snap = radar_data()
    states = {row["id"]: row.get("status") for row in snap.get("sources", [])}
    ok = sum(states.get(row["id"]) in ("baseline", "changed", "unchanged") for row in reg["sources"])
    metrics = '<div class="dashboard-kpis">' + metric("Obyvatelia · 1. 1. 2026", num(h[-1][1]), "Mestská evidencia", True) + metric("Obyvatelia · 1. 1. 2040", num(p[-1][2]), "Referenčný scenár") + metric("Rozdiel bežného rozpočtu · 2025", euro(f[-1][4]), "Bežné príjmy mínus výdavky") + metric(labour_label, labour_value, labour_detail) + '</div>'
    alerts = radar_alerts(reg, snap)[:3]
    reviewed_links = '<ul class="dashboard-alerts">' + ''.join(f'<li><a href="legislativa.html#radar-case-{esc(c["id"])}">{esc(c["title"])}</a><span>Kontrola zdroja {esc(c["checked_on"])} · na odborné posúdenie</span></li>' for c in reg["review_cases"][:3]) + '</ul>'
    alert_list = '<ul class="dashboard-alerts">' + ''.join(f'<li><a href="legislativa.html#{esc(a["id"])}">{esc(a["title"])}</a><span>{esc(a["at"][:10])} · signál monitorovania</span></li>' for a in alerts) + '</ul>' if alerts else '<p>Zatiaľ nie sú nové prioritizované signály.</p>'
    radar = card(f'<p class="status-line"><strong>{ok}/{len(reg["sources"])}</strong> zdrojov úspešne skontrolovaných · {len(reg["review_cases"])} prípadov na posúdenie</p>' + radar_health_banner(reg, snap) + reviewed_links + alert_list + '<p class="hint">Výber prípadov; všetky sú v radare. Signály monitorovania nie sú potvrdené právne povinnosti.</p><div class="dashboard-actions"><a class="button secondary" href="legislativa.html">Všetky prípady →</a><a class="button secondary" href="legislativa.html#kalendar">Kalendár termínov →</a></div>', "Zákony a upozornenia")
    original = overview()
    graph = original[original.index('<section class="card">'):original.index('<h2>Oblasti rozvoja</h2>')]
    budget = card(finance_chart(f) + '<a href="financie.html">Podrobnosti rozpočtu →</a>' + source("finance"), "Príjmy a výdavky · 2021–2025")
    return resident_start() + '<p class="dashboard-data-link"><a href="metodika.html#stav-udajov">Kedy boli údaje aktualizované? Stav zberu a výpadky</a></p>' + '<div class="section-label city-summary" id="mesto-v-cislach"><h2>Handlová v číslach</h2><a href="analytika.html">Všetky ukazovatele →</a></div>' + metrics + '<p class="hint">Čísla majú rôzne referenčné dátumy. Rok 2040 je modelový scenár, nie predpoveď. Podiel uchádzačov (PDU) nie je všeobecná miera nezamestnanosti.</p><div class="dashboard-main">' + graph + radar + '</div>' + budget + note('Nie všetky údaje sú dostupné. Úplné geologické pokrytie a aktuálna disponibilná stavebná kapacita ostávajú neurčené. <a href="metodika.html">Metodika a zdroje</a>.', True)



# Evidence-led transition monitor: never infer a mandate, current status or financial amount.
PROJECT_SIGNALS = {"priority": "Verejne oznámená priorita", "contract_reported": "Oznámená zmluva", "reported": "Dátumovaná správa o projekte", "agenda": "Bod rokovania – výsledok neoverený"}
PROJECT_ORIGINS = {"inherited": "Skôr dokumentovaný projekt", "unverified": "Pôvod a stav na preverenie"}


def investment_monitor():
    d = json.loads((BASE / "data/investment-monitor.json").read_text(encoding="utf-8"))
    rows = d["projects"]
    sources = d["sources"]
    priorities = sum(row["signal"] == "priority" for row in rows)
    content = '<section id="monitor-projektov" class="card"><h2>Monitor stratégie a investícií</h2>'
    content += '<p class="hint">Východisko pre obdobie ' + esc(d["mandate"]["period"]) + ' · kontrola podkladov ' + esc(d["checked_on"]) + '</p>'
    content += note("Register slúži na prípravu rozhodnutí a koordináciu projektov, nie hodnotenie politických predstaviteľov. Nový ucelený program sa v skontrolovaných podkladoch nenašiel. Východiskom je PRM 2022–2030 schválený 30. 6. 2022; aktuálne dodatky a vyhodnotenia treba overiť. Verejné oznámenie nie je schválený záväzok.", True)
    content += '<div class="grid three">' + metric("Evidované prípady", str(len(rows)), "Výber z verejných podkladov", True) + metric("Oznámené priority", str(priorities), "Vyjadrenia, nie schválené nové projekty") + metric("Finančné pokrytie", "Neúplné", "Bez overeného celkového rozpočtu a čerpania") + '</div>'
    content += '<p class="source">Východiská: ' + " · ".join(radar_link(sources[key]["url"], sources[key]["label"]) for key in ("prm", "handover", "budget", "agenda")) + '</p>'
    content += '<p>' + esc(d["budget_context"]["status"]) + '</p><h3>Register projektov a signálov</h3><p>Stavy vyjadrujú druh posledného doloženého signálu, nie aktuálnu mieru realizácie. Evidencia nie je úplný zoznam investícií.</p>'
    content += '<div data-enhance hidden class="controls"><label>Hľadať<input id="project-query" type="search" placeholder="Názov alebo oblasť"></label><label>Typ signálu<select id="project-signal"><option value="">Všetky</option>' + "".join(f'<option value="{key}">{esc(label)}</option>' for key, label in PROJECT_SIGNALS.items()) + '</select></label><label>Oblasť<select id="project-area"><option value="">Všetky</option>' + "".join(f'<option>{esc(area)}</option>' for area in sorted({row["area"] for row in rows})) + '</select></label><button class="button secondary" type="button" id="project-reset">Zrušiť filtre</button></div>'
    content += f'<p id="project-count" role="status">{len(rows)} záznamov</p><p id="project-empty" class="note" hidden>Žiadny projekt nezodpovedá vybraným filtrom. Skúste iný názov alebo zrušte filtre.</p><div class="project-list">'
    for row in rows:
        last = max(sources[event["source"]]["date"] for event in row["events"])
        content += f'<details class="project-record" data-project data-signal="{esc(row["signal"])}" data-area="{esc(row["area"])}" id="project-{esc(row["id"])}"><summary>{esc(row["title"])} <span class="badge conditional">{esc(PROJECT_SIGNALS[row["signal"]])}</span><span class="hint project-date">{esc(row["area"])} · posledný doložený signál {esc(last)}</span></summary>'
        content += f'<p>{esc(row["summary"])}</p><p><strong>Pôvod:</strong> {esc(PROJECT_ORIGINS[row["origin"]])} · <strong>Realizátor:</strong> {esc(row["owner"] or "Neoverený")}</p>'
        content += table("Finančný a realizačný stav", ["Ukazovateľ", "Doložená hodnota"], [("Celkový rozpočet projektu", "Neoverený" if row["budget_eur"] is None else euro(round(row["budget_eur"] * 100))), ("Skutočné čerpanie", "Neoverené" if row["spent_eur"] is None else euro(round(row["spent_eur"] * 100))), ("Plnenie", "Neoverené" if row["progress_pct"] is None else str(row["progress_pct"]) + " %"), ("Potvrdený termín", row["confirmed_due_date"] or "Neoverený")])
        if row["finance_note"]:
            content += '<p><strong>Oznámené financovanie:</strong> ' + esc(row["finance_note"]) + '</p>'
        if row["milestone"]:
            content += '<p><strong>Avizovaný míľnik:</strong> ' + esc(row["milestone"]) + '</p>'
        content += '<h3>História dôkazov</h3><ul>'
        for event in sorted(row["events"], key=lambda e: sources[e["source"]]["date"]):
            s = sources[event["source"]]
            content += f'<li>{esc(s["date"])} · {esc(event["detail"])} · {radar_link(s["url"], s["label"])}</li>'
        content += '</ul><p><strong>Odporúčaný ďalší krok overenia:</strong> ' + esc(row["next"]) + '</p></details>'
    content += '</div><p class="hint">Neoverené hodnoty nie sú nula. Neagregujeme rozpočty externých investorov s mestskými. Nové záznamy sa dopĺňajú až po kontrole dokumentov.</p><p class="source"><a href="source/data/investment-monitor.json">Register a dátované dôkazy (JSON)</a></p></section><script src="assets/investment-monitor.js" defer></script>'
    return content


def grant_radar():
    return grants.render()


def strategy_hub():
    return strategy().replace('</p><section class="card" id="program-rozvoja">', '</p><nav class="jump-nav" aria-label="Časti stránky Plány a dotácie"><a href="#monitor-projektov">Sledované investície</a><a href="#dotacny-radar">Dotačné výzvy</a><a href="#program-rozvoja">Program rozvoja</a></nav>' + investment_monitor() + grant_radar() + '<section class="card" id="program-rozvoja">', 1) + card('<div class="grid three module-grid">' + ui_link("demografia.html", "Populačné scenáre", "Podmienené projekcie do roku 2040.") + ui_link("financie.html", "Finančné citlivosti", "Modelové dopady na bežné saldo.") + ui_link("byvanie.html", "Scenáre bývania", "Ilustrácia obsadenosti bytov.") + '</div>', "Rozvojové scenáre") + card('<p>Pre rozhodovanie najprv skontrolujte dostupnosť dôkazov a obmedzenia jednotlivých scenárov. Audit programu nie je potvrdením realizácie opatrení.</p><div class="grid">' + ui_link("metodika.html", "Metodika a zdroje", "Definície, pripnuté podklady a licencie.") + ui_link("legislativa.html", "Odporúčané kroky k legislatíve", "Prípady na odborné posúdenie a potrebné lokálne vstupy.") + '</div>', "Podklady na rozhodovanie")


PAGES = dict(index=dashboard, analytika=analytics_hub, demografia=demography, financie=finance, byvanie=housing, uzemie=territory, praca=labour, legislativa=legislative_radar, kalkulacky=calculator_hub, strategia=strategy_hub, metodika=methodology)


def search_content(pages=None):
    if pages is None:
        pages = {f"{key}.html": page(key) for key in PAGES}
    projects = json.loads((BASE / "data/investment-monitor.json").read_text(encoding="utf-8"))
    registry, _ = radar_data()
    return search_index.render(search_index.build_index(
        pages, projects, PROJECT_SIGNALS, registry["review_cases"],
        grants.register(*grants.inputs()), grants.STATUSES,
    ))


def page(key, content=None):
    nav, subnav = ui_navigation(key)
    subset = {"demografia":["projection"],"byvanie":["projection"],"financie":["finance"],"praca":["labour"]}.get(key,[])
    data = json.dumps({k:D[k] for k in subset}, ensure_ascii=False).replace("<", "\\u003c")
    is_search = key == "vyhladavanie"
    title = "Vyhľadávanie" if is_search else PAGE_LABELS[key]
    root, section, _children = ui_section(key) if not is_search else (key, title, [])
    breadcrumb = '<a href="index.html">Úvod</a>' + (' <span aria-hidden="true">/</span> <a href="' + root + '.html">' + esc(section) + '</a>' if key != root else '') + (' <span aria-hidden="true">/</span> ' + esc(title) if key != "index" else '')
    search_current = ' aria-current="page"' if is_search else ''
    search_link = f'<nav class="portal-search-nav" aria-label="Vyhľadávanie"><a href="vyhladavanie.html"{search_current}><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="10" cy="10" r="6"/><path d="m15 15 5 5"/></svg>Vyhľadať informácie</a></nav>'
    if content is None:
        content = search_content() if is_search else PAGES[key]()
    feed_link = f'<link rel="alternate" type="application/rss+xml" title="Legislatívne upozornenia" href="{ALERT_FEED}">' if key == "legislativa" else ""
    return f'''<!doctype html>
<html lang="sk"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="description" content="Analytický portál rozvoja Handlovej, vydanie 19. 12. 2026."><title>{title} | {esc(UI["name"])}</title><link rel="stylesheet" href="assets/site.css"><script src="assets/site.js" defer></script>{feed_link}</head>
<body id="zaciatok" class="page-{key}"><a class="skip" href="#obsah">Preskočiť na obsah</a><header class="civic-header"><div class="masthead"><a class="brand" href="index.html">{esc(UI["name"])}<small>Nezávislý informačný portál</small></a><div class="header-tools"><a href="metodika.html#ako-citat" class="help-link">Ako čítať údaje</a><button type="button" class="text-size" data-enhance hidden aria-pressed="false">Väčšie písmo</button>{search_link}</div></div>{nav}</header><div class="workspace"><div class="workspace-header"><p class="breadcrumb">{breadcrumb}</p><p class="edition">Pilot · nie je oficiálne stanovisko mesta.</p></div>{subnav}<main id="obsah" tabindex="-1">{content}</main><footer><div class="footer-inner"><p><strong>{esc(UI["name"])}</strong><br>Nezávislá analytická štúdia · vydanie {esc(UI["edition"])}<br>Nie je oficiálne stanovisko mesta.</p><div class="footer-links"><a href="metodika.html">Metodika, zdroje a licencie</a><a href="metodika.html#prevadzka">O portáli</a><a href="{REPO}">Zdrojový kód</a><a href="#zaciatok">Späť na začiatok ↑</a></div></div></footer></div><script id="page-data" type="application/json">{data}</script></body></html>
'''



def build(out):
    out.mkdir(parents=True, exist_ok=True)
    pages = {f"{key}.html": page(key) for key in PAGES}
    pages["vyhladavanie.html"] = page("vyhladavanie", search_content(pages))
    for path, content in pages.items():
        (out / path).write_text(content, encoding="utf-8")
    (out / ALERT_FEED).write_bytes(alert_feed(*radar_data()))
    (out / "municipal-calendar.ics").write_bytes(legislative_calendar_ics((BASE / "municipal-calendar.ics").read_text(), radar_data()[0]))
    shutil.copytree(BASE / "assets", out / "assets", dirs_exist_ok=True)
    for path in ["build.py", "search_index.py", "data_health.py", "assets/portal-search.js", "data/labour-snapshot.json", "collect_labour.py", "data/evidence.json", "data/boundary.json", "data/report-pins.json", "data/legislative-sources.json", "data/investment-monitor.json", "data/grant-sources.json", "data/grant-snapshot.json", "data/grant-reviewed.json", "collect_grants.py", "grant_radar.py", "grant_itms.py", "assets/grant-radar.js", "collect_legislation.py", "gazette_scan.py", "legislative_relevance.py", "assets/site.js", "assets/site.css", "assets/soza-impact.js", "assets/investment-monitor.js", "soza-impact.html", "assets/ppo-impact.js", "ppo-impact.html", "calculator-catalog.html", "budget-impact.html", "assets/budget-impact.js", "assets/calculator-hub.js", "municipal-calendar.html", "municipal-calendar.ics", "assets/municipal-calendar.js", "release.json"]:
        dest = out / "source" / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(BASE / path, dest)
    snapshot = BASE / "data/legislative-snapshot.json"
    if snapshot.exists():
        shutil.copyfile(snapshot, out / "source/data/legislative-snapshot.json")
    shutil.copyfile(BASE / "release.json", out / "release.json")
    licenses = BASE / "LICENSES"
    if not licenses.is_dir():
        licenses = BASE.parent / "LICENSES"
    shutil.copytree(licenses, out / "LICENSES", dirs_exist_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=BASE / "public")
    build(parser.parse_args().out)
