"""Regression checks for the evidence-driven static publication."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORTAL = ROOT / "portal"


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def test_pinned_extract_reproduces():
    extractor = module("portal_extract", ROOT / "tools/prepare_handlova_portal_data.py")
    pins = json.loads((PORTAL / "data/report-pins.json").read_text())
    actual = json.loads(json.dumps(extractor.derive(pins)))
    assert actual == json.loads((PORTAL / "data/evidence.json").read_text())


def test_complete_deterministic_build(tmp_path):
    builder = module("portal_build", PORTAL / "build.py")
    builder.build(tmp_path)
    expected = PORTAL / "public"
    files = {p.relative_to(tmp_path) for p in tmp_path.rglob("*") if p.is_file()}
    assert files == {p.relative_to(expected) for p in expected.rglob("*") if p.is_file()}
    for file in files:
        assert (expected / file).read_bytes() == (tmp_path / file).read_bytes()


def test_evidence_no_fabricated_missing_values():
    d = json.loads((PORTAL / "data/evidence.json").read_text())
    for key in ["capacity_available", "geology_counts", "verified_geology_coverage",
                "annual_construction", "age_projection", "legal_debt_assessment"]:
        assert d[key] is None
    assert d["projection"][-1] == [2040, 13467, 13285, 12837]
    assert d["labour"][-1] == [12, 727, 617, 428]
    checks = d["finance_checks"]
    assert checks["approved_reported_cents"] - checks["approved_sum_cents"] == -1461900
    assert checks["published_pct_tenths"] - checks["calculated_pct_tenths"] == 6
    assert d["draft"]["missing_block"] == "9-1-66"
    assert d["geology"]["spatial_layers_available"] == 4


def test_release_record_and_boundary():
    release = json.loads((PORTAL / "release.json").read_text())
    boundary = json.loads((PORTAL / "data/boundary.json").read_text())
    assert release["deployment_approval"] == "deployment_requested_by_user_2026-12-19"
    assert release["deployment"] == "production"
    assert release["production_url"] == "https://handlova-2040.vercel.app/"
    assert release["data_status"] == "PARTIAL"
    assert boundary["code"] == "513997"
    assert boundary["licence"] == "CC BY 4.0"
    assert boundary["path"].startswith("M") and boundary["path"].endswith("Z")
    assert boundary["simplification_m"] == 25


def test_html_structure_and_local_links():
    from html.parser import HTMLParser
    from urllib.parse import urlsplit

    class Scan(HTMLParser):
        def __init__(self):
            super().__init__()
            self.ids = []
            self.links = []
            self.tags = []

        def handle_starttag(self, tag, attrs):
            self.tags.append(tag)
            attrs = dict(attrs)
            if "id" in attrs:
                self.ids.append(attrs["id"])
            self.links.extend(attrs[k] for k in ("href", "src") if k in attrs)

    public = PORTAL / "public"
    pages = list(public.glob("*.html"))
    assert len(pages) == 12
    for page in pages:
        scan = Scan()
        scan.feed(page.read_text())
        assert len(scan.ids) == len(set(scan.ids)), page
        assert scan.tags.count("h1") == 1
        if page.stem not in ("metodika", "analytika", "vyhladavanie"):
            assert "table" in scan.tags
        for link in scan.links:
            parsed = urlsplit(link)
            if not parsed.scheme and parsed.path:
                assert (public / parsed.path).is_file(), link
            if not parsed.scheme and not parsed.path and parsed.fragment:
                assert parsed.fragment in scan.ids, link


def test_redesign_navigation_and_legacy_urls():
    builder = module("portal_ui", PORTAL / "build.py")
    assert len(builder.SECTIONS) == 5
    for key in builder.PAGES:
        html = builder.page(key)
        assert html.count("data-primary") == 5
        assert html.count('aria-current="page"') == 1
        assert html.count('class="nav-active"') == 1
    search = builder.page("vyhladavanie")
    assert search.count("data-primary") == 5
    assert search.count('aria-current="page"') == 1
    assert 'href="vyhladavanie.html" aria-current="page"' in search
    assert 'href="vyhladavanie.html"' in builder.page("index")
    assert 'href="kalkulacky.html#soza-impact"' in builder.page("legislativa")
    assert 'id="soza-impact"' in builder.page("kalkulacky")
    assert 'href="kalkulacky.html#ppo-impact"' in builder.page("legislativa")
    assert 'id="ppo-impact"' in builder.page("kalkulacky")
    assert 'id="radar-rss"' in builder.page("legislativa")
    assert 'id="zdroje"' in builder.page("metodika")
    assert 'id="overview-chart"' in builder.page("index")
    assert 'id="finance-chart"' in builder.page("index")



def test_resident_navigation_and_photo_rights():
    import hashlib
    from html.parser import HTMLParser
    from urllib.parse import urlsplit

    class Links(HTMLParser):
        def __init__(self):
            super().__init__()
            self.ids = set()
            self.shortcuts = []

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if "id" in attrs:
                self.ids.add(attrs["id"])
            if tag == "a" and attrs.get("class") == "resident-link":
                self.shortcuts.append(attrs["href"])

    builder = module("portal_resident", PORTAL / "build.py")
    index = builder.page("index")
    parsed = Links()
    parsed.feed(index)
    assert len(parsed.shortcuts) == 9
    for target in parsed.shortcuts:
        url = urlsplit(target)
        destination = Links()
        destination.feed(builder.page(Path(url.path).stem))
        if url.fragment:
            assert url.fragment in destination.ids
    assert 'id="co-vas-zaujima"' in index
    assert 'id="mesto-v-cislach"' in index
    assert "Nie je oficiálne stanovisko mesta." in index
    assert "archívna fotografia z roku 2010" in index
    assert "Branik P" in index and "CC BY-SA 3.0" in index
    assert 'id="ako-citat"' in builder.page("metodika")
    photo = PORTAL / "assets/handlova-view.webp"
    manifest = json.loads((PORTAL / "release.json").read_text())
    record = next(row for row in manifest["rights"] if row.get("attribution") == "Branik P")
    assert record["license"] == "CC-BY-SA-3.0"
    assert record["asset_sha256"] == hashlib.sha256(photo.read_bytes()).hexdigest()
    assert photo.read_bytes() == (PORTAL / "public/assets/handlova-view.webp").read_bytes()

def test_plan_localities_separate_draft_and_historical_capacity():
    d = json.loads((PORTAL / "data/evidence.json").read_text())
    historic = d["historical_localities"]
    assert [(r["block"], r["units"], r["people"]) for r in historic] == [
        ("3-2-1", 14, 54), ("5-2-5", 128, 514),
    ]
    assert sum(r["units"] for r in historic) == d["historical_units"] == 142
    assert sum(r["people"] for r in historic) == 568
    draft = d["draft"]
    ids = {r["block"] for r in draft["localities"]}
    assert ids == {"6-2-24"} | {f"9-1-{i}" for i in range(52, 68) if i != 60}
    assert len(draft["localities"]) == draft["blocks"] == len(ids) == 16
    assert [r["block"] for r in draft["localities"] if not r["design_table_entry"]] == ["9-1-66"]
    assert draft["adoption"] == "unverified"
    assert draft["available_units"] is draft["verified_zone_coverage"] is None
    assert d["capacity_available"] is None
    assert all(r["available_units"] is None for r in draft["localities"])
    rows = {r["block"]: r for r in draft["localities"]}
    assert rows["9-1-66"]["units_in_power_table"] is None
    assert rows["9-1-66"]["residents_in_water_table"] is None
    assert (rows["9-1-57"]["units_in_power_table"],
            rows["9-1-57"]["residents_in_water_table"]) == (27, 81)
    assert sum(r["units_in_power_table"] for r in rows.values()
               if r["design_table_entry"]) == 196
    assert sum(r["residents_in_water_table"] for r in rows.values()
               if r["design_table_entry"]) == 588
    assert draft["units_in_network_table"] * 3 == draft["residents"] == 588
    assert draft["units_in_network_table"] * 33 == draft["power_demand_kw_tenths"] == 6468
    html = (PORTAL / "public/uzemie.html").read_text()
    for block in ids:
        assert block in html
    assert "9-1-60" not in html
    assert "Aktuálny počet dostupných bytov zostáva neurčený" in html
    assert "Čo ešte treba overiť" in html


def test_plan_locality_review_is_pinned(tmp_path):
    from zipfile import ZipFile

    import pytest

    verify = module("verify_locality", ROOT / "tools/verify_handlova_localities.py")
    d = json.loads((PORTAL / "data/evidence.json").read_text())
    path = tmp_path / "source.zip"
    with ZipFile(path, "w") as archive:
        archive.writestr("not-the-source.pdf", b"unreviewed")
    with pytest.raises(ValueError, match="Missing or repeated source PDF"):
        verify.verify(path, d)
    pins = json.loads((ROOT / "src/municipal_framework/assets/sk-zad4.json").read_text())
    name = next(name for name in pins["members"] if "sprievodna" in name)
    with ZipFile(path, "w") as archive:
        archive.writestr(name, b"wrong bytes")
    with pytest.raises(ValueError, match="Source PDF changed"):
        verify.verify(path, d)


def test_geology_registry_overlap_is_not_hazard_or_capacity():
    d = json.loads((PORTAL / "data/evidence.json").read_text())
    layers = {row["id"]: row for row in d["geology"]["registry_screen"]}
    assert d["geology"]["registry_checked_on"] == "2026-12-29"
    assert [(r["envelope_records"], r["intersecting_records"]) for r in layers.values()] == [
        (4, 3), (0, 0), (103, 84), (353, 182),
    ]
    assert layers["mining_points"]["overlap_m2_cents"] is None
    assert layers["mining_lines"]["overlap_m2_cents"] is None
    assert layers["slope_10000"]["overlap_m2_cents"] == 1296223375
    assert layers["slope_general"]["overlap_m2_cents"] == 4180746731
    assert d["verified_geology_coverage"] is d["geology_counts"] is None
    assert d["capacity_available"] is None
    html = (PORTAL / "public/uzemie.html").read_text()
    assert "Priestorový výrez geologického registra" in html
    assert "Plochy dvoch mierok zosuvov sa nesčítavajú" in html
    assert "Nejde o výmeru nebezpečných ani nezastavateľných pozemkov" in html
