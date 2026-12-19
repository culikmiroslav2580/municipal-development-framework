"""Derive the display-only SVG boundary from the pinned EPSG:5514 Handlová GML."""

import argparse
import json
from pathlib import Path

from municipal_framework.sk.mining import boundary


def extract(raw):
    geom, pin = boundary(raw)
    simplified = geom.simplify(25, preserve_topology=True)
    minx, miny, maxx, maxy = geom.bounds
    scale = min(520 / (maxx - minx), 520 / (maxy - miny))
    ox = (600 - (maxx - minx) * scale) / 2
    oy = (600 - (maxy - miny) * scale) / 2

    def ring(coords):
        points = [f"{ox + (x-minx)*scale:.2f},{oy + (maxy-y)*scale:.2f}"
                  for x, y, *_ in coords]
        return "M" + "L".join(points) + "Z"

    polygons = simplified.geoms if simplified.geom_type == "MultiPolygon" else [simplified]
    path = "".join(ring(p.exterior.coords) + "".join(ring(h.coords) for h in p.interiors)
                   for p in polygons)
    return dict(path=path, viewBox="0 0 600 600", code="513997", name="Handlová",
                simplification_m=25, display_scale=round(scale, 9),
                area_m2=round(geom.area, 2), normalized_sha256=pin["content_sha256"],
                source=pin["url"], licence="CC BY 4.0", attribution="© GKÚ Bratislava / ÚGKK SR")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gml", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.write_text(json.dumps(extract(args.gml.read_bytes()), ensure_ascii=False,
                                   sort_keys=True, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
