"""Shared components extracted from transport timetable."""

import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from io import BytesIO
from xml.etree import ElementTree
from zipfile import ZipFile

MIN_TRANSFER = 5

MAX_TRANSFER = 45

MAX_JOURNEY = 120

DAY_CODES = set("1234567+X")


@dataclass(frozen=True)
class Stop:
    name: str
    arrival: int | None
    departure: int | None
    codes: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Service:
    label: str
    source: str
    stops: tuple[Stop, ...]


def jdf_rows(archive, name):
    return csv.reader(
        row.removesuffix(";")
        for row in archive.read(name + ".txt").decode("cp1250").splitlines()
        if row
    )


def jdf_date(text):
    return datetime.strptime(text, "%d%m%Y").date()


def active_on_weekday(day, codes, exceptions):
    """Apply selected JDF 1.11 calendars on a non-holiday weekday."""
    if day.weekday() > 4:
        raise ValueError("This timetable screen is defined for a non-holiday weekday")
    dated = defaultdict(list)
    for row in exceptions:
        if row[4]:
            dated[row[4]].append(
                jdf_date(row[5]) <= day <= jdf_date(row[6] or row[5]) if row[5] else True
            )
        elif row[3] in {"T", "!"}:
            return False
    if dated.keys() - set("12345678"):
        raise ValueError(f"Unknown JDF calendar rules {dated.keys()}")
    if dated["3"]:
        return any(dated["3"])
    if any(dated["4"]):
        return False
    if any(dated["2"]):
        return True
    is_weekday = not DAY_CODES.intersection(codes) or "X" in codes or str(day.isoweekday()) in codes
    parity = day.isocalendar().week % 2
    checks = (
        not dated["1"] or any(dated["1"]),
        not any(dated["5"] + dated["7"]) or parity == 1,
        not any(dated["6"] + dated["8"]) or parity == 0,
    )
    return is_weekday and all(checks)


def timetable_minutes(text):
    if not text or not text.isdecimal():
        return None
    value = int(text)
    if value % 100 > 59:
        raise ValueError(f"Invalid timetable time {text}")
    return value // 100 * 60 + value % 100


def bus_services(path, day, bus_lines):
    seen = set()
    with ZipFile(path) as archive:
        for member in archive.namelist():
            with ZipFile(BytesIO(archive.read(member))) as line:
                if "Linky.txt" not in line.namelist():
                    continue
                route = next(jdf_rows(line, "Linky"))
                number = route[0]
                if number not in bus_lines or not jdf_date(route[13]) <= day <= jdf_date(route[14]):
                    continue
                if number in seen:
                    raise ValueError(f"Bus line {number}: overlapping JDF batches on {day}")
                seen.add(number)
                if next(jdf_rows(line, "VerzeJDF"))[0] != "1.11":
                    raise ValueError(f"Bus line {number}: expected JDF 1.11")
                keys = {row[0]: row[1] for row in jdf_rows(line, "Pevnykod")}
                stops = {
                    row[0]: (",".join(row[1:4]), row[6:12]) for row in jdf_rows(line, "Zastavky")
                }
                exceptions = defaultdict(list)
                for row in jdf_rows(line, "Caskody"):
                    exceptions[row[1]].append(row)
                times = defaultdict(list)
                for row in jdf_rows(line, "Zasspoje"):
                    times[row[1]].append(row)
                for trip in jdf_rows(line, "Spoje"):
                    trip_number = trip[1]
                    codes = {keys[key] for key in trip[2:12] if key}
                    if codes.intersection({"T", "!"}) or not active_on_weekday(
                        day,
                        codes,
                        exceptions[trip_number],
                    ):
                        continue
                    visits = []
                    for row in sorted(
                        times[trip_number],
                        key=lambda x: int(x[2]),
                        reverse=int(trip_number) % 2 == 0,
                    ):
                        name, stop_keys = stops[row[3]]
                        place_codes = frozenset(keys[key] for key in [*stop_keys, *row[5:9]] if key)
                        arrival, departure = map(timetable_minutes, row[10:12])
                        if arrival is None and departure is None or {"T", "!"} & place_codes:
                            continue
                        visits.append(Stop(name, arrival, departure, place_codes))
                    if len(visits) >= 2:
                        label = f"Bus {number[-3:]} trip {trip_number}"
                        yield Service(label, f"cis_bus_jdf:{member}", tuple(visits))
    if seen != bus_lines:
        raise ValueError(f"Missing selected bus timetable for {sorted(bus_lines - seen)}")


