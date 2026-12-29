"""Static regional transit routing with source-aware, fail-closed fallbacks."""
import json
import re
import unicodedata
from datetime import datetime, time, timedelta
from pathlib import Path
from urllib.parse import urlencode

if __package__:
    from .banik_gtfs import metadata
else:
    from banik_gtfs import metadata

SNAPSHOT = Path(__file__).resolve().parents[1] / "config" / "banik_rail_2027.json"
MIN_TRANSFER = 10 * 60
MAX_TRANSFER = 120 * 60
MAX_JOURNEY = 12 * 3600
CP = "https://cp.sk"
ALIASES = {"handlova zeleznicna stanica": "handlova",
           "handlova zel stanica": "handlova", "prievidza zeleznicna stanica": "prievidza",
           "ziar nad hronom": "ziar n hronom", "bratislava hlavna stanica": "bratislava hl st"}


def normalize(s):
    s = ''.join(c for c in unicodedata.normalize("NFKD", s.casefold())
                if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def cp_link(mode, origin, destination, day, after, *, arrive_by=False):
    if mode not in {"rail", "bus", "trip", "mhd"}:
        raise ValueError("Invalid mode")
    if any(not isinstance(x, str) or not x.strip() or len(x) > 160 for x in (origin, destination)):
        raise ValueError("Invalid stop name")
    if after.tzinfo is not None:
        raise ValueError("Use local Europe/Bratislava time")
    path = {"rail": "vlak", "bus": "bus", "trip": "vlakbusmhd", "mhd": "vlakbusmhd"}[mode]
    # Prefill only. Do not fetch, embed, or submit the third-party results.
    # CP's documented dates use d.m.yyyy and times h:mm.
    params = {"f": origin, "t": destination, "date": f"{day.day}.{day.month}.{day.year}",
              "time": after.strftime("%H:%M")}
    if arrive_by:
        params["byarr"] = "true"
    return f"{CP}/{path}/spojenie/?{urlencode(params)}"


def snapshot():
    data = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    src = metadata()["rail"]
    if data["source"] != src or src["status"] != "approved_open_data":
        raise ValueError("Unreviewed rail snapshot")
    return data


def service_active(data, service, day):
    iso = day.isoformat()
    if not data["valid_from"] <= iso <= data["valid_until"]:
        return False
    exception = data["exceptions"].get(service, {}).get(iso)
    if exception is not None:
        return exception == 1
    base = data["calendars"].get(service)
    return bool(base and base[0] <= iso <= base[1] and base[2][day.weekday()] == "1")


def resolve(stations, name):
    key = normalize(name)
    key = ALIASES.get(key, key)
    matches = [sid for sid, n in stations.items() if normalize(n) == key]
    if len(matches) == 1:
        return matches[0], []
    # Suggestions never silently select a station.
    suggestions = [n for n in stations.values() if key and key in normalize(n)][:8]
    return None, suggestions


def formatted(base, seconds):
    return (base + timedelta(seconds=seconds)).isoformat(timespec="minutes")


def rail_plan(origin, destination, day, after, *, arrive_by=False, data=None):
    if after.tzinfo is not None:
        raise ValueError("Use local Europe/Bratislava time")
    data = snapshot() if data is None else data
    iso = day.isoformat()
    details = {"source": data["source"]["catalog"], "license": data["source"]["license"],
               "license_url": data["source"]["license_url"], "version": data["source"]["version"],
               "valid_from": data["valid_from"], "valid_until": data["valid_until"],
               "realtime": False, "coverage": "Handlová and selected railway interchange hubs",
               "minimum_transfer_minutes": MIN_TRANSFER // 60, "journeys": []}
    if not data["valid_from"] <= iso <= data["valid_until"]:
        return dict(details, status="outside_verified_period")
    start, start_options = resolve(data["stations"], origin)
    end, end_options = resolve(data["stations"], destination)
    if not start or not end or start == end:
        return dict(details, status="unknown_or_ambiguous_stop",
                    origin_suggestions=start_options, destination_suggestions=end_options)
    base = datetime.combine(day, time())
    target = after.hour * 3600 + after.minute * 60 + after.second
    window_start = target - MAX_JOURNEY if arrive_by else target
    window_end = target if arrive_by else target + MAX_JOURNEY
    services = []
    # Include previous service day for trips with GTFS times >=24:00,
    # and next day for late-evening trips, respecting validity.
    for offset in (-1, 0, 1):
        active_day = day + timedelta(days=offset)
        for tid, line, service, rows in data["trips"]:
            if not service_active(data, service, active_day):
                continue
            delta = offset * 86400
            shifted = [(stop, a + delta, d + delta, pickup, drop) for stop, a, d, pickup, drop in rows]
            if shifted[-1][1] < window_start or shifted[0][2] > window_end:
                continue
            services.append((tid, line, active_day.isoformat(), shifted))

    def leg(trip, b, e):
        tid, line, service_day, rows = trip
        return {"trip_id": tid, "train": line, "mode": "rail", "service_date": service_day,
                "origin": data["stations"][rows[b][0]], "destination": data["stations"][rows[e][0]],
                "departure": formatted(base, rows[b][2]), "arrival": formatted(base, rows[e][1])}

    candidates = {}
    second = {}
    for trip in services:
        rows = trip[3]
        for j, (stop, _, departure, pickup, _) in enumerate(rows):
            if not pickup or departure < window_start or departure > window_end:
                continue
            for k in range(j + 1, len(rows)):
                dest, arrival, _, _, drop = rows[k]
                if dest == end and drop and arrival <= window_end:
                    second.setdefault(stop, []).append((departure, arrival, trip, j, k))
                    break

    def add(dep, arr, legs):
        if not window_start <= dep <= arr <= window_end or arr - dep > MAX_JOURNEY:
            return
        identity = tuple((l["trip_id"], l["service_date"], l["departure"], l["arrival"]) for l in legs)
        candidates[identity] = (dep, arr, legs)

    for trip in services:
        rows = trip[3]
        for i, (stop, _, dep, pickup, _) in enumerate(rows):
            if stop != start or not pickup or not window_start <= dep <= window_end:
                continue
            for j in range(i + 1, len(rows)):
                change, arr, _, _, drop = rows[j]
                if not drop or arr > window_end:
                    continue
                if change == end:
                    add(dep, arr, [leg(trip, i, j)])
                    continue
                # Connections only at the identical station ID; no guessed walks.
                if change == start:
                    continue
                for d2, a2, next_trip, b, e in second.get(change, []):
                    if MIN_TRANSFER <= d2 - arr <= MAX_TRANSFER and trip[:3] != next_trip[:3]:
                        add(dep, a2, [leg(trip, i, j), leg(next_trip, b, e)])
    ordered = sorted(candidates.values(), key=lambda x: (-x[0], len(x[2]), x[1]) if arrive_by
                     else (x[1], len(x[2]), -x[0]))
    # Drop dominated connections; direct and 1-change alternatives remain when meaningful.
    kept = []
    for dep, arr, legs in ordered:
        if any(d >= dep and a <= arr and len(l) <= len(legs) for d, a, l in kept):
            continue
        kept.append((dep, arr, legs))
    details["journeys"] = [{"departure": formatted(base, d), "arrival": formatted(base, a),
                            "duration_minutes": (a - d) // 60, "transfers": len(ls) - 1, "legs": ls}
                           for d, a, ls in kept[:5]]
    details["status"] = "published_timetable" if kept else "no_match_in_snapshot"
    return details


def plan(mode, origin, destination, day, after, *, arrive_by=False):
    links = {"planner": cp_link(mode, origin, destination, day, after, arrive_by=arrive_by),
             "realtime_rail": metadata()["realtime"]["rail"],
             "bus_operator": metadata()["bus"]["official"]}
    if mode in {"rail", "trip"}:
        result = rail_plan(origin, destination, day, after, arrive_by=arrive_by)
        result["links"] = links
        if mode == "trip":
            # Never imply rail-only search evaluated all modes.
            result["scope_note"] = "Vyhľadané len vlaky. Autobusy a kombinované spoje over na CP."
        return result
    return {"status": "external_planner", "journeys": [], "links": links,
            "realtime": False, "scope_note": "Autobusový dataset zatiaľ nemá schválené práva na opätovné použitie."}
