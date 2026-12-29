"""Handlová documentary and registered geological feature screening."""

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from importlib.resources import files
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

from pypdf import PdfReader

from .housing_analysis import canonical, digest

BASE = "https://ags.geology.sk/arcgis/rest/services/Geofond"
LAYERS = {
    "mining_points": ("sbd_vect", 0, "Point"),
    "mining_lines": ("sbd_vect", 1, "LineString"),
    # The 2021 service was retired (HTTP 410). The official live service
    # identifies layer 2 as SD M:10 000 (IG), layer 3 as SD M 1:50 000 (Geofond).
    "slope_10000": ("zosuvy_vect", 2, "Polygon"),
    "slope_general": ("zosuvy_vect", 3, "Polygon"),
}
DECISION_URL = (
    "https://www.handlova.sk/data/news_files/handlova.sk/113655/"
    "rozhodnutie-ou-pd-strategicky-dokument.pdf"
)
DECISION_SHA = "f8bd9e02281979bd45d3cc602b4f6b0ef79e60ab16bebcdddf8fe35a79be059e"
BATCH = 200


def documentary(raw):
    if digest(raw) != DECISION_SHA:
        raise ValueError("Changed decision PDF")
    pages = PdfReader(BytesIO(raw)).pages
    page2, page4 = (" ".join(pages[i].extract_text().split()) for i in (1, 3))
    return documentary_text(page2, page4)


def documentary_text(page2, page4):
    deposits = sorted(re.findall(r"Handlová – hnedé uhlie \((\d+)\)", page4))
    burdens = sorted(re.findall(r"Názov EZ: PD \((\d+)\)", page4))
    anchors = (
        "63270/2024 zo dňa 24.09.2024",
        "evidované staré banské diela",
        "aktívnych, potenciálnych a stabilizovaných zosuvov",
        "nízkeho až stredného radónového rizika",
        "evidované skládky odpadov",
    )
    if (
        deposits != ["26", "27"]
        or burdens != ["004", "005"]
        or not all(a in page4 for a in anchors)
        or page4.count("C sanovaná/rekultivovaná lokalita") != 2
        or "inžinierskogeologickým prieskumom" not in page2
        or "stredného radónového rizika" not in page2
    ):
        raise ValueError("Changed documentary selectors")
    return {
        "status": "observed_documentary",
        "source": DECISION_URL,
        "sha256": DECISION_SHA,
        "decision_date": "2025-07-29",
        "ministerial_statement_date": "2024-09-24",
        "pages": [2, 4],
        "scope": "katastrálne územie mesta per statement",
        "mining_works_reported_present": True,
        "coal_deposit_ids": deposits,
        "remediated_burden_ids_as_reported": [f"PD ({i})" for i in burdens],
        "waste_sites_reported_present": True,
        "reported_slope_activity_classes": ["active", "potential", "stabilised"],
        "reported_radon_range": "low_to_medium",
        "planning_conditions_reported": [
            "engineering_geological_survey",
            "active_slope_deformations_unsuitable",
            "medium_radon_assessment",
        ],
        "current_legal_or_site_suitability": None,
    }


def boundary(raw):
    import geopandas as gpd

    pin = json.loads(
        files("municipal_framework").joinpath("assets", "sk-housing.json").read_bytes()
    )["obec.gml"]
    if digest(canonical("obec.gml", raw)) != pin["content_sha256"]:
        raise ValueError("Changed municipality boundary")
    frame = gpd.read_file(raw)
    if len(frame) != 1 or frame.crs.to_epsg() != 5514:
        raise ValueError("Invalid municipality boundary")
    if str(frame.iloc[0]["Číslo_obce"]) != "513997":
        raise ValueError("Wrong municipality")
    geom = frame.geometry.iloc[0]
    if geom.is_empty or not geom.is_valid or geom.geom_type not in ("Polygon", "MultiPolygon"):
        raise ValueError("Invalid boundary geometry")
    return geom, pin


def query_urls(layer, bounds, ids=None, *, count=False):
    service, number, _ = LAYERS[layer]
    root = f"{BASE}/{service}/MapServer/{number}/query?"
    envelope = dict(
        where="1=1",
        geometry=",".join(str(float(v)) for v in bounds),
        geometryType="esriGeometryEnvelope",
        inSR=5514,
        spatialRel="esriSpatialRelIntersects",
        f="json",
    )
    if count and ids is not None:
        raise ValueError("Count query cannot specify object IDs")
    if ids is None:
        return root + urlencode({**envelope,
                                 ("returnCountOnly" if count else "returnIdsOnly"): "true"})
    return root + urlencode(
        dict(
            objectIds=",".join(map(str, ids)),
            outFields="objectid",
            returnGeometry="true",
            outSR=4326,
            f="geojson",
        )
    )


