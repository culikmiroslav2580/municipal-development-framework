from io import BytesIO
from zipfile import ZipFile

import pytest

from municipal_framework.sk import plan_review as plan


def test_proposal_is_not_a_continuous_range():
    ids = ["6-2-24"] + [f"9-1-{i}" for i in range(52, 68) if i != 60]
    text = "\n".join(f"FPB {i} IBV" for i in ids)
    assert plan.proposed(text) == ids
    for bad in (text + " FPB 9-1-60 IBV", text + " FPB 6-2-24 IBV", text[10:]):
        with pytest.raises(ValueError):
            plan.proposed(bad)


def test_pinned_archive():
    with ZipFile(BytesIO(), "w") as archive:
        archive.writestr("a", b"data")
        assert list(plan.checked(archive, {"a": plan.digest(b"data")})) == [("a", b"data")]
        for pins in ({"b": "bad"}, {"a": "invalid"}):
            with pytest.raises(ValueError):
                list(plan.checked(archive, pins))


def test_main_frame_only():
    pytest.importorskip("shapely")
    frame = {
        "/BBox": [0, 0, 10, 10],
        "/Measure": {"/Subtype": "/GEO", "/GPTS": [48.7, 18.7, 48.8, 18.7, 48.8, 18.8, 48.7, 18.8]},
    }
    page = {"/VP": [{"/BBox": [0, 0, 1, 1]}, frame]}
    assert plan.footprint(page).area == pytest.approx(0.01)
    frame["/Measure"]["/GPTS"].reverse()
    with pytest.raises(ValueError):
        plan.footprint(page)


def test_revised_boundary(tmp_path):
    pytest.importorskip("geopandas")
    file = tmp_path / "city"
    file.write_bytes(b"bad")
    with pytest.raises(ValueError, match="boundary"):
        plan.review(None, file)


def test_design_inputs_preserve_gaps():
    blocks = ["9-1-65", "9-1-66"]
    water = "9-1-65 15 \n 2,69"
    power = "9-1-65 Bývanie -IBV 5 b x 11 kW"
    result = plan.network_inputs(blocks, water, power)
    assert result["power_units_p23"] == {"9-1-65": 5, "9-1-66": None}
    assert result["listed_water_residents"] == 15
    assert result["listed_power_units"] == 5
    assert result["missing_power"] == result["missing_water"] == ["9-1-66"]
    for bad in ("", power + "\n" + power, power.replace("65", "60")):
        with pytest.raises(ValueError):
            plan.network_inputs(blocks, water, bad)
