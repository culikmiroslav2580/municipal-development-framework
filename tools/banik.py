"""Baník AI phase 1: bounded knowledge retrieval and routing, without an LLM."""
import argparse
import json
import re
import unicodedata
from datetime import date, time
from pathlib import Path
from urllib.parse import urlparse

if __package__:
    from . import banik_city, banik_notices, banik_transport, banik_places, banik_egov
else:
    import banik_city
    import banik_notices
    import banik_transport
    import banik_places
    import banik_egov

CATALOG = Path(__file__).resolve().parents[1] / "config" / "banik_sources.json"
VERSION = "1.0.0"
MAX_QUERY = 1000

# Match Slovak inflection with deliberately scoped stems; routes are not facts.
RULES = (
    ("finance", ("faktur", "zmluv", "objednavk", "dodavatel", "rozpocet",
                 "hospodar", "vydavk", "mesto minulo", "mesto minula", "investovalo", "mesto zaplatilo", "kolko stali", "zakazk od mesta", "zakazok od mesta", "zakaziek od mesta")),
    ("municipal_analysis", ("uzemny plan", "dotaci", "legislativ", "demografi",
                            "zastupitelstv", "investici")),
    ("state_documents", ("obciansk", "cestovny pas", "vodicsky preukaz", "oddelenie dokladov")),
    ("registry", ("matrik", "rodny list", "rodneho list", "sobas", "umrtny list")),
    ("residence", ("trvaly pobyt", "trvaleho pobyt", "prechodny pobyt", "evidencia obyvatel")),
    ("online_services", ("elektronick", "dcom", "online formular")),
    ("dog_tax", ("dan za psa", "prihlasit psa", "evidencia psov")),
    ("local_tax", ("miestne dane", "dan z nehnutel", "dane z nehnutel")),
    ("housing", ("mestsky byt", "najomny byt", "najomne byty")),
    ("signatures", ("overit podpis", "overenie podpis", "overovanie podpis", "overit listin")),
    ("social", ("socialne oddelenie", "socialna pomoc", "opatrovatelska sluzba")),
    ("schools", ("zapis do skol", "zapis do matersk", "skoly v handlovej")),
    ("lighting", ("verejne osvetlen", "nesvieti lampa")),
    ("waste", ("odpad", "smeti", "zberny dvor", "kontajner")),
    ("mhd", ("mhd", "hater", "mestsky autobus", "mestska doprava",
             "autobus do novej lehoty", "autobus do morovna")),
    ("rail", ("vlak", "zeleznic", "zssk")),
    ("bus", ("autobus", "autobusov", "sad")),
    ("trip", ("spojenie", "ako sa dostan", "prestup", "cestovny poriadok")),
    ("food", ("restaur", "pizz", "jesti", "najest", "obed", "vecera", "kebab", "burger",
              "kaviaren", "kaviarn", "kavu", "kava", "ranaj", "mam hlad", "som hladn", "najem", "hamburg", "azij", "cinsk", "dezert", "zakus", "palacink", "chut", "jedlo", "menu", "sushi")),
    ("shops", ("kupit", "kupim", "kupis", "nakup", "obchod", "potravin", "supermarket", "drogeri",
               "elektronik", "stavebnin", "obuv", "kvetin", "sampon", "kozmetik")),
    ("services", ("lekaren", "lekar", "servis", "kadernic", "barber", "posta",
                  "bankomat", "balik", "zasielk", "zub", "oprav", "cistiern", "notar")),
    ("events", ("podujat", "koncert", "kino", "kultur", "vystav", "festival",
                "co robit cez vikend")),
    ("notices", ("odstavk", "poruch", "oznam", "uzavierk", "vyluk", "mestsky rozhlas", "aktuality mesta")),
    ("office", ("mestsky urad", "mestskom urad", "msu", "podateln", "urad",
                "vybavit", "vybavim")),
)
TIME = ("otvor", "zatvor", "hodin", "dokedy", "do kedy", "kedy", "teraz", "dnes",
        "zajtra", "sviatok", "sviatk", "vikend")