def fetch(url):
    with urlopen(url, timeout=30) as response:
        raw = response.read()
    return {
        "url": url,
        "sha256": digest(raw),
        "body": raw.decode("utf-8"),
        "retrieved_at": datetime.now(UTC).isoformat(),
    }


def payload(record, expected_url):
    raw = record["body"].encode("utf-8")
    if record["url"] != expected_url or record["sha256"] != digest(raw):
        raise ValueError("Response URL or checksum mismatch")
    data = json.loads(raw)
    if not isinstance(data, dict) or "error" in data or data.get("exceededTransferLimit"):
        raise ValueError("Server error or truncated response")
    return data


def ids_from(record, url, *, count_record=None, count_url=None):
    data = payload(record, url)
    field = data.get("objectIdFieldName")
    ids = data.get("objectIds")
    if not isinstance(field, str) or field.lower() != "objectid" or "objectIds" not in data:
        raise ValueError("Missing or unexpected ID inventory")
    # ArcGIS may return an explicit null instead of [] when no IDs exist.
    # Require an independent same-envelope count response; null alone is unknown.
    if ids is None:
        if count_record is None or count_url is None:
            raise ValueError("Null ID inventory without zero-count evidence")
        count = payload(count_record, count_url).get("count")
        if type(count) is not int or count != 0:
            raise ValueError("Null ID inventory not corroborated by zero count")
        ids = []
    elif count_record is not None:
        raise ValueError("Unexpected count evidence for non-null ID inventory")
    if not isinstance(ids, list):
        raise ValueError("Missing or unexpected ID inventory")
    if any(type(i) is not int or i < 0 for i in ids) or len(set(ids)) != len(ids):
        raise ValueError("Invalid or duplicate IDs")
    return field, sorted(ids)


def capture_layer(layer, bounds):
    url = query_urls(layer, bounds)
    count_url = query_urls(layer, bounds, count=True)

    def capture_inventory():
        record = fetch(url)
        inventory = payload(record, url)
        empty = "objectIds" in inventory and inventory["objectIds"] is None
        count = fetch(count_url) if empty else None
        parsed = ids_from(record, url, count_record=count, count_url=count_url)
        return record, count, parsed

    before, before_count, initial = capture_inventory()
    _, ids = initial
    batches = [
        fetch(query_urls(layer, bounds, ids[i : i + BATCH])) for i in range(0, len(ids), BATCH)
    ]
    after, after_count, final = capture_inventory()
    if initial != final:
        raise ValueError("ID inventory changed during capture")
    result = dict(before=before, batches=batches, after=after)
    if before_count is not None:
        result["before_count"] = before_count
    if after_count is not None:
        result["after_count"] = after_count
    return result


def capture(bounds):
    def get(layer):
        try:
            return layer, capture_layer(layer, bounds)
        except (OSError, ValueError, KeyError) as exc:
            print(f"{layer}: {exc}", file=sys.stderr)
            return layer, None

    with ThreadPoolExecutor(max_workers=4) as executor:
        return dict(executor.map(get, LAYERS))


def geometries(layer, bounds, snapshot):
    import geopandas as gpd
    from shapely.geometry import shape

    url = query_urls(layer, bounds)
    count_url = query_urls(layer, bounds, count=True)
    field, ids = ids_from(snapshot["before"], url, count_record=snapshot.get("before_count"),
                          count_url=count_url)
    if (field, ids) != ids_from(snapshot["after"], url, count_record=snapshot.get("after_count"),
                               count_url=count_url):
        raise ValueError("ID inventory changed")
    groups = [ids[i : i + BATCH] for i in range(0, len(ids), BATCH)]
    if len(groups) != len(snapshot["batches"]):
        raise ValueError("Missing response batches")
    records = {}
    kind = LAYERS[layer][2]
    allowed = {kind, "Multi" + kind}
    for group, record in zip(groups, snapshot["batches"], strict=True):
        data = payload(record, query_urls(layer, bounds, group))
        if data.get("type") != "FeatureCollection" or not isinstance(data.get("features"), list):
            raise ValueError("Invalid FeatureCollection")
        # RFC 7946 coordinates, or explicit compatible legacy CRS.
        crs = data.get("crs")
        if crs is not None and crs.get("properties", {}).get("name") not in (
            "EPSG:4326",
            "urn:ogc:def:crs:EPSG::4326",
            "urn:ogc:def:crs:OGC:1.3:CRS84",
        ):
            raise ValueError("Unexpected coordinate system")
        seen = set()
        for feature in data["features"]:
            props = feature["properties"]
            oid = props.get(field)
            if type(oid) is not int or oid not in group or oid in seen:
                raise ValueError("Duplicate or unexpected feature ID")
            seen.add(oid)
            geom = shape(feature["geometry"])
            if geom.geom_type not in allowed or geom.is_empty or not geom.is_valid:
                raise ValueError("Invalid feature geometry")
            x, y, u, v = geom.bounds
            if not (16 < x <= u < 23 and 47 < y <= v < 50):
                raise ValueError("Implausible geographic coordinates")
            records[oid] = geom
        if seen != set(group):
            raise ValueError("Feature IDs do not reconcile")
    return gpd.GeoSeries([records[i] for i in ids], crs=4326).to_crs(5514)


