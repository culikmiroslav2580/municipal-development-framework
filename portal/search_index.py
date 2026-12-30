"""Deterministic resident-facing index of the *published* Handlová portal.

No crawling, raw archive ingestion, new analytical claims or external requests.
Runtime filtering uses the same server-rendered directory that works without JS.
"""
from html import escape
from html.parser import HTMLParser
from urllib.parse import urlsplit

CATEGORIES = {
    "udaje": "Mesto v číslach",
    "nastroje": "Kalkulačky",
    "projekty": "Plány a projekty",
    "dotacie": "Dotácie",
    "legislativa": "Legislatíva",
    "terminy": "Kalendár a termíny",
    "zdroje": "Metodika a zdroje",
}

# Catalogue keywords are editorial synonyms, not inferred facts. Descriptions
# intentionally avoid replicating figures and the legal interpretation of the
# destination page. Each fragment is validated against the actual build.
TOPICS = (
    ("udaje", "Obyvatelia a budúcnosť Handlovej", "demografia.html#scenario-chart",
     "Evidovaný počet obyvateľov a podmienené scenáre do roku 2040; nie zaručená prognóza.",
     "demografia počet ľudí populácia úbytok pokles klesá starnutie rast vývoj predpoveď"),
    ("udaje", "Narodenia, úmrtia a sťahovanie", "demografia.html#pohyb-obyvatelov",
     "Historické stavy a dostupné ročné bilancie pohybu obyvateľov.",
     "migrácia prisťahovaní odsťahovaní narodení zomretí prírastok"),
    ("udaje", "Rozpočet a hospodárenie mesta", "financie.html#rozpoctova-bilancia",
     "Skutočné príjmy, výdavky a saldo za dostupné ukončené roky.",
     "financie peniaze hospodárenie príjmy výdavky bežný rozpočet záverečný účet"),
    ("udaje", "Kontrolné rozdiely v záverečnom účte", "financie.html#kontrolne-rozdiely",
     "Zdokumentované nezrovnalosti, ich rozsah a metodické obmedzenia.",
     "audit 14619 14 619 95 6 95,6 rozpočtové organizácie"),
    ("udaje", "Podielové dane a dlh", "financie.html#podielove-dane-dlh",
     "Vykázané hodnoty, prognózy DPFO a obmedzenie nezávislého posúdenia dlhu.",
     "daň daní dpfo dlhy úvery zadlženie finančná situácia"),
    ("udaje", "Bytový fond", "byvanie.html#bytovy-fond",
     "Historické počty bytov a obmedzená porovnateľnosť definícií.",
     "bývanie byty domy domácnosti nehnuteľnosti výstavba sčítanie"),
    ("udaje", "Model obsadenosti bytov", "byvanie.html#model-obsadenosti",
     "Ilustračná potreba obývaných bytov pri rôznych scenároch; nie počet nových stavieb.",
     "bývanie domácnosti osoby na byt dopyt bývanie 2040"),
    ("udaje", "Mapa Handlovej a hranica mesta", "uzemie.html#boundary-map",
     "Orientačná administratívna hranica; nie parcelná ani katastrálna mapa.",
     "územie mapa kataster obec pozemok parcely hranice 513997"),
    ("udaje", "Územný plán a kapacita výstavby", "uzemie.html#uzemny-plan",
     "Historické plány a návrh ZaD 4; aktuálna disponibilná kapacita ostáva neurčená.",
     "stavebné pozemky stavba stavebný plán územné plánovanie kapacita byty fpb regulatívy"),
    ("udaje", "Lokality historického územného plánu", "uzemie.html#historicke-lokality",
     "Plánované lokality v historickom horizonte; nie potvrdená dostupná kapacita.",
     "pstruháre fpb obytná výstavba lokality historický plán"),
    ("udaje", "Lokality návrhu ZaD 4", "uzemie.html#navrh-lokality",
     "Navrhované funkčné bloky a bilancie sietí; účinnosť návrhu nepotvrdená.",
     "zmeny doplnky návrh územný plán rodinné domy voda elektrina 9-1-66 fpb"),
    ("udaje", "Geologické podmienky a banské diela", "uzemie.html#geologicke-podmienky",
     "Doložené javy a obmedzenia; nie posúdenie rizika konkrétneho pozemku.",
     "staré banské diela zosuvy radón uhlie ťažba bane geológia záťaže stavanie riziká"),
    ("udaje", "Geologický register – priestorový výrez", "uzemie.html#geologicky-register",
     "Rozsah vykonaných dotazov a prieniky; nevyjadruje vhodnosť výstavby.",
     "šgúdš register geológia zosuvy mapové vrstvy banské diela"),
    ("udaje", "Nezamestnanosť a trh práce", "praca.html",
     "Historické a najnovšie dostupné evidované mesačné ukazovatele ÚPSVaR; "
     "nie údaje v reálnom čase.",
     "práca pracovné miesta uchádzači zamestnanosť pdu nezamestnaní úrady práce"),
    ("nastroje", "Rozpočtový simulátor do roku 2040", "kalkulacky.html#budget-impact",
     "Štyri modelové finančné scenáre; predpoklady nie sú predpoveďou ani schváleným rozpočtom.",
     "rozpočet financie dlhy mzdy inflácia energie investície dotácie podielové dane kalkulačka"),
    ("nastroje", "Kalkulačka odmien SOZA", "kalkulacky.html#soza-impact",
     "Porovnanie odmien za podujatia podľa zadaných predpokladov.",
     "autorské poplatky hudba podujatie koncert sadzby kultúra tarifa"),
    ("nastroje", "Kalkulačka opatrovateľskej služby (PPO)", "kalkulacky.html#ppo-impact",
     "Model potreby vlastného financovania obecnej terénnej služby.",
     "seniori opatrovanie sociálne služby odkázanosť príspevok reforma starostlivosť"),
    ("projekty", "Program rozvoja mesta 2022–2030", "strategia.html#program-rozvoja",
     "Výberový audit cieľov a opatrení; nie potvrdenie ich realizácie.",
     "prm stratégia plán priority rozvoj investície schválené ciele"),
    ("projekty", "Monitor investícií a miestnych projektov", "strategia.html#monitor-projektov",
     "Dátované signály o projektoch; neúplný register a finančné pokrytie.",
     "investície projekty rekonštrukcia plánované stavby financovanie"),
    ("dotacie", "Dotačný radar a výzvy", "strategia.html#dotacny-radar",
     "Pracovný prehľad výziev, podmienok a dostupnosti zdrojov. Oprávnenosť sa musí preveriť.",
     "grant fond eurofondy itms21 program slovensko dotácia nfp financovanie výzva"),
    ("dotacie", "Stav zberu Programu Slovensko (ITMS21+)", "strategia.html#grant-itms-health",
     "Posledný úspešný zber a prípadný výpadok; neznamená úplný zoznam výziev.",
     "itms itms21 aktualizácia výpadok api timeout overenie"),
    ("legislativa", "Legislatívny radar", "legislativa.html#radar-cases",
     "Prípady na odborné posúdenie; nie potvrdené právne povinnosti.",
     "zákon predpis novela reforma vyhláška slov lex samospráva zmeny"),
    ("legislativa", "Upozornenia a odber RSS", "legislativa.html#radar-alerts",
     "Nové monitorovacie signály a možnosť odberu; signál nie je právna povinnosť.",
     "novinky upozornenie rss odber monitoring"),
    ("legislativa", "Pracovný prehľad automatických signálov", "legislativa.html#radar-archive",
     "Výber odkazu s tematickou väzbou; úplnosť a právny význam nie sú potvrdené.",
     "vyhľadávanie zákony zmeny dokumenty vestník návrh"),
    ("legislativa", "Stav a história legislatívneho zberu", "legislativa.html#radar-monitor",
     "Dostupnosť zdrojov, posledné overenie a prípadné výpadky.",
     "monitoring kontrola zber chyba výpadok slovlex história"),
    ("terminy", "Kalendár samosprávy", "legislativa.html#kalendar",
     "Výber legislatívnych, rozpočtových a dotačných termínov s exportom do kalendára.",
     "uzávierka termín lehota dátum ics pripomienka vyhlásenie rozpočet dotácie"),
    ("nastroje", "Nový investičný úver a jeho limity", "kalkulacky.html#loan-options",
     "Model úveru a predbežná kontrola limitov pri doložených vstupoch; nejde o právne stanovisko.",
     "pôžička úver splátky úroky financovanie dlhové pravidlá"),
    ("zdroje", "Ako vznikli údaje a scenáre", "metodika.html",
     "Metodika, definície ukazovateľov, postupy a obmedzenia analytických fáz.",
     "metodika ako počítate výpočet overenie validácia metodológia dôkazy"),
    ("zdroje", "Kedy boli údaje aktualizované?", "metodika.html#stav-udajov",
     "Dátumy pokusov a posledných úspešných zberov, obdobia údajov a prípadné výpadky.",
     "aktuálnosť stav dát aktualizácia čerstvosť monitoring posledná kontrola timeout"),
    ("zdroje", "Register zdrojov a dôkazov", "metodika.html#zdroje",
     "Pôvodné odkazy, pripnuté podklady a evidencia ich pôvodu.",
     "zdroje dokument originál evidencia dáta licencia pdf štúdia"),
    ("zdroje", "Prevádzka a pripravenosť portálu", "metodika.html#prevadzka",
     "Rozsah pilotu, overovanie, prevádzkové a odborné obmedzenia.",
     "kontakt zodpovednosť stav portálu schválenie audit nezávislá recenzia"),
)


