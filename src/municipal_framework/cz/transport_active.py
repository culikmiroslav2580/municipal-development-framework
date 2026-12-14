"""Model geometric connectivity on a local ZABAGED street, road and path sample."""

import json
from collections import defaultdict
from heapq import heappop, heappush
from itertools import pairwise
from math import dist

from shapely.geometry import LineString
from shapely.strtree import STRtree

MAX_ACTIVE_SNAP_M = 150


def active_segments(paths, mode):
    segments = set()
    for source, path in paths.items():
        if not source.startswith("zabaged_"):
            continue
        _, layer, _ = source.split("_")
        payload = json.loads(path.read_text())
        if (
            payload.get("exceededTransferLimit")
            or payload.get("spatialReference", {}).get("latestWkid") != 5514
            or payload.get("geometryType") != "esriGeometryPolyline"
        ):
            raise ValueError(f"{source}: incomplete response or incorrect path geometry")
        for feature in payload["features"]:
            attrs = feature["attributes"]
            if layer == "79" and not attrs["typsil_p"].startswith("silnice"):
                continue
            if mode == "cycle" and (
                layer == "82"
                or layer == "83"
                and attrs["typcesty_p"] != "cesta udržovaná"
                or layer == "84"
                and not attrs["typulice_p"].startswith("ulice sjízdná")
            ):
                continue
            for line in feature["geometry"]["paths"]:
                vertices = [tuple(round(c, 2) for c in point) for point in line]
                segments.update(tuple(sorted((a, b))) for a, b in pairwise(vertices) if a != b)
    return sorted(segments)


class ActiveNetwork:
    """Connect coincident vertices without adding undocumented geometric crossings."""

    def __init__(self, segments):
        self.adjacency = defaultdict(dict)
        for start, end in segments:
            length = dist(start, end)
            self.adjacency[start][end] = length
            self.adjacency[end][start] = length
        self.segments = segments
        self.lines = [LineString(segment) for segment in segments]
        self.index = STRtree(self.lines)

    def snap(self, point):
        edge = self.index.nearest(point)
        line = self.lines[edge]
        return edge, line.project(point), line.distance(point)

    def _links(self, edge, position):
        a, b = self.segments[edge]
        return (a, position), (b, self.lines[edge].length - position)

    def approaches(self, snap):
        edge, projected, offset = snap
        if offset > MAX_ACTIVE_SNAP_M:
            return {}
        queue = [(length, node) for node, length in self._links(edge, projected)]
        queue.sort()
        result = {}
        while queue:
            length, node = heappop(queue)
            if node in result:
                continue
            result[node] = length
            for nxt, leg in self.adjacency[node].items():
                if nxt not in result:
                    heappush(queue, (length + leg, nxt))
        return result

    def trip_metres(self, origin, destination, approaches):
        edge, position, offset = destination
        if offset > MAX_ACTIVE_SNAP_M or origin[2] > MAX_ACTIVE_SNAP_M:
            return None
        candidates = [
            approaches[node] + length
            for node, length in self._links(edge, position)
            if node in approaches
        ]
        if edge == origin[0]:
            candidates.append(abs(position - origin[1]))
        return min(candidates, default=None)