def rail_stop(row):
    if row.findtext("TrainType") != "1" or not any(
        tag.text == "0001" for tag in row.findall("TrainActivity/TrainActivityType")
    ):
        return None
    name = row.findtext("Location/PrimaryLocationName")
    times = {
        tag.attrib["TimingQualifierCode"]: int(tag.findtext("Offset")) * 1440
        + timetable_minutes(tag.findtext("Time")[:5].replace(":", ""))
        for tag in row.findall("TimingAtLocation/Timing")
    }
    return Stop(name, times.get("ALA"), times.get("ALD"))


def rail_services(path, day, rail_locations):
    with ZipFile(path) as archive:
        for name in archive.namelist():
            if not name.endswith(".xml") or name.startswith("cancel_"):
                continue
            content = archive.read(name)
            if not any(f">{stop}<".encode() in content for stop in rail_locations):
                continue
            document = ElementTree.fromstring(content)
            info = document.find("CZPTTInformation")
            calendar = info.find("PlannedCalendar")
            start = datetime.fromisoformat(calendar.findtext("ValidityPeriod/StartDateTime")).date()
            index = (day - start).days
            days = calendar.findtext("BitmapDays")
            if index < 0 or index >= len(days) or days[index] != "1":
                continue
            visits = tuple(
                stop
                for row in info.findall("CZPTTLocation")
                if (stop := rail_stop(row)) is not None
            )
            if len(visits) >= 2:
                number = info.findtext("CZPTTLocation/OperationalTrainNumber")
                yield Service(f"Rail {number}", f"cis_rail_2027:{name}", visits)


@dataclass(frozen=True)
class Ride:
    service: Service
    origin: Stop
    destination: Stop
    depart: int
    arrive: int


def ride_options(service, index):
    origin = service.stops[index]
    for destination in service.stops[index + 1 :]:
        arrive = destination.arrival if destination.arrival is not None else destination.departure
        if (
            ")" not in destination.codes
            and not (set("§ABCD") & origin.codes & destination.codes)
            and arrive is not None
            and 0 < arrive - origin.departure <= MAX_JOURNEY
        ):
            yield Ride(service, origin, destination, origin.departure, arrive)


class Timetable:
    def __init__(self, services, stop_groups=None, transfer_groups=()):
        self.stop_groups = stop_groups or {}
        self.boardings = defaultdict(list)
        self.by_group = defaultdict(list)
        seen = set()
        for service in services:
            key = service.label, service.stops
            if key in seen:
                continue
            seen.add(key)
            previous = -1
            for index, stop in enumerate(service.stops):
                for event in (stop.arrival, stop.departure):
                    if event is not None:
                        if event < previous:
                            raise ValueError(f"Timetable clock reversed on {service.label}")
                        previous = event
                if (
                    stop.departure is not None
                    and index < len(service.stops) - 1
                    and "(" not in stop.codes
                ):
                    self.boardings[stop.name].append((service, index))
                    group = self.stop_groups.get(stop.name, stop.name)
                    if group in transfer_groups:
                        self.by_group[group].append((service, index))

    def connections(self, origins, destinations, window):
        """Keep the fastest journey available for each distinct first departure."""
        targets = set(destinations)
        options = {}
        direct = set()

        def consider(rides):
            first, last = rides[0], rides[-1]
            duration = last.arrive - first.depart
            if duration > MAX_JOURNEY:
                return
            if last.destination.name == first.origin.name:
                return
            if last.destination.name in targets:
                key = first.service.source, first.service.label
                if len(rides) == 1:
                    direct.add(key)
                rank = (duration, len(rides), first.depart, last.destination.name)
                if key not in options or rank < options[key][0]:
                    options[key] = rank, rides
                return
            if len(rides) == 3 or last.destination.name in origins:
                return
            used = {(ride.service.source, ride.service.label) for ride in rides}
            group = self.stop_groups.get(last.destination.name, last.destination.name)
            visited = {self.stop_groups.get(ride.origin.name, ride.origin.name) for ride in rides}
            if group in visited:
                return
            for service, index in self.by_group[group]:
                stop = service.stops[index]
                wait = stop.departure - last.arrive
                minimum = MIN_TRANSFER if stop.name == last.destination.name else 8
                if minimum <= wait <= MAX_TRANSFER and (service.source, service.label) not in used:
                    for ride in ride_options(service, index):
                        consider((*rides, ride))

        for departure_stop in origins:
            for service, index in self.boardings[departure_stop]:
                if window[0] <= service.stops[index].departure < window[1]:
                    for ride in ride_options(service, index):
                        consider((ride,))
        journeys = [rides for _, rides in sorted(options.values(), key=lambda item: item[0])]
        return journeys, direct
