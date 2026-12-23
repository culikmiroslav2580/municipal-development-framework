"""Baník AI phase 1: bounded knowledge retrieval and routing, without an LLM."""
import argparse
import json
import re
import unicodedata
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

CATALOG = Path(__file__).resolve().parents[1] / "config" / "banik_sources.json"
VERSION = "1.0.0"
MAX_QUERY = 1000

# Match Slovak inflection with deliberately scoped stems; routes are not facts.
RULES = (
    ("finance", ("faktur", "zmluv", "objednavk", "dodavatel", "rozpocet",
                 "hospodar", "vydavk", "mesto minulo", "mesto minula", "investovalo")),
    ("municipal_analysis", ("uzemny plan", "dotaci", "legislativ", "demografi",
                            "zastupitelstv", "investici")),
    ("state_documents", ("obciansk", "cestovny pas", "vodicsky preukaz", "oddelenie dokladov")),
    ("registry", ("matrik", "rodny list", "rodneho list", "sobas", "umrtny list")),
    ("residence", ("trvaly pobyt", "trvaleho pobyt", "prechodny pobyt", "evidencia obyvatel")),
    ("online_services", ("elektronick", "dcom", "online formular")),
    ("waste", ("odpad", "smeti", "zberny dvor", "kontajner")),
    ("mhd", ("mhd", "hater", "mestsky autobus", "mestska doprava",
             "autobus do novej lehoty", "autobus do morovna")),
    ("rail", ("vlak", "zeleznic", "zssk")),
    ("bus", ("autobus", "autobusov", "sad")),
    ("trip", ("spojenie", "ako sa dostan", "prestup", "cestovny poriadok")),
    ("food", ("restaur", "pizz", "jesti", "najest", "obed", "vecera", "kebab", "burger",
              "kaviaren", "kaviarn", "chut", "jedlo", "menu", "sushi")),
    ("shops", ("kupit", "kupim", "kupis", "nakup", "obchod", "potravin", "supermarket", "drogeri",
               "elektronik", "stavebnin", "obuv", "kvetin")),
    ("services", ("lekaren", "lekar", "servis", "kadernic", "barber", "posta",
                  "bankomat", "zub", "oprav", "cistiern", "notar")),
    ("events", ("podujat", "koncert", "kino", "kultur", "vystav", "festival",
                "co robit cez vikend")),
    ("notices", ("odstavk", "poruch", "oznam", "uzavierk")),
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
        return "business_hours" if matched(text, TIME) else "unknown"
    # Office-specific questions take precedence over a generic 'vybaviť'.
    intent = found[0]
    if intent in {"registry", "residence", "office", "online_services"} and matched(text, TIME):
        return "office_hours"
    # Explicit public transit beats generic shopping; municipal finance beats transit.
    return intent


def answer(query, catalog=None):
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
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    args = parser.parse_args()
    print(json.dumps(answer(args.question), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
