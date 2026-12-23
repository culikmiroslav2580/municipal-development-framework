"""Dated municipal facts and direct MHD timetable lookup (no live vehicle data)."""
import json
import re
import unicodedata
from datetime import date, time
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[1] / "config"
CALENDARS = {"workday", "workday20", "daily20", "weekend20", "summer20",
             "winter20", "daily18", "school_workday"}


def load(name):
    return json.loads((CONFIG / name).read_text(encoding="utf-8"))


def key(text):
    text = ''.join(c for c in unicodedata.normalize("NFKD", text.casefold())
                   if not unicodedata.combining(c))
    text = re.sub(r"[^a-z0-9]+", " ", text).strip()
    text = re.sub(r"^handlova ", "", text)
    text = text.replace("hor koniec", "horny koniec")
    text = text.replace("zahradky", "zahrady").replace("parkova ul", "parkova")
    return text


def office(day):
    data = load("banik_city_2026.json")
    record = data["office"]
    iso = day.isoformat()
    if iso in record["hours"]:
        hours = record["hours"][iso]
        kind = "holiday_schedule"
    elif iso >= record["regular_resumes"]:
        # Published weekly pattern, not a confirmation for a future date.
        hours = record["weekly"][str(day.weekday())]
        kind = "regular_pattern"
    else:
        return None
    closing = None
    if hours and kind == "holiday_schedule":
        h, m = map(int, hours[1].split(":"))
        mins = h * 60 + m - record["cash_counter_closes_minutes_early"]
        closing = f"{mins // 60:02}:{mins % 60:02}"
    return {"date": iso, "hours": hours, "type": kind, "cash_counter_closes": closing,
            "checked_on": data["checked_on"], "source": record["source"],
            "contacts": record["contacts"]}


def active(calendar, day):
    # This first edition is deliberately limited to Dec 23–31, 2026.
    if not date(2026, 12, 23) <= day <= date(2026, 12, 31):
        raise ValueError("Day outside verified calendar window")
    holiday = day.day in (24, 25, 26)
    workday = day.weekday() < 5 and not holiday
    if calendar == "workday":
        return workday
    if calendar == "workday20":
        return workday
    if calendar == "weekend20":
        return day.weekday() >= 5 and not holiday
    if calendar == "daily20" or calendar == "winter20":
        return not holiday
    if calendar == "daily18":
        return not holiday and day.day != 31
    if calendar in {"summer20", "school_workday"}:
        return False
    raise ValueError("Unknown timetable calendar")


def load_mhd():
    data = load("banik_mhd_2026.json")
    for route in data["routes"]:
        for trip in route["trips"]:
            if len(trip["times"]) != len(route["stops"]) or trip["calendar"] not in CALENDARS:
                raise ValueError("Invalid timetable shape")
            times = [time.fromisoformat(t) for t in trip["times"] if t is not None]
            if times != sorted(times):
                raise ValueError("Non-monotonic timetable")
    return data


def departures(origin, destination, day, after, data=None):
    data = load_mhd() if data is None else data
    iso = day.isoformat()
    if not data["query_from"] <= iso <= data["valid_until"]:
        return {"status": "outside_verified_period", "departures": []}
    start, end = key(origin), key(destination)
    if not start or not end or start == end:
        return {"status": "clarification_required", "departures": []}
    all_stops = sorted({key(stop) for route in data["routes"] for stop in route["stops"]})
    if start not in all_stops or end not in all_stops:
        return {"status": "unknown_stop", "departures": [], "known_stops": all_stops}
    results = {}
    for route in data["routes"]:
        stops = [key(n) for n in route["stops"]]
        for trip in route["trips"]:
            if not active(trip["calendar"], day):
                continue
            for i, stop in enumerate(stops):
                dep = trip["times"][i]
                if stop != start or dep is None or time.fromisoformat(dep) < after:
                    continue
                for j in range(i + 1, len(stops)):
                    arr = trip["times"][j]
                    if stops[j] == end and arr is not None:
                        identity = (dep, arr, route["line"])
                        results.setdefault(identity, {"line": route["line"], "trip": trip["id"],
                            "departure": dep, "arrival": arr,
                            "origin": route["stops"][i], "destination": route["stops"][j],
                            "source": data["sources"][str(route["line"])]["url"]})
                        break
    ordered = [results[k] for k in sorted(results)]
    return {"status": "published_timetable" if ordered else "no_direct_match",
            "checked_on": data["checked_on"], "valid_until": data["valid_until"],
            "departures": ordered[:5], "count": len(ordered),
            "realtime": False}


def waste_notice():
    data = load("banik_city_2026.json")
    return dict(data["waste_notice"], checked_on=data["checked_on"])
