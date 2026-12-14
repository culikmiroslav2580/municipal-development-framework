"""Read POVIS2 modelled inundation and threat from verified source objects."""

import json

import geopandas as gpd
import shapely

from municipal_framework.spatial_layers import METRIC_CRS, WEB_CRS, polygon_layer, validate_layer

MODEL_CLASSES = ("povis_q5", "povis_q20", "povis_q100", "povis_q500")
HAZARD_CLASSES = {"high": 4, "medium": 3, "low": 2, "residual": 1}
MODEL_BBOX = (16.78, 49.55, 17.22, 49.87)
HAZARD_BBOX = (16.96, 49.64, 17.15, 49.74)
CURRENT_CYCLE = "34d1620a-f3cb-4a28-8d45-f19be80af94f"
POLYGON_TYPES = {"Polygon", "MultiPolygon"}


def _features(path, name, allow_pagination=False):
    payload = json.loads(path.read_bytes())
    if payload.get("type") != "FeatureCollection" or not payload.get("features"):
        raise ValueError(f"{name}: expected a nonempty GeoJSON FeatureCollection")
    transfer_limit = payload.get("exceededTransferLimit") or (payload.get("properties") or {}).get(
        "exceededTransferLimit"
    )
    if transfer_limit and not allow_pagination:
        raise ValueError(f"{name}: truncated response")
    return payload["features"]


def _metric_frame(features, name, bbox):
    frame = gpd.GeoDataFrame.from_features(features, crs=WEB_CRS)
    if not frame["mapovaci_obdobi_id"].eq(CURRENT_CYCLE).all():
        raise ValueError(f"{name}: unexpected modelling cycle")
    if frame.geometry.isna().any() or frame.geometry.is_empty.any():
        raise ValueError(f"{name}: missing or empty geometry")
    frame = frame.to_crs(METRIC_CRS)
    frame.attrs["query_bbox_wgs84"] = bbox
    return frame


def _repair_polygon(geometry):
    repaired = shapely.make_valid(geometry)
    parts = [part for part in shapely.get_parts(repaired) if part.geom_type in POLYGON_TYPES]
    return shapely.union_all(parts)


def _polygon_frame(features, name, bbox):
    frame = _metric_frame(features, name, bbox)
    if not frame.geometry.geom_type.isin(POLYGON_TYPES).all():
        raise ValueError(f"{name}: expected polygon geometries")
    invalid = ~frame.geometry.is_valid
    repaired = frame.loc[invalid, "objectid"].tolist()
    if repaired:
        frame.loc[invalid, "geometry"] = frame.geometry[invalid].map(_repair_polygon)
    polygon_layer(frame, name, "objectid")
    return frame, {
        "feature_count": len(frame),
        "repaired_objectids": repaired,
        "query_bbox_wgs84": bbox,
    }


def load_povis_models(paths):
    """Return polygon layers, their reach lines and topology observations."""
    reaches = _metric_frame(
        _features(paths["povis_reaches"], "povis_reaches"), "povis_reaches", MODEL_BBOX
    )
    validate_layer(
        reaches, "povis_reaches", METRIC_CRS, {"LineString", "MultiLineString"}, "usek_id"
    )
    layers, audit = {}, {}
    for name in MODEL_CLASSES:
        layer, details = _polygon_frame(_features(paths[name], name), name, MODEL_BBOX)
        if not layer["usek_id"].isin(reaches["usek_id"]).all():
            raise ValueError(f"{name}: model polygons without a matching reach")
        layers[name] = layer
        audit[name] = details
    return layers, reaches, audit


def load_povis_hazard(paths):
    """Return ordinal threat polygons after reconciling every paginated response."""
    layers, audit = {}, {}
    for label, category in HAZARD_CLASSES.items():
        name = f"hazard_{label}"
        ids = json.loads(paths[f"{name}_ids"].read_bytes()).get("objectIds")
        if not ids or len(ids) != len(set(ids)):
            raise ValueError(f"{name}: missing or duplicate source object IDs")
        features = [
            feature
            for key, path in paths.items()
            if key.startswith(f"{name}_") and key.removeprefix(f"{name}_").isdigit()
            for feature in _features(path, key, allow_pagination=True)
        ]
        if sorted(feature["properties"]["objectid"] for feature in features) != sorted(ids):
            raise ValueError(f"{name}: polygons differ from the source object ID response")
        layer, details = _polygon_frame(features, name, HAZARD_BBOX)
        if not layer["kat_ohr"].eq(category).all():
            raise ValueError(f"{name}: unexpected hazard category")
        layers[name] = layer
        audit[name] = details
    return layers, audit
