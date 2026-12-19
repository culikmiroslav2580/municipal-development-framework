import copy

import pytest

from municipal_framework.cli import main
from municipal_framework.sk import capacity as c
from municipal_framework.sk import capacity_space as space


def test_historical_bounds():
    r = c.historical()
    assert r["planned_units"] == 142 and r["planned_people"] == 568
    assert r["residential_m2"] == 149800
    assert r["gross_floor_m2"] == 122240
    assert r["illustrative_floor_m2"] == 73344
    assert all(x["remaining_units"] is None for x in r["zones"])


def test_demand_non_comparable():
    data = dict(
        municipality="513997",
        contract="sk-housing/v1",
        illustrative_demand=[dict(year=2040) for _ in range(9)],
    )
    assert c.compare(data)["gap"] is None
    with pytest.raises(ValueError):
        c.compare(dict(data, municipality="other"))
    with pytest.raises(ValueError):
        c.compare(dict(data, illustrative_demand=[]))


def test_cli_fail_closed(tmp_path):
    args = ["audit-capacity-sk", "--inputs", str(tmp_path), "--out", str(tmp_path / "out")]
    assert main(args) == 7
    (tmp_path / "a3.pdf").write_bytes(b"bad")
    assert main(args) == 6
    assert not (tmp_path / "out").exists()


@pytest.fixture
def spec():
    sh = pytest.importorskip("shapely")

    def box(*a):
        return sh.box(*a).__geo_interface__

    layers = {
        k: dict(
            status="reviewed",
            source="fixture",
            selector="fixture",
            coverage=box(0, 0, 20, 10),
            excluded=[],
        )
        for k in c.CONSTRAINTS
    }
    layers["flood"]["excluded"] = [box(0, 0, 4, 10), box(2, 0, 5, 10)]
    return dict(
        crs="EPSG:5514",
        municipality="513997",
        source="fixture",
        edition="fixture",
        selector="fixture",
        zones=[dict(id="A", geometry=box(0, 0, 10, 10)), dict(id="B", geometry=box(10, 0, 20, 10))],
        buildings=[
            dict(id="1", geometry=box(8, 0, 11, 2)),
            dict(id="2", geometry=box(9, 3, 11, 5)),
        ],
        layers=layers,
    )


def test_unique_allocation_union(spec):
    result = space.calculate(spec)
    assert result["complete_coverage"]
    assert result["building_assignment"] == {"1": "A", "2": None}
    assert result["zones"][0]["net_lower_m2"] == 44
    assert result["zones"][1]["net_upper_m2"] == 96


def test_unknown_is_not_free(spec):
    spec["layers"]["soil"] = dict(status="unavailable")
    r = space.calculate(spec)
    assert not r["complete_coverage"]
    assert r["zones"][0]["net_lower_m2"] == 0
    assert r["zones"][0]["net_upper_m2"] == 44


@pytest.mark.parametrize("kind", ["overlap", "duplicate", "missing", "crs", "outside"])
def test_invalid_geometry_inputs(spec, kind):
    s = copy.deepcopy(spec)
    if kind == "overlap":
        s["zones"].append(dict(id="C", geometry=s["zones"][0]["geometry"]))
    elif kind == "duplicate":
        s["buildings"].append(s["buildings"][0])
    elif kind == "missing":
        del s["layers"]["soil"]
    elif kind == "crs":
        s["crs"] = "EPSG:4326"
    else:
        s["layers"]["soil"]["excluded"] = [
            pytest.importorskip("shapely").box(-1, -1, 1, 1).__geo_interface__
        ]
    with pytest.raises(ValueError):
        space.calculate(s)