LOCATION = ("kde", "adresa", "sidlo", "adresu")
HIGH_STAKES = ("112", "155", "158", "dusim", "infarkt", "poziar", "nehoda",
               "urgent", "samovraz", "krvac", "bezvedom", "ohrozen")
DYNAMIC = {"office_hours", "mhd", "rail", "bus", "trip", "food", "shops", "services",
           "business_hours", "events", "notices", "waste"}
ROUTES = {
    "finance": ("private_sql", "private_data_review_required",
                "Finančný výpočet vyžaduje overený súkromný dataset a definíciu ukazovateľa."),
    "municipal_analysis": ("municipal_retrieval", "source_navigation",
                           "Otvorte príslušný analytický modul a overte zdroj."),
    "state_documents": ("state_service", "source_navigation",
                        "Overte príslušné štátne pracovisko a postup na oficiálnom portáli."),
    "registry": ("city_service", "source_navigation", "Pozrite si oficiálnu stránku matriky."),
    "residence": ("city_service", "source_navigation", "Pozrite si evidenciu obyvateľstva."),
    "online_services": ("city_service", "source_navigation",
                        "Na vybavenie online použite oficiálne elektronické služby."),
    "office": ("city_service", "source_navigation", "Pozrite si kontakty a úradné služby."),
    "office_hours": ("live_city_hours", "live_required",
                     "Aktuálne hodiny vrátane výnimiek treba overiť na stránke mesta."),
    "waste": ("live_city", "live_required", "Overte aktuálny harmonogram a výnimky zvozu."),
    "mhd": ("live_mhd", "live_required", "Treba overiť platný cestovný poriadok a výluky."),
    "rail": ("live_transport", "live_required", "Treba vyhľadať aktuálny vlakový spoj."),
    "bus": ("live_transport", "live_required", "Treba vyhľadať aktuálny autobusový spoj."),
    "trip": ("live_transport", "live_required", "Treba vyhľadať aktuálne spojenie."),
    "food": ("live_places", "live_required", "Treba overiť ponuku a otvorenie prevádzok."),
    "shops": ("live_places", "live_required", "Treba overiť prevádzku a dostupnosť tovaru."),
    "services": ("live_places", "live_required", "Treba overiť službu a otváracie hodiny."),
    "business_hours": ("live_places", "live_required", "Treba overiť výnimočné otváracie hodiny."),
    "events": ("live_events", "live_required", "Treba overiť termín a miesto podujatia."),
    "notices": ("live_city", "live_required", "Treba overiť aktuálny oznam mesta."),
}
for city_intent in ("dog_tax", "local_tax", "housing", "signatures", "social", "schools", "lighting"):
    ROUTES[city_intent] = ("city_service", "source_navigation",
                           "Postup a kontakty nájdeš na stránke príslušnej mestskej služby.")

REQUIRED = {
    "mhd": ["východisková zastávka", "cieľová zastávka", "dátum a čas"],
    "rail": ["odkiaľ", "kam", "dátum a čas"],
    "bus": ["odkiaľ", "kam", "dátum a čas"],
    "trip": ["odkiaľ", "kam", "dátum a čas"],
    "food": ["preferovaný typ jedla", "čas návštevy"],
    "shops": ["tovar", "lokalita"],
    "services": ["typ služby", "lokalita"],
    "business_hours": ["názov prevádzky", "dátum"],
    "office_hours": ["konkrétne pracovisko", "dátum"],
    "waste": ["ulica alebo mestská časť", "dátum"],
    "events": ["dátum alebo obdobie"],
    "finance": ["ukazovateľ", "časové obdobie", "typ dokladu"],
}


def normalize(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                   if not unicodedata.combining(c))


def matched(text, terms):
    return any(re.search(r"(?<!\w)" + re.escape(term), text) for term in terms)


