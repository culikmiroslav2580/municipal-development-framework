"""Load cadastral and registry vectors and calculate area intersections."""

import json
from pathlib import Path

import geopandas as gpd
import pandas as pd
import shapely
from pyproj import CRS

METRIC_CRS = CRS.from_epsg(5514)
WEB_CRS = CRS.from_epsg(4326)
HECTARE = 10_000
SLIVER_M2 = 1.0


def validate_layer(frame, name, crs, geometry_types, key=None, allow_empty=False):
    if frame.crs is None or not CRS(frame.crs).equals(crs):
        raise ValueError(f"{name}: expected {crs}, found {frame.crs}")
    if frame.empty and not allow_empty:
        raise ValueError(f"{name}: empty layer")
    geometry = frame.geometry
    if geometry.isna().any() or geometry.is_empty.any() or not geometry.is_valid.all():
        raise ValueError(f"{name}: missing, empty or invalid geometries")
    if not geometry.geom_type.isin(geometry_types).all():
        raise ValueError(f"{name}: unexpected geometry type")
    if key is not None and (frame[key].isna().any() or not frame[key].is_unique):
        raise ValueError(f"{name}: missing or duplicate key {key}")
    return frame


def shp_member(archive, directory, layer, columns):
    return gpd.read_file(
        f"/vsizip/{{{Path(archive).resolve()}}}/{directory}/{layer}.shp", columns=columns
    )


def polygon_layer(frame, name, key=None):
    return validate_layer(frame, name, METRIC_CRS, {"Polygon", "MultiPolygon"}, key)


def ruian_layers(path, code):
    boundary = polygon_layer(shp_member(path, code, "OBEC_P", ["KOD", "NAZEV"]), "OBEC_P", "KOD")
    if boundary["KOD"].tolist() != [code]:
        raise ValueError(f"RÚIAN municipality does not match source code {code}")
    cadastral = polygon_layer(
        shp_member(path, code, "KATUZE_P", ["KOD", "OBEC_KOD", "NAZEV"]), "KATUZE_P", "KOD"
    )
    settlements = polygon_layer(
        shp_member(path, code, "ZSJ_P", ["KOD", "NAZEV", "KATUZE_KOD", "OBEC_KOD"]),
        "ZSJ_P",
        "KOD",
    )
    points = {}
    for layer, columns in (
        ("CO_B", ["KOD", "NAZEV", "OBEC_KOD"]),
        ("ADRM_B", ["KOD", "COBCE_KOD", "OBEC_KOD"]),
        ("SO_B", ["KOD", "COBCE_KOD", "KNRUIAN_ID"]),
    ):
        points[layer] = validate_layer(
            shp_member(path, code, layer, columns),
            layer,
            METRIC_CRS,
            {"Point"},
            None if layer == "SO_B" else "KOD",
        )
    buildings = points["SO_B"]
    if buildings["KOD"].isna().any() or buildings.duplicated(["KOD", "KNRUIAN_ID"]).any():
        raise ValueError(f"RÚIAN building object and part identifiers conflict for {code}")
    for layer in (cadastral, settlements, points["CO_B"], points["ADRM_B"]):
        if not layer["OBEC_KOD"].eq(code).all():
            raise ValueError(f"RÚIAN layer contains records outside municipality {code}")
    for layer in (points["ADRM_B"], points["SO_B"]):
        observed_parts = set(layer["COBCE_KOD"].dropna()) - {""}
        if not observed_parts <= set(points["CO_B"]["KOD"]):
            raise ValueError(f"RÚIAN layer has unknown settlement part codes for {code}")
    return boundary.geometry.iat[0], cadastral, settlements, points


def parcel_layers(paths, districts, municipality_code):
    frames, audit = [], []
    for row in districts.itertuples():
        code = str(row.KOD)
        source_id = f"cadastre_{code}"
        path = paths[source_id]
        columns = ["ID_2", "KATUZE_KOD", "OBEC_KOD"]
        parcels = polygon_layer(shp_member(path, code, "PARCELY_KN_P", columns), source_id, "ID_2")
        if not (
            parcels["KATUZE_KOD"].eq(int(code)) & parcels["OBEC_KOD"].eq(int(municipality_code))
        ).all():
            raise ValueError(f"{source_id}: inconsistent municipality or cadastral membership")
        footprint = parcels.geometry.union_all()
        total_m2 = parcels.geometry.area.sum()
        audit.append(
            {
                "source_id": source_id,
                "records": len(parcels),
                "coverage_of_ruian_district_pct": 100
                * footprint.intersection(row.geometry).area
                / row.geometry.area,
                "outside_ruian_district_m2": footprint.difference(row.geometry).area,
                "overlapping_parcel_m2": max(0.0, total_m2 - footprint.area),
            }
        )
        frames.append(parcels)
    result = pd.concat(frames, ignore_index=True)
    polygon_layer(result, municipality_code + " parcels", "ID_2")
    return result, audit


