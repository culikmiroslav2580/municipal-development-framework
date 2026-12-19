import pytest

from municipal_framework.sk import housing


def rows():
    result = []
    for code, name in [("", ""), *housing.PARTS.items()]:
        row = [""] * 36
        row[2:5] = ["Prievidza", "Handlová", name]
        row[29:31] = ["513997", code]
        row[32] = "časť obce" if code else "obec"
        for col in housing.FIELDS.values():
            row[col] = "1 000" if code else "3 000"
        result.append(row)
    return result


def test_separate_levels():
    data = rows()
    zsj = data[2].copy()
    zsj[32] = "základná sídelná jednotka"
    assert housing.summarize(data + [zsj])["513997"]["occupied_flats"] == 3000
    assert housing.count("0") == 0


@pytest.mark.parametrize("error", ["missing", "duplicate", "territory", "total", "blank", "level"])
def test_invalid_data(error):
    data = rows()
    if error == "missing":
        data.pop()
    elif error == "duplicate":
        data.append(data[1])
    else:
        col, value = {
            "territory": (29, "999999"),
            "total": (21, "0"),
            "blank": (26, ""),
            "level": (32, "other"),
        }[error]
        data[1][col] = value
    with pytest.raises(ValueError):
        housing.summarize(data)


def test_wrong_release():
    with pytest.raises(ValueError, match="edition"):
        housing.audit(b"changed")
