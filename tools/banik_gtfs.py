"""Bounded local GTFS importer; all data is static and normalized."""
import argparse
import csv
import hashlib
import io
import json
import re
import zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[1] / "config"
MAX_ZIP = 20_000_000
MAX_EXPANDED = 80_000_000
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def metadata():
    return json.loads((CONFIG / "banik_transport_sources.json").read_text(encoding="utf-8"))


def gtfs_date(value):
    if not re.fullmatch(r"\d{8}", value):
        raise ValueError("Invalid GTFS date")
    return date(int(value[:4]), int(value[4:6]), int(value[6:])).isoformat()


def seconds(value):
    if not re.fullmatch(r"\d{1,2}:\d{2}:\d{2}", value):
        raise ValueError("Invalid GTFS time")
    h, m, s = map(int, value.split(":"))
    if h >= 48 or m >= 60 or s >= 60:
        raise ValueError("Invalid GTFS time")
    return h * 3600 + m * 60 + s


def unique(rows, key):
    result = {}
    for row in rows:
        k = row[key]
        if not k or k in result:
            raise ValueError(f"Duplicate or empty {key}")
        result[k] = row
    return result


def import_gtfs(path, source, *, audit_only=False):
    """No network; rights and digest are explicit; only audit permits unapproved feeds."""
    if not audit_only and source["status"] != "approved_open_data":
        raise ValueError("Source rights must be approved before import")
    path = Path(path)
    if path.stat().st_size > MAX_ZIP:
        raise ValueError("Archive too large")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    expected = source.get("sha256") or source.get("candidate_sha256")
    if digest != expected:
        raise ValueError("Unreviewed source digest")
    with zipfile.ZipFile(path) as z:
        if sum(f.file_size for f in z.infolist()) > MAX_EXPANDED:
            raise ValueError("Expanded archive too large")

        def rows(name, optional=False):
            matches = [f for f in z.infolist() if f.filename == name + ".txt"]
            if not matches and optional:
                return []
            if len(matches) != 1:
                raise ValueError("Missing or duplicate " + name)
            with z.open(matches[0]) as stream:
                return list(csv.DictReader(io.TextIOWrapper(stream, encoding="utf-8-sig")))

        stops = unique(rows("stops"), "stop_id")
        routes = unique(rows("routes"), "route_id")
        trips = unique(rows("trips"), "trip_id")
        calendars = unique(rows("calendar", True), "service_id")
        exceptions = rows("calendar_dates", True)
        stop_times = rows("stop_times")
        info = rows("feed_info", True)
        frequencies = rows("frequencies", True)
        if frequencies:
            raise ValueError("Frequency-based services not supported")
        if not calendars and not exceptions:
            raise ValueError("No service calendar")
        by_trip = defaultdict(list)
        for row in stop_times:
            if row["trip_id"] not in trips or row["stop_id"] not in stops:
                raise ValueError("Orphan stop_time")
            by_trip[row["trip_id"]].append(row)
        counts = {"stops": len(stops), "routes": len(routes), "trips": len(trips),
                  "stop_times": len(stop_times), "services": len(calendars),
                  "calendar_exceptions": len(exceptions)}
        if audit_only:
            starts = [gtfs_date(r["start_date"]) for r in calendars.values()]
            ends = [gtfs_date(r["end_date"]) for r in calendars.values()]
            return {"sha256": digest, "counts": counts, "calendar_from": min(starts, default=None),
                    "calendar_until": max(ends, default=None), "rights_status": source["status"]}

        if len(info) != 1:
            raise ValueError("Explicit feed metadata required for approved rail")
        valid_from, valid_until = gtfs_date(info[0]["feed_start_date"]), gtfs_date(info[0]["feed_end_date"])
        if (valid_from, valid_until, info[0]["feed_version"]) != (
                source["valid_from"], source["valid_until"], source["version"]):
            raise ValueError("Feed version/validity differs from reviewed metadata")
        hubs = {sid for sid, stop in stops.items() if stop["stop_name"] in source["hubs"]}
        if len(hubs) != len(source["hubs"]):
            raise ValueError("Hub mapping ambiguous/missing")
        selected, used_stops, used_services = [], set(), set()
        for tid, trip in sorted(trips.items()):
            raw = by_trip[tid]
            if not any(r["stop_id"] in hubs for r in raw):
                continue
            route = routes[trip["route_id"]]
            rtype = int(route["route_type"])
            if rtype != 2 and not 100 <= rtype <= 117:
                continue
            ordered = sorted(raw, key=lambda x: int(x["stop_sequence"]))
            if len({r["stop_sequence"] for r in ordered}) != len(ordered):
                raise ValueError("Duplicate stop sequence")
            times = []
            last = -1
            for row in ordered:
                a, d = seconds(row["arrival_time"]), seconds(row["departure_time"])
                if not last <= a <= d:
                    raise ValueError("Non-monotonic stop times")
                last = d
                # Skip request-only boarding/alighting, never treat it as standard.
                pickup = row.get("pickup_type", "") in ("", "0")
                drop = row.get("drop_off_type", "") in ("", "0")
                times.append([row["stop_id"], a, d, int(pickup), int(drop)])
                used_stops.add(row["stop_id"])
            used_services.add(trip["service_id"])
            selected.append([tid, route["route_short_name"], trip["service_id"], times])
        calendar = {}
        for sid in sorted(used_services):
            row = calendars.get(sid)
            calendar[sid] = ([gtfs_date(row["start_date"]), gtfs_date(row["end_date"]),
                              "".join(row[k] for k in DAYS)] if row else None)
            if row and any(row[k] not in ("0", "1") for k in DAYS):
                raise ValueError("Invalid calendar flag")
        overrides = {}
        for row in exceptions:
            sid = row["service_id"]
            if sid not in used_services:
                continue
            day = gtfs_date(row["date"])
            kind = int(row["exception_type"])
            if kind not in (1, 2) or day in overrides.setdefault(sid, {}):
                raise ValueError("Duplicate or invalid exception")
            overrides[sid][day] = kind
        if any(calendar[s] is None and s not in overrides for s in used_services):
            raise ValueError("Missing service definition")
        return {"source": source, "valid_from": valid_from, "valid_until": valid_until,
                "counts": counts, "stations": {s: stops[s]["stop_name"] for s in sorted(used_stops)},
                "hub_ids": sorted(hubs), "calendars": calendar, "exceptions": overrides,
                "trips": selected}


def serialize(result):
    # Readable compact format; a single trip per line for Git review.
    if "trips" not in result:
        return json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    fields = [f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False, separators=(',', ':'))}"
              for k, v in result.items() if k != "trips"]
    trips = ",\n".join("    " + json.dumps(t, ensure_ascii=False, separators=(",", ":"))
                       for t in result["trips"])
    return "{\n" + ",\n".join(fields) + ',\n  "trips": [\n' + trips + "\n  ]\n}\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    parser.add_argument("--source", choices=("rail", "bus"), default="rail")
    parser.add_argument("--audit-only", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = import_gtfs(args.archive, metadata()[args.source], audit_only=args.audit_only)
    if args.output:
        # Atomic write; never change the checked-in snapshot unless explicitly requested.
        temporary = args.output.with_suffix(args.output.suffix + ".tmp")
        temporary.write_text(serialize(result), encoding="utf-8")
        temporary.replace(args.output)
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