def entry(category, title, href, description, keywords="", status="", stamp=""):
    return dict(category=category, title=title, href=href, description=description,
                keywords=keywords, status=status, stamp=stamp)


class CalendarIndex(HTMLParser):
    """Read only public calendar articles, including generated grant deadlines."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows = []
        self.current = None
        self.capture = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "article" and "data-calendar-event" in attrs:
            self.current = {"id": attrs["id"], "day": attrs["data-date"],
                            "kind": attrs["data-kind"], "h3": [], "time": []}
        elif self.current is not None and tag in ("h3", "time"):
            self.capture = tag

    def handle_data(self, data):
        if self.current is not None and self.capture:
            self.current[self.capture].append(data)

    def handle_endtag(self, tag):
        if tag == self.capture:
            self.capture = None
        if tag == "article" and self.current is not None:
            r = self.current
            title, label = (" ".join("".join(r[k]).split()) for k in ("h3", "time"))
            if not title or not label:
                raise ValueError(f"Calendar record missing title/date: {r['id']}")
            self.rows.append(entry(
                "terminy", title, "legislativa.html#" + r["id"],
                "Evidovaný termín. Overte platnosť, podmienky a miestny kontext v kalendári; "
                "splnenie portál nesleduje.", r["kind"] + " " + r["day"] + " lehota uzávierka",
                r["kind"], label,
            ))
            self.current = None
            self.capture = None


class RadarIndex(HTMLParser):
    """Only high-priority items from the already-filtered public work queue."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if (tag != "li" or "data-radar-lead" not in attrs
                or attrs.get("data-priority") != "high"):
            return
        self.rows.append(entry(
            "legislativa", attrs["data-title"], "legislativa.html#" + attrs["id"],
            "Automatický signál na preverenie; nejde o potvrdenú právnu povinnosť. "
            "Otvorte pracovný prehľad a pôvodný zdroj.",
            " ".join([attrs.get("data-topic", ""), attrs.get("data-act-id", ""),
                      attrs.get("data-source-name", "")]),
            "Prednostne preveriť · Neoverený odkaz",
            "Posledný záchyt: " + (attrs.get("data-last-seen", "")[:10] or "nezistený"),
        ))


