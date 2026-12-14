"""Shared components extracted from transport roads."""

import json
from collections import defaultdict
from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import count

from shapely import line_merge
from shapely.geometry import LineString, MultiLineString
from shapely.strtree import STRtree

ROAD_LAYERS = (3, 5, 7, 9, 11, 13)

SPEEDS_KMH = {"1": 110, "2": 70, "3": 55, "4": 45, "5": 110, "6": 80}

MAX_SNAP_M = 750


@dataclass(frozen=True)
class Road:
    key: str
    start: str
    end: str
    label: str
    direction: str
    speed: int
    geom: LineString
    exit_station_m: int | None

    @property
    def metres(self):
        return self.geom.length

    def distance(self, metres):
        return metres, metres * 0.06 / self.speed

    def directions(self):
        if self.direction in {"0", "1"}:
            yield self.start, self.end
        if self.direction in {"0", "2"}:
            yield self.end, self.start


@dataclass(frozen=True)
class Snap:
    road: Road
    position: float
    offset: float

    def links(self, outbound):
        start, end = self.road.start, self.road.end
        remaining = self.road.metres - self.position
        start_allowed, end_allowed = ("2", "1") if outbound else ("1", "2")
        if self.position <= 0.001 or self.road.direction in {"0", start_allowed}:
            yield start, self.road.distance(self.position)
        if remaining <= 0.001 or self.road.direction in {"0", end_allowed}:
            yield end, self.road.distance(remaining)


def load_roads(paths):
    roads = {}
    for layer in ROAD_LAYERS:
        source = f"rsd_uls_{layer}"
        payload = json.loads(paths[source].read_text())
        if (
            payload.get("exceededTransferLimit")
            or payload.get("spatialReference", {}).get("latestWkid") != 5514
            or payload.get("geometryType") != "esriGeometryPolyline"
        ):
            raise ValueError(f"{source}: incomplete response or incorrect road geometry")
        for feature in payload["features"]:
            attrs = feature["attributes"]
            if attrs["VYM_TAHY"].strip() in {"Q", "T"}:
                continue
            key = attrs["CIS_USEKU"]
            if len(key) not in {18, 20} or attrs["DOPR_SMERY"] not in {"0", "1", "2"}:
                raise ValueError(f"{source}: unsupported edge identifiers or direction {attrs}")
            lines = feature["geometry"]["paths"]
            geometry = (
                LineString(lines[0])
                if len(lines) == 1
                else line_merge(MultiLineString(lines), directed=True)
            )
            if geometry.geom_type != "LineString" or geometry.length <= 0:
                raise ValueError(f"{source}: disconnected or empty edge {key}")
            is_ramp = attrs["PAPR_VETEV"] == "VETEV"
            label = attrs["SILNICE"].split()[0]
            speed = 40 if is_ramp else SPEEDS_KMH.get(attrs["KOD_R"], 40)
            station = attrs["STANICENI1"] if is_ramp and label == "D35" else None
            road = Road(
                key,
                key[:10].strip(),
                key[10:].strip(),
                label,
                attrs["DOPR_SMERY"],
                speed,
                geometry,
                station,
            )
            if key in roads and roads[key] != road:
                raise ValueError(f"{source}: conflicting road edge {key}")
            roads[key] = road
    return list(roads.values())


class RoadNetwork:
    def __init__(self, roads, exit_stations=(), *, mainline=None):
        self.adjacency = defaultdict(list)
        self.non_motorway = []
        mainline_nodes = set()
        for road in roads:
            for start, end in road.directions():
                self.adjacency[start].append(
                    (end, road.distance(road.metres), road.label, road.exit_station_m)
                )
            if not road.label.startswith("D") and road.speed != SPEEDS_KMH["6"]:
                self.non_motorway.append(road)
            if road.label == mainline and road.exit_station_m is None:
                mainline_nodes.update((road.start, road.end))

        self.exit_nodes = defaultdict(set)
        for road in roads:
            if road.exit_station_m in exit_stations:
                for _, end in road.directions():
                    if end in mainline_nodes:
                        self.exit_nodes[road.exit_station_m].add(end)
        if set(self.exit_nodes) != set(exit_stations):
            raise ValueError(
                "All named exits must have an inbound ramp joined to the selected mainline"
            )
        self.snap_index = STRtree([edge.geom for edge in self.non_motorway])

    def snap(self, point):
        edge = self.non_motorway[self.snap_index.nearest(point)]
        return Snap(edge, edge.geom.project(point), point.distance(edge.geom))

    def approaches(self, snap, local_only=False):
        distances = {}
        sequence = count()
        queue = []
        if snap.offset > MAX_SNAP_M:
            return distances
        for node, cost in snap.links(outbound=True):
            heappush(queue, (cost, next(sequence), node, frozenset({snap.road.label})))
        while queue:
            cost, _, node, labels = heappop(queue)
            if node in distances:
                continue
            distances[node] = cost, labels
            for neighbor, leg, label, ramp in self.adjacency[node]:
                if local_only and label == "D35" and ramp is None:
                    continue
                if neighbor not in distances:
                    combined = cost[0] + leg[0], cost[1] + leg[1]
                    heappush(queue, (combined, next(sequence), neighbor, labels | {label}))
        return distances

    def trip(self, origin, destination, approaches):
        if max(origin.offset, destination.offset) > MAX_SNAP_M:
            return None
        candidates = []
        if origin.road == destination.road:
            difference = destination.position - origin.position
            if (difference >= 0 and origin.road.direction in {"0", "1"}) or (
                difference <= 0 and origin.road.direction in {"0", "2"}
            ):
                candidates.append((origin.road.distance(abs(difference)), {origin.road.label}))
        for node, leg in destination.links(outbound=False):
            if node in approaches:
                cost, labels = approaches[node]
                candidates.append(
                    ((cost[0] + leg[0], cost[1] + leg[1]), labels | {destination.road.label})
                )
        return min(candidates, key=lambda match: match[0], default=None)

    def approach_exit(self, station, approaches):
        candidates = [
            approaches[node] for node in sorted(self.exit_nodes[station]) if node in approaches
        ]
        return min(candidates, key=lambda match: match[0], default=None)
