"""Small curated directory; no live open/stock claims and no third-party scraping."""
import json
import re
import unicodedata
from datetime import date, time
from pathlib import Path
from urllib.parse import urlencode, urlparse

CATALOG = Path(__file__).resolve().parents[1] / "config" / "banik_places.json"
KINDS = {"food", "shops", "services"}
TAGS = {
    "coffee": ("kav",),
    "breakfast": ("ranaj",),
    "lunch": ("obed",),
    "dessert": ("dezert", "zakus", "palacink"),
    "pizza": ("pizz",),
    "kebab": ("kebab",),
    "burger": ("burger", "hamburger", "burgre"),
    "restaurant": ("restaur", "najest", "vyhladol", "mam hlad", "som hladn"),
    "asian": ("azij", "cinsk"),
    "drugstore": ("drogeri", "sampon", "kozmetik", "praci prasok", "zubna pasta"),
    "postal": ("posta", "balik", "zasielk", "poslat list"),
    "delivery": ("donask", "rozvoz"),
    "takeaway": ("so sebou",),
    "groceries": ("potravin", "chlieb", "chleba", "peciv", "mliek", "mlieko", "vajc", "maslo", "supermarket"),
    "pharmacy": ("lekaren", "lekarne", "lekarn", "liek"),
}
MAX_AGE = 14
# Conservative date guard, not a claim about statutory retail restrictions.
SPECIAL = {(1, 1), (1, 6), (5, 1), (5, 8), (7, 5), (8, 29), (9, 1),
           (9, 15), (10, 28), (11, 1), (11, 17), (12, 24), (12, 25), (12, 26), (12, 31)}
# This seed expires in January 2027, before the next movable holidays.
MOVABLE = {"2026-04-03", "2026-04-05", "2026-04-06", "2027-03-26", "2027-03-28", "2027-03-29"}


def norm(value):
    plain = "".join(c for c in unicodedata.normalize("NFKD", value.casefold())
                    if not unicodedata.combining(c))
    return " ".join(re.findall(r"\w+", plain))


def has(text, term, prefix=False):
    return bool(re.search(r"(?<!\w)" + re.escape(norm(term)) + ("" if prefix else r"(?!\w)"), text))


def intervals(value):
    if not isinstance(value, list):
        raise ValueError("Invalid hours")
    previous = None
    for start, end in value:
        a, b = time.fromisoformat(start), time.fromisoformat(end)
        if a.tzinfo or b.tzinfo or a >= b or (previous is not None and a < previous):
            raise ValueError("Invalid/overlapping intervals")
        previous = b


def load_catalog(path=CATALOG):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data["contract_version"] != "1.0.0":
        raise ValueError("Invalid places contract")
    ids = set()
    for p in data["places"]:
        if p["id"] in ids or p["kind"] not in KINDS or not set(p["tags"]) <= TAGS.keys():
            raise ValueError("Invalid place")
        ids.add(p["id"])
        for url in (p["source_url"], p.get("note_url", p["source_url"])):
            parsed = urlparse(url)
            if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
                raise ValueError("Invalid URL")
        date.fromisoformat(p["checked_on"])
        if p.get("valid_until"):
            date.fromisoformat(p["valid_until"])
        if p["weekly"] is not None:
            if len(p["weekly"]) != 7:
                raise ValueError("Expected seven weekdays")
            for day in p["weekly"]:
                intervals(day)
        if "kitchen_weekly" in p:
            if len(p["kitchen_weekly"]) != 7:
                raise ValueError("Expected seven kitchen weekdays")
            for day in p["kitchen_weekly"]:
                intervals(day)
        for day, hours in p.get("exceptions", {}).items():
            date.fromisoformat(day)
            intervals(hours)
    return data["places"]