def load_catalog(path=CATALOG):
    catalog = json.loads(Path(path).read_text(encoding="utf-8"))
    if (catalog["contract_version"] != VERSION or catalog["municipality_code"] != "513997"
            or catalog["timezone"] != "Europe/Bratislava"):
        raise ValueError("Unsupported catalog identity")
    ids = set()
    for source in catalog["sources"]:
        if source["id"] in ids:
            raise ValueError("Duplicate source")
        ids.add(source["id"])
        parsed = urlparse(source["url"])
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("Invalid source URL")
        date.fromisoformat(source["checked_on"])
        if not set(source["topics"]).issubset(ROUTES):
            raise ValueError("Unrecognized topic")
    return catalog


def retrieval(catalog, intent, query):
    tokens = set(re.findall(r"\w+", normalize(query)))
    candidates = [s for s in catalog["sources"] if intent in s["topics"]]

    def score(source):
        terms = set(re.findall(r"\w+", normalize(source["keywords"])))
        kind = source["kind"] in {"official", "operator", "official_registry"}
        return (int(kind), len(tokens & terms))

    return sorted(candidates, key=score, reverse=True)


def route(query):
    if not isinstance(query, str) or not query.strip() or len(query) > MAX_QUERY:
        raise ValueError("Question must be between 1 and 1000 characters")
    text = normalize(query)
    if matched(text, HIGH_STAKES):
        return "urgent_redirect"
    found = [intent for intent, terms in RULES if matched(text, terms)]
    if not found:
        if matched(text, TIME):
            return "business_hours"
        # Named venue without a generic keyword; only exact complete aliases.
        names = {p["kind"] for p in banik_places.load_catalog()
                 if any(banik_places.has(banik_places.norm(query), alias)
                        for alias in p["aliases"])}
        if len(names) == 1:
            return names.pop()
        return "unknown"
    # Office-specific questions take precedence over a generic 'vybaviť'.
    intent = found[0]
    if intent in {"mhd", "rail", "bus", "trip"} and "mhd" in found and "rail" in found:
        return "trip"
    if intent in {"rail", "bus", "trip"} and "rail" in found and "bus" in found:
        return "trip"
    if intent in {"registry", "residence", "office", "online_services"} and matched(text, TIME):
        return "office_hours"
    if intent == "shops" and matched(text, ("liek", "lekaren", "lekarn")):
        return "services"
    # Explicit public transit beats generic shopping; municipal finance beats transit.
    return intent