def screen(layer, municipality, snapshot):
    from shapely import union_all
    from shapely.geometry import box

    if snapshot is None:
        return {
            "status": "unavailable",
            "envelope_records": None,
            "intersecting_records": None,
            "mapped_overlap_m2": None,
        }
    geoms = geometries(layer, municipality.bounds, snapshot)
    if not all(g.intersects(box(*municipality.bounds).buffer(1)) for g in geoms):
        raise ValueError("Feature outside query envelope")
    intersecting = [g.intersection(municipality) for g in geoms if g.intersects(municipality)]
    return dict(
        status="query_reconciled",
        envelope_records=len(geoms),
        intersecting_records=len(intersecting),
        mapped_overlap_m2=round(union_all(intersecting).area, 2)
        if LAYERS[layer][2] == "Polygon"
        else None,
    )


def snapshot_data(path, sha256):
    raw = path.read_bytes()
    if digest(raw) != sha256:
        raise ValueError("Changed capture")
    data = json.loads(raw)
    if set(data) != set(LAYERS):
        raise ValueError("Wrong layer inventory")
    return data


def review_spatial(directory, snapshot=None, snapshot_sha256=None):
    """Spatial-only evidence; does not reverify the documentary decision."""
    geom, pin = boundary((directory / "city.gml").read_bytes())
    if (snapshot is None) != (snapshot_sha256 is None):
        raise ValueError("Capture and SHA-256 must be supplied together")
    layers = snapshot_data(snapshot, snapshot_sha256) if snapshot else dict.fromkeys(LAYERS)
    results = {layer: screen(layer, geom, layers[layer]) for layer in LAYERS}
    return dict(
        method="mining-sk/1.1.0",
        municipality="513997",
        status="partial",
        boundary_sha256=pin["content_sha256"],
        municipality_area_m2=round(geom.area, 2),
        capture_sha256=snapshot_sha256,
        query_screen=results,
        query_urls={key: query_urls(key, geom.bounds) for key in LAYERS},
        spatial_query_status="reconciled"
        if all(r["status"] == "query_reconciled" for r in results.values())
        else "partial",
        verified_hazard_coverage=None,
        development_capacity=None,
        site_suitability=None,
        attribution="© ŠGÚDŠ, ZBGIS/ÚGKK SR",
    )


def review(directory, snapshot=None, snapshot_sha256=None):
    result = review_spatial(directory, snapshot, snapshot_sha256)
    result["documentary"] = documentary((directory / "decision.pdf").read_bytes())
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--capture", type=Path)
    mode.add_argument("--spatial-only", action="store_true",
                      help="Replay a pinned spatial capture without the documentary decision")
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--snapshot-sha256")
    args = parser.parse_args()
    if args.capture:
        geom, _ = boundary((args.inputs / "city.gml").read_bytes())
        raw = json.dumps(capture(geom.bounds), sort_keys=True, ensure_ascii=False).encode()
        with args.capture.open("xb") as file:
            file.write(raw)
        print(digest(raw))
    else:
        if args.spatial_only and (not args.snapshot or not args.snapshot_sha256):
            parser.error("--spatial-only requires --snapshot and --snapshot-sha256")
        runner = review_spatial if args.spatial_only else review
        print(
            json.dumps(
                runner(args.inputs, args.snapshot, args.snapshot_sha256),
                sort_keys=True,
                ensure_ascii=False,
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