def settlement_context(settlements, points):
    parts = points["CO_B"].set_index("KOD")["NAZEV"]
    joined = gpd.sjoin(
        points["ADRM_B"][["COBCE_KOD", "geometry"]],
        settlements[["KOD", "KATUZE_KOD", "geometry"]],
        predicate="within",
    )
    joined = joined[joined["COBCE_KOD"].isin(parts.index)]
    by_zsj = joined.groupby("KOD")["COBCE_KOD"].agg(set)
    by_district = joined.groupby("KATUZE_KOD")["COBCE_KOD"].agg(set)
    result = settlements.copy()
    result["part_codes"] = [
        sorted(by_zsj.get(row.KOD, by_district.get(row.KATUZE_KOD, set())))
        for row in result.itertuples()
    ]
    result["part_basis"] = [
        "address_points_in_zsj"
        if row.KOD in by_zsj
        else "address_points_in_same_cadastre"
        if row.KATUZE_KOD in by_district
        else "unavailable"
        for row in result.itertuples()
    ]
    return result, parts


def area_hits(areas, layer, threshold_m2=SLIVER_M2):
    """Return pairs with positive intersection above the reporting threshold."""
    if areas.crs != METRIC_CRS or layer.crs != METRIC_CRS:
        raise ValueError("Area intersections require EPSG:5514")
    if not areas.index.is_unique or not layer.index.is_unique:
        raise ValueError("Area and layer indices must be unique")
    index = gpd.sjoin(areas[["geometry"]], layer[["geometry"]], predicate="intersects")
    left = areas.geometry.loc[index.index].array
    right = layer.geometry.loc[index["index_right"]].array
    overlap = shapely.intersection(left, right)
    area = shapely.area(overlap)
    index["overlap_m2"] = area
    return index.loc[index["overlap_m2"] > threshold_m2, ["index_right", "overlap_m2"]]


def spatial_context(areas, cadastral, settlements, parts, parcels):
    """Attach the spatial context while retaining nullable or ambiguous matches."""
    areas = areas.copy()
    c_hits = area_hits(areas, cadastral)
    z_hits = area_hits(areas, settlements)
    p_hits = area_hits(areas, parcels)
    areas["cadastral_codes"] = grouped_labels(areas, c_hits, cadastral, "KOD")
    areas["settlement_units"] = grouped_labels(areas, z_hits, settlements, "NAZEV")
    areas["settlement_unit_codes"] = grouped_labels(areas, z_hits, settlements, "KOD")
    areas["settlement_part_codes"] = grouped_labels(areas, z_hits, settlements, "part_codes")
    areas["settlement_part_basis"] = grouped_labels(areas, z_hits, settlements, "part_basis")
    areas["settlement_parts"] = [
        ";".join(parts.loc[codes.split(";")]) if pd.notna(codes) else None
        for codes in areas["settlement_part_codes"]
    ]
    by_area = {idx: group for idx, group in p_hits.groupby(level=0)}
    counts, coverage, largest = [], [], []
    for idx, shape in areas.geometry.items():
        matches = by_area.get(idx)
        if matches is None:
            counts.append(None)
            coverage.append(None)
            largest.append(None)
            continue
        union = parcels.geometry.loc[matches["index_right"]].union_all()
        counts.append(len(matches))
        coverage.append(100 * shape.intersection(union).area / shape.area)
        largest.append(100 * matches["overlap_m2"].max() / shape.area)
    areas["parcel_count"] = pd.array(counts, dtype="Int64")
    areas["parcel_coverage_pct"] = coverage
    areas["largest_parcel_share_pct"] = largest
    return areas


def grouped_labels(areas, hits, layer, field):
    values = {}
    for idx, group in hits.groupby(level=0):
        cells = layer.loc[group["index_right"], field]
        labels = {item for cell in cells for item in (cell if isinstance(cell, list) else [cell])}
        values[idx] = ";".join(sorted(map(str, labels))) if labels else None
    return [values.get(idx) for idx in areas.index]


def flood_geojson(path, layer_name):
    payload = json.loads(path.read_bytes())
    if payload.get("type") != "FeatureCollection" or "features" not in payload:
        raise ValueError(f"{layer_name}: expected a GeoJSON FeatureCollection")
    if payload.get("exceededTransferLimit") or (payload.get("properties") or {}).get(
        "exceededTransferLimit"
    ):
        raise ValueError(f"{layer_name}: truncated flood response")
    frame = gpd.GeoDataFrame.from_features(payload["features"], crs=WEB_CRS)
    return validate_layer(frame, layer_name, WEB_CRS, {"Polygon", "MultiPolygon"}, "OBJECTID")


def flood_overlay(areas, layers, unavailable=(), mask=None):
    """Intersect mapped extents and leave areas beyond optional mapped coverage null."""
    polygon_layer(areas, "Flood reference areas")
    result = areas.copy()
    has_coverage = result.geometry.intersection(mask).area.gt(0) if mask is not None else None
    for name in sorted(set(layers) | set(unavailable)):
        if name in unavailable:
            result[f"{name}_ha"] = pd.Series(pd.NA, index=result.index, dtype="Float64")
            result[f"{name}_pct"] = pd.Series(pd.NA, index=result.index, dtype="Float64")
            result[f"{name}_status"] = "unavailable_for_screening"
            continue
        polygons = polygon_layer(layers[name], name)
        overlap_m2 = result.geometry.intersection(polygons.geometry.union_all()).area
        if has_coverage is not None:
            overlap_m2 = overlap_m2.where(has_coverage)
        result[f"{name}_ha"] = overlap_m2 / HECTARE
        result[f"{name}_pct"] = 100 * overlap_m2 / result.geometry.area
        result[f"{name}_status"] = [
            "unmapped_hazard_area"
            if pd.isna(area)
            else "overlap_in_published_extent"
            if area > 0
            else "no_overlap_in_published_extent"
            for area in overlap_m2
        ]
    return result