def schedule(p, day=None, at=None, *, kitchen=False):
    result = {"status": "date_required", "intervals": None, "scheduled_at": None}
    if day is None:
        return result
    checked = date.fromisoformat(p["checked_on"])
    if not 0 <= (day - checked).days <= MAX_AGE or (
        p.get("valid_until") and day > date.fromisoformat(p["valid_until"])
    ):
        result["status"] = "outside_verified_period"
        return result
    exceptions = p.get("kitchen_exceptions" if kitchen else "exceptions", {})
    if day.isoformat() in exceptions:
        status, hours = "published_exception", exceptions[day.isoformat()]
    elif (day.month, day.day) in SPECIAL or day.isoformat() in MOVABLE:
        result["status"] = "special_hours_unverified"
        return result
    elif p.get("kitchen_weekly" if kitchen else "weekly") is None:
        result["status"] = "hours_unverified"
        return result
    else:
        status, hours = "published_regular_pattern", p["kitchen_weekly" if kitchen else "weekly"][day.weekday()]
    result.update(status=status, intervals=hours)
    if at is not None and at.tzinfo is None:
        result["scheduled_at"] = any(time.fromisoformat(a) <= at < time.fromisoformat(b) for a, b in hours)
    return result


def map_link(name, address):
    return "https://www.google.com/maps/search/?"+urlencode({"api": 1, "query": f"{name}, {address}, Slovensko"})


def find(query, intent, *, day=None, at=None, place=None, need=None, locality=None, catalog=None):
    places = load_catalog() if catalog is None else catalog
    q = norm(query)
    # Do not silently substitute town-centre results when a district was requested.
    if locality is None:
        for district, forms in (("Nová Lehota", ("nova lehota", "novej lehote", "novej lehoty", "novu lehotu")),
                                ("Morovno", ("morovno", "morovne", "morovna"))):
            if any(has(q, form) for form in forms):
                locality = district
                break
    if locality is not None and norm(locality) not in {"handlova", "handlovej"}:
        return {"status": "locality_not_covered", "places": [], "complete": False}
    lookup = norm(place) if place is not None else q
    names = [(len(norm(alias)), p) for p in places for alias in [p["name"], *p["aliases"]] if has(lookup, alias)]
    if place is not None:
        names = [(length, p) for length, p in names if any(norm(place) == norm(a) for a in [p["name"], *p["aliases"]])]
        if not names:
            return {"status": "no_verified_match", "places": [], "complete": False}
    if names:
        longest = max(length for length, _ in names)
        ids = {p["id"] for length, p in names if length == longest}
        candidates = [p for p in places if p["id"] in ids]
    else:
        search = norm(need) if need is not None else q
        tags = {tag for tag, terms in TAGS.items() if any(has(search, t, prefix=True) for t in terms)}
        # Generic category requests can list the known category, but unknown goods must not
        # silently be replaced by all shops. Generic food/restaurant matches keep food variety.
        generic = tags == {"restaurant"} or (not tags and q in {
            "restauracie", "obchody", "sluzby", "kde sa najem", "kde sa najest",
            "mam hlad", "co si dam na jedlo", "kam na jedlo"})
        if not tags and not generic:
            return {"status": "no_verified_match", "places": [], "complete": False}
        if "restaurant" in tags and len(tags) > 1:
            tags.remove("restaurant")
        candidates = [p for p in places if (p["kind"] == intent or intent == "business_hours")
                      and (generic or tags <= set(p["tags"]))]
    if not candidates:
        return {"status": "no_verified_match", "places": [], "complete": False}
    records = []
    for p in candidates:
        records.append({
            "id": p["id"], "name": p["name"], "address": p["address"] + ", " + p["locality"],
            "kind": p["kind"], "tags": p["tags"], "source_url": p["source_url"],
            "source_kind": p.get("source_kind", "operator"), "checked_on": p["checked_on"],
            "map_url": map_link(p["name"], p["address"] + ", " + p["locality"]),
            "hours": schedule(p, day, at), "note": p.get("note"), "note_url": p.get("note_url"),
            "kitchen_hours": schedule(p, day, at, kitchen=True) if "kitchen_weekly" in p else None,
            "stock_verified": False, "live_open_verified": False,
        })
    if day is not None and at is not None and not names:
        records.sort(key=lambda p: {True:0, None:1, False:2}[p["hours"]["scheduled_at"]])
    return {"status": "ambiguous_place" if names and len(records) > 1 else "directory_matches",
            "places": records, "complete": False, "scope": "Handlová", "date": day.isoformat() if day else None,
            "time": at.isoformat() if at else None}
