import json

import pytest

from municipal_framework.sk import mining


def packet(url, data):
    raw = json.dumps(data).encode()
    return dict(url=url, sha256=mining.digest(raw), body=raw.decode())


@pytest.fixture
def municipality():
    pytest.importorskip("geopandas")
    import geopandas as gpd
    from shapely.geometry import Polygon

    poly = Polygon([(18.70, 48.70), (18.80, 48.70), (18.70, 48.80)])
    return gpd.GeoSeries([poly], crs=4326).to_crs(5514).iloc[0]


def feature(i, kind, coords):
    return {
        "type": "Feature",
        "properties": {"objectid": i},
        "geometry": {"type": kind, "coordinates": coords},
    }


def snapshot(layer, bounds, features, ids=None):
    if ids is None:
        ids = [f["properties"]["objectid"] for f in features]
    inv = packet(
        mining.query_urls(layer, bounds), {"objectIdFieldName": "objectid", "objectIds": ids}
    )
    return {
        "before": inv,
        "after": inv.copy(),
        "batches": [
            packet(
                mining.query_urls(layer, bounds, sorted(ids)),
                {"type": "FeatureCollection", "features": features},
            )
        ]
        if ids
        else [],
    }


def test_documentary_selectors():
    text = (
        "63270/2024 zo dňa 24.09.2024 Handlová – hnedé uhlie (27) "
        "Handlová – hnedé uhlie (26) evidované staré banské diela "
        "Názov EZ: PD (004) C sanovaná/rekultivovaná lokalita "
        "Názov EZ: PD (005) C sanovaná/rekultivovaná lokalita "
        "aktívnych, potenciálnych a stabilizovaných zosuvov "
        "nízkeho až stredného radónového rizika evidované skládky odpadov"
    )
    page2 = "inžinierskogeologickým prieskumom stredného radónového rizika"
    doc = mining.documentary_text(page2, text)
    assert doc["coal_deposit_ids"] == ["26", "27"]
    assert doc["remediated_burden_ids_as_reported"] == ["PD (004)", "PD (005)"]
    assert doc["current_legal_or_site_suitability"] is None
    with pytest.raises(ValueError):
        mining.documentary_text(page2, text.replace("(27)", "(28)"))
    with pytest.raises(ValueError):
        mining.documentary(b"changed")


def test_points_envelope_not_municipality(municipality):
    features = [feature(1, "Point", [18.72, 48.72]), feature(2, "Point", [18.78, 48.78])]
    capture = snapshot("mining_points", municipality.bounds, features)
    result = mining.screen("mining_points", municipality, capture)
    assert result["envelope_records"] == 2
    assert result["intersecting_records"] == 1
    assert result["mapped_overlap_m2"] is None


def test_polygon_overlap_no_double_count(municipality):
    coords = [[[18.71, 48.71], [18.73, 48.71], [18.73, 48.73], [18.71, 48.73], [18.71, 48.71]]]
    a = feature(1, "Polygon", coords)
    b = feature(2, "Polygon", coords)
    layer = "slope_general"
    single = mining.screen(layer, municipality, snapshot(layer, municipality.bounds, [a]))
    both = mining.screen(layer, municipality, snapshot(layer, municipality.bounds, [a, b]))
    assert both["intersecting_records"] == 2
    assert both["mapped_overlap_m2"] == single["mapped_overlap_m2"] > 0


def test_null_distinct_from_verified_empty(municipality):
    missing = mining.screen("mining_points", municipality, None)
    empty = mining.screen(
        "mining_points", municipality, snapshot("mining_points", municipality.bounds, [])
    )
    assert missing["intersecting_records"] is None
    assert empty["intersecting_records"] == 0
    assert empty["status"] == "query_reconciled"


@pytest.mark.parametrize(
    "kind",
    [
        "duplicate",
        "absent",
        "bad_geometry",
        "invalid_coords",
        "wrong_crs",
        "truncated",
        "changed_ids",
        "changed_url",
        "tampered",
        "outside",
    ],
)
def test_reject_incomplete_or_wrong_snapshots(municipality, kind):
    layer = "mining_points"
    bounds = municipality.bounds
    a = feature(1, "Point", [18.72, 48.72])
    cap = snapshot(layer, bounds, [a])
    if kind == "duplicate":
        cap = snapshot(layer, bounds, [a, a], [1])
    elif kind == "absent":
        cap = snapshot(layer, bounds, [a], [1, 2])
    elif kind == "bad_geometry":
        cap = snapshot(layer, bounds, [feature(1, "LineString", [[18.72, 48.72], [18.73, 48.73]])])
    elif kind == "invalid_coords":
        cap = snapshot(layer, bounds, [feature(1, "Point", [48.72, 18.72])])
    elif kind == "outside":
        cap = snapshot(layer, bounds, [feature(1, "Point", [19.5, 48.5])])
    elif kind == "changed_ids":
        cap["after"] = packet(
            mining.query_urls(layer, bounds), {"objectIdFieldName": "objectid", "objectIds": [2]}
        )
    elif kind == "changed_url":
        cap["before"]["url"] += "&other=1"
    elif kind == "tampered":
        cap["batches"][0]["body"] += " "
    else:
        body = json.loads(cap["batches"][0]["body"])
        if kind == "wrong_crs":
            body["crs"] = {"properties": {"name": "EPSG:5514"}}
        else:
            body["exceededTransferLimit"] = True
        cap["batches"][0] = packet(mining.query_urls(layer, bounds, [1]), body)
    with pytest.raises(ValueError):
        mining.screen(layer, municipality, cap)