def answer(query, catalog=None, *, day=None, after=None, origin=None, destination=None, live_notices=False, arrive_by=False, place=None, need=None, locality=None, private_db=None, document_type=None, metric=None, period_start=None, period_end=None, topic=None):
    catalog = load_catalog() if catalog is None else catalog
    intent = route(query)
    result = {
        "contract_version": VERSION, "assistant": "Baník AI",
        "municipality": catalog["municipality"], "timezone": catalog["timezone"],
        "intent": intent, "status": "clarification_required", "backend": None,
        "message": "Upresni, čo potrebuješ vybaviť alebo nájsť a v akej lokalite.",
        "sources": [], "data_as_of": None, "required_context": [],
        "live_data_verified": False, "model_used": False,
    }
    if intent == "urgent_redirect":
        result.update(status="urgent_redirect",
                      message="Pri bezprostrednom ohrození kontaktuj záchranné zložky. "
                              "Baník nie je tiesňová služba.")
        return result
    if intent == "unknown":
        return result
    backend, status, message = ROUTES[intent]
    sources = retrieval(catalog, intent, query)
    result.update(backend=backend, status=status, message=message,
                  required_context=REQUIRED.get(intent, []))
    text = normalize(query)
    # Only narrowly verified static facts, never opening hours, fares or procedures.
    if (intent in {"registry", "residence"} and matched(text, LOCATION)) or (
        intent == "office" and matched(text, LOCATION)
        and matched(text, ("mestsky urad", "mestskom urad", "msu"))
    ):
        fact_source = next((s for s in sources if s.get("fact")), None)
        if fact_source:
            result.update(status="verified_static", message=fact_source["fact"],
                          data_as_of=fact_source["checked_on"])
    for s in sources:
        result["sources"].append({k: s[k] for k in (
            "id", "name", "url", "kind", "access", "checked_on"
        )})
    # Explicit, structured date/time inputs: no invented stop/date inference.
    if intent == "finance" and private_db is not None:
        inferred = banik_egov.infer(query)
        kind = document_type or inferred["kind"]
        start, end = period_start, period_end
        if start is None and end is None:
            start, end = inferred["start"], inferred["end"]
        # Explicit topic is required for otherwise unclassified subject filters;
        # never silently turn a financial question into an all-document total.
        selected_topic = topic or inferred["topic"]
        if not (kind and start and end and selected_topic and metric):
            result.update(status="clarification_required",
                          message="Zvoľ typ dokladu, ukazovateľ, obdobie zverejnenia a tému "
                          "(alebo výslovne všetky doklady). Nejde o potvrdené výdavky mesta.",
                          required_context=["typ dokladu", "ukazovateľ", "od/do", "téma alebo all"])
        else:
            try:
                details = banik_egov.query_snapshot(private_db, kind=kind, metric=metric,
                                                    start=start, end=end, topic=selected_topic)
            except (OSError, ValueError, KeyError, TypeError, OverflowError, banik_egov.sqlite3.Error):
                result.update(status="private_data_review_required",
                              message="Súkromný snapshot alebo parametre nemožno bezpečne overiť. "
                              "Žiadna suma nebola vypočítaná.")
            else:
                result.update(status="private_snapshot_aggregate", backend="private_sql",
                              data_as_of=details["export_date"], details=details, required_context=[],
                              message="Súkromná analýza publikovaných dokladov podľa dátumu zverejnenia. "
                              "Sumy sú uvedené na dokladoch, nie potvrdené platby, rozpočtové výdavky "
                              "ani investície. Režimy DPH sú oddelené; pokrytie môže byť neúplné. "
                              "Výstup nie je schválený na verejné zverejnenie.")
    if intent == "office_hours" and day and matched(text, ("mestsky urad", "mestskom urad", "msu")) and not matched(
            text, ("matrik", "evidencia", "podateln", "pokladn", "oddelenie", "referat")):
        hours = banik_city.office(day)
        if hours:
            result["details"] = hours
            is_pattern = hours["type"] == "regular_pattern"
            interval = hours["hours"]
            wording = ("Bežný zverejnený režim" if is_pattern else "Zverejnený sviatočný rozpis")
            result.update(status="published_regular_pattern" if is_pattern else "published_schedule",
                          backend="city_schedule", data_as_of=hours["checked_on"],
                          message=f"{wording} pre {day.isoformat()}: " +
                          (f"{interval[0]}–{interval[1]}." if interval else "bez stránkových hodín.") +
                          " Pred návštevou over aktuálne výnimky.", required_context=[])
    if intent == "mhd" and arrive_by and all(v is not None for v in (day, after, origin, destination)):
        result.update(status="external_planner", backend="transport_navigation",
                      details={"links": {"planner": banik_transport.cp_link("mhd", origin, destination, day, after, arrive_by=True)}},
                      message="Vyhľadanie podľa času príchodu MHD zatiaľ over na CP.")
    if intent == "mhd" and not arrive_by and all(v is not None for v in (day, after, origin, destination)):
        details = banik_city.departures(origin, destination, day, after)
        result["details"] = details
        if details["status"] in ("published_timetable", "no_direct_match"):
            result.update(status=details["status"], backend="mhd_timetable",
                          data_as_of=details["checked_on"], required_context=[],
                          message="Podľa zverejneného cestovného poriadku, bez overenia výluk a meškaní. "
                          + ("Nájdené priame spoje." if details["departures"] else
                             "V tomto rozpise sa nenašiel priamy spoj; over prestup alebo iný spoj."))
        elif details["status"] == "outside_verified_period":
            result["message"] = "Dátum je mimo overeného obdobia 23.–31.12.2026; over nový rozpis u HATER."
        else:
            result["message"] = "Upresni dve rozdielne zastávky podľa oficiálneho názvu."
    if intent in {"rail", "bus", "trip"} and all(v is not None for v in (day, after, origin, destination)):
        details = banik_transport.plan(intent, origin, destination, day, after, arrive_by=arrive_by)
        result["details"] = details
        if details["status"] == "published_timetable":
            result.update(status="published_timetable", backend="regional_rail_timetable",
                          data_as_of="2026-12-18", required_context=[],
                          message="Plánované vlakové spojenia podľa GTFS ŽSR. Meškania, výluky a zmeny grafikonov nie sú overené."
                          + (" Autobusy a kombinované spoje over na CP." if intent == "trip" else ""))
        else:
            result.update(status="external_planner", backend="transport_navigation",
                          required_context=[], message="Otvor predvyplnený CP; Baník nemá overený dostupný spoj pre celé zadanie.")
    if intent in {"food", "shops", "services", "business_hours"}:
        details = banik_places.find(query, intent, day=day, at=after, place=place,
                                   need=need, locality=locality)
        if details["places"]:
            result["details"] = details
            result.update(status=details["status"], backend="curated_places",
                          data_as_of=min(p["checked_on"] for p in details["places"]),
                          message="Záznamy z overených zdrojov, nie úplný zoznam. "
                          "Otváracie hodiny sú zverejnený rozpis, nie potvrdenie aktuálneho otvorenia; "
                          "ponuka a zásoby nie sú overené.",
                          required_context=["konkrétna pobočka"] if details["status"] == "ambiguous_place"
                          else ([] if day else ["dátum návštevy"]))
            for p in details["places"]:
                result["sources"].append({"id": p["id"], "name": p["name"], "url": p["source_url"],
                                          "kind": p["source_kind"], "access": "public", "checked_on": p["checked_on"]})
        elif details["status"] == "locality_not_covered" or place or need:
            result["details"] = details
            result["message"] = "V tomto výreze nemám overenú zhodu. Neznamená to, že prevádzka neexistuje."
    if intent == "waste" and day and day.year == 2027:
        notice = banik_city.waste_notice()
        result.update(status="published_notice", backend="city_notice",
                      data_as_of=notice["checked_on"], details=notice,
                      message="HATER oznámil zachovanie 14-dňového intervalu v roku 2027 a výmenu párnych "
                      "a nepárnych týždňov. Presný dátum pre ulicu zatiaľ nie je overený.")
    if intent == "notices" and live_notices:
        try:
            details = banik_notices.fetch()
        except (OSError, ValueError, banik_notices.ET.ParseError):
            result["message"] = "Živý kanál je nedostupný; over oznamy priamo na stránke mesta."
        else:
            result.update(status="live_feed_titles", backend="city_rss",
                          data_as_of=details["checked_at"], details=details, live_data_verified=True,
                          message="Najnovšie praktické titulky z RSS mesta; nejde o úplný zoznam ani potvrdenie platnosti udalostí.")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--date", type=date.fromisoformat)
    parser.add_argument("--time", type=time.fromisoformat)
    parser.add_argument("--from-stop")
    parser.add_argument("--to-stop")
    parser.add_argument("--live-notices", action="store_true")
    parser.add_argument("--arrive-by", action="store_true")
    parser.add_argument("--place")
    parser.add_argument("--need")
    parser.add_argument("--locality")
    parser.add_argument("--private-egov", type=Path, help="Trusted local private snapshot; never expose to public UI")
    parser.add_argument("--document-type", choices=sorted(banik_egov.TYPES))
    parser.add_argument("--metric", choices=sorted(banik_egov.METRICS))
    parser.add_argument("--period-start", type=date.fromisoformat)
    parser.add_argument("--period-end", type=date.fromisoformat)
    parser.add_argument("--topic", choices=sorted({"all", *banik_egov.TOPICS}))
    args = parser.parse_args()
    print(json.dumps(answer(args.question, day=args.date, after=args.time,
                           origin=args.from_stop, destination=args.to_stop,
                           live_notices=args.live_notices, arrive_by=args.arrive_by,
                           place=args.place, need=args.need, locality=args.locality,
                           private_db=args.private_egov, document_type=args.document_type, metric=args.metric,
                           period_start=args.period_start, period_end=args.period_end, topic=args.topic), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