class Ids(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()

    def handle_starttag(self, _tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id"):
            self.ids.add(attrs["id"])


def build_index(pages, projects, project_signals, cases, grants, grant_statuses):
    """Inputs are only the same work queues that the portal already exposes."""
    rows = [entry(*topic) for topic in TOPICS]
    for r in projects["projects"]:
        stamp = max(projects["sources"][e["source"]]["date"] for e in r["events"])
        rows.append(entry("projekty", r["title"], "strategia.html#project-" + r["id"],
                          "Miestny investičný záznam. Pozrite si doloženú históriu a obmedzenia; "
                          "nejde o potvrdený stav realizácie.",
                          r["area"] + " " + r["summary"], project_signals[r["signal"]],
                          "Posledný doložený signál: " + stamp))
    for r in grants:
        status = "Stav v snímke: " + grant_statuses[r["status"]]
        if r["stale"]:
            status += " · Starší podklad"
        if not r["review_current"]:
            status += " · Podmienky na preverenie"
        rows.append(entry("dotacie", r["title"], "strategia.html#grant-" + r["id"],
                          "Záznam dotačného radaru. Pred použitím skontrolujte oficiálny zdroj; "
                          "tematická zhoda nepotvrdzuje oprávnenosť.",
                          " ".join([r.get("code") or "", *r["topics"],
                                    "ITMS21+ Program Slovensko" if r["api"] else ""]), status,
                          "Posledný podklad: " + (r["checked"] or "nezistený")))
    for r in cases:
        rows.append(entry("legislativa", r["title"], "legislativa.html#radar-case-" + r["id"],
                          "Prípad na odborné posúdenie; nie potvrdená miestna povinnosť. "
                          "Podrobnosť uvádza zdroje, potrebné údaje a odporúčané kroky.",
                          r["summary"], r["status"], "Kontrola zdroja: " + r["checked_on"]))
    radar = RadarIndex()
    radar.feed(pages["legislativa.html"])
    rows.extend(radar.rows)
    parser = CalendarIndex()
    parser.feed(pages["legislativa.html"])
    rows.extend(parser.rows)
    validate_index(rows, pages)
    return rows


def validate_index(rows, pages):
    ids = {}
    for path, content in pages.items():
        parser = Ids()
        parser.feed(content)
        ids[path] = parser.ids
    seen = set()
    for row in rows:
        url = urlsplit(row["href"])
        if (row["category"] not in CATEGORIES or not row["title"].strip()
                or url.scheme or url.netloc or url.query or url.path not in pages
                or (url.fragment and url.fragment not in ids[url.path])
                or row["href"] in seen):
            raise ValueError(f"Invalid or duplicate search result: {row['href']}")
        seen.add(row["href"])


def render(rows):
    options = '<option value="">Všetky oblasti</option>' + "".join(
        f'<option value="{key}">{escape(label)}</option>' for key, label in CATEGORIES.items())
    shortcuts = (("obyvatelia 2040", "Budúcnosť obyvateľstva"), ("rozpočet", "Rozpočet mesta"),
                 ("územný plán", "Územný plán"), ("dotácie", "Dotácie"),
                 ("termíny", "Kalendár"))
    quick = "".join(
        f'<button type="button" class="search-example" data-search-query="{escape(query)}">'
        f'{escape(label)}</button>' for query, label in shortcuts)
    items = []
    for r in rows:
        category = CATEGORIES[r["category"]]
        meta = " · ".join(x for x in (category, r["status"], r["stamp"]) if x)
        items.append(f'<li class="search-result" data-search-result '
                     f'data-category="{r["category"]}" '
                     f'data-keywords="{escape(r["keywords"], quote=True)}">'
                     f'<p class="search-meta">{escape(meta)}</p>'
                     f'<h3><a href="{escape(r["href"], quote=True)}">{escape(r["title"])}</a></h3>'
                     f'<p class="search-description">{escape(r["description"])}</p></li>')
    return ('<h1>Vyhľadávanie</h1><p class="intro">Nájdite informácie o Handlovej, '
            'projekty, výzvy, termíny a kalkulačky na jednom mieste.</p>'
            '<section class="card search-panel" aria-labelledby="search-form-title">'
            '<h2 id="search-form-title">Čo hľadáte?</h2>'
            '<form id="portal-search" hidden role="search" '
            'aria-label="Vyhľadávanie v portáli">'
            '<div class="search-input-row"><div>'
            '<label for="search-query">Kľúčové slovo alebo otázka</label>'
            '<input type="search" id="search-query" maxlength="160" autocomplete="off" '
            'placeholder="Napríklad rozpočet, plaváreň, dotácie"></div>'
            '<button type="submit" class="button">Hľadať</button></div>'
            '<div class="search-filter-row"><div><label for="search-category">Oblasť</label>'
            f'<select id="search-category">{options}</select></div>'
            '<button type="button" class="button secondary" id="search-clear">'
            'Zrušiť filtre</button></div>'
            '<p class="hint">Diakritiku nemusíte písať. '
            'Výber vyhľadávania môžete uložiť ako odkaz.</p>'
            '<p class="search-examples-label">Hľadané témy:</p><div class="search-examples">'
            + quick + '</div></form>'
            '<noscript><p>Bez JavaScriptu je k dispozícii úplný zoznam tém a záznamov nižšie. '
            'Použite Hľadať na stránke (Ctrl+F alebo ⌘+F).</p></noscript>'
            '<p class="hint">Vyhľadávanie prebieha v prehliadači nad zverejneným výberom; '
            'nie je vyhľadávačom úradných dokumentov, surových archívov '
            'ani všetkých údajov v tabuľkách. '
            'Stav a dátumy v záznamoch vychádzajú zo snímky portálu, '
            'nie zo živého overenia.</p></section>'
            '<section aria-labelledby="search-results-title" class="search-results-section">'
            '<div class="search-results-heading"><h2 id="search-results-title" tabindex="-1">'
            'Výsledky a prehľad tém</h2><button type="button" class="button secondary" '
            'id="search-edit" hidden>Upraviť hľadanie</button></div>'
            f'<p id="search-count" role="status" aria-atomic="true">{len(rows)} položiek</p>'
            '<p id="search-empty" class="note" hidden>Žiadny výsledok. Skúste kratší výraz, '
            'iné slovo alebo zrušte filter oblasti.</p>'
            '<ul id="search-results" class="search-results">' + "".join(items) + '</ul>'
            '<button id="search-more" type="button" class="button secondary" hidden>'
            'Zobraziť ďalšie</button>'
            '</section><script src="assets/portal-search.js" defer></script>')