def test_manifest_pin(tmp_path):
    p = tmp_path / "capture.json"
    raw = json.dumps(dict.fromkeys(mining.LAYERS)).encode()
    p.write_bytes(raw)
    assert mining.snapshot_data(p, mining.digest(raw)) == dict.fromkeys(mining.LAYERS)
    with pytest.raises(ValueError, match="Changed capture"):
        mining.snapshot_data(p, "wrong")


def test_fetch_failure_kept_unavailable(monkeypatch, municipality):
    def fail(url):
        raise OSError("503")

    monkeypatch.setattr(mining, "fetch", fail)
    assert mining.capture(municipality.bounds) == dict.fromkeys(mining.LAYERS)


def test_capture_batches_and_stability(monkeypatch, municipality):
    layer = "mining_points"
    bounds = municipality.bounds
    ids = list(range(201))
    inv_url = mining.query_urls(layer, bounds)
    expected = [
        inv_url,
        mining.query_urls(layer, bounds, ids[:200]),
        mining.query_urls(layer, bounds, ids[200:]),
        inv_url,
    ]
    seen = []

    def fetch(url):
        seen.append(url)
        if url == inv_url:
            return packet(url, {"objectIdFieldName": "objectid", "objectIds": ids})
        group = ids[:200] if "objectIds=0%2C" in url else ids[200:]
        return packet(
            url,
            {
                "type": "FeatureCollection",
                "features": [feature(i, "Point", [18.72, 48.72]) for i in group],
            },
        )

    monkeypatch.setattr(mining, "fetch", fetch)
    capture = mining.capture_layer(layer, bounds)
    assert seen == expected
    assert mining.screen(layer, municipality, capture)["intersecting_records"] == 201
    capture["batches"].pop()
    with pytest.raises(ValueError, match="Missing response"):
        mining.screen(layer, municipality, capture)


def test_current_slope_service_uses_deformation_polygons(municipality):
    bounds = municipality.bounds
    assert "/zosuvy_vect/MapServer/2/query?" in mining.query_urls("slope_10000", bounds)
    assert "/zosuvy_vect/MapServer/3/query?" in mining.query_urls("slope_general", bounds)


def test_null_inventory_requires_two_zero_counts(monkeypatch, municipality):
    layer = "mining_lines"
    bounds = municipality.bounds
    inv_url = mining.query_urls(layer, bounds)
    count_url = mining.query_urls(layer, bounds, count=True)
    observed = []

    def fetch(url):
        observed.append(url)
        if url == inv_url:
            return packet(url, {"objectIdFieldName": "OBJECTID", "objectIds": None})
        assert url == count_url
        return packet(url, {"count": 0})

    monkeypatch.setattr(mining, "fetch", fetch)
    capture = mining.capture_layer(layer, bounds)
    assert observed == [inv_url, count_url, inv_url, count_url]
    assert mining.screen(layer, municipality, capture)["intersecting_records"] == 0
    capture.pop("after_count")
    with pytest.raises(ValueError, match="without zero-count evidence"):
        mining.screen(layer, municipality, capture)


@pytest.mark.parametrize("bad_count", [None, 1, False, "0"])
def test_null_inventory_rejects_invalid_count(municipality, bad_count):
    layer = "mining_lines"
    bounds = municipality.bounds
    inv_url = mining.query_urls(layer, bounds)
    count_url = mining.query_urls(layer, bounds, count=True)
    inv = packet(inv_url, {"objectIdFieldName": "OBJECTID", "objectIds": None})
    count = packet(count_url, {"count": bad_count})
    with pytest.raises(ValueError, match="not corroborated"):
        mining.ids_from(inv, inv_url, count_record=count, count_url=count_url)


def test_null_inventory_does_not_accept_missing_or_wrong_url(municipality):
    layer = "mining_lines"
    bounds = municipality.bounds
    inv_url = mining.query_urls(layer, bounds)
    count_url = mining.query_urls(layer, bounds, count=True)
    count = packet(count_url, {"count": 0})
    invalid = packet(inv_url, {"objectIdFieldName": "OBJECTID"})
    with pytest.raises(ValueError, match="Missing"):
        mining.ids_from(invalid, inv_url, count_record=count, count_url=count_url)
    explicit = packet(inv_url, {"objectIdFieldName": "OBJECTID", "objectIds": None})
    with pytest.raises(ValueError, match="checksum mismatch"):
        mining.ids_from(explicit, inv_url, count_record=count, count_url=inv_url)


def test_spatial_review_has_no_documentary_claim(monkeypatch, municipality, tmp_path):
    (tmp_path / "city.gml").write_bytes(b"fixture")
    monkeypatch.setattr(mining, "boundary", lambda _: (
        municipality, {"content_sha256": "fixture"},
    ))
    result = mining.review_spatial(tmp_path)
    assert result["method"] == "mining-sk/1.1.0"
    assert result["status"] == "partial"
    assert result["spatial_query_status"] == "partial"
    assert "documentary" not in result
    assert result["site_suitability"] is None
    assert result["verified_hazard_coverage"] is None
    assert result["development_capacity"] is None
