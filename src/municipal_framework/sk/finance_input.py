"""Reviewed Handlová editions only. A revised layout needs a new map."""

import re
from functools import lru_cache
from importlib.resources import files
from io import BytesIO
from zipfile import ZipFile

from pypdf import PdfReader

from .population_input import json_bytes
from .sources import sha

TERRITORY = "SK/municipality/513997"
ICO = "00318094"
MAP = "handlova-2021-25/v1"
PHASES = ("approved", "amended", "actual")
LEGAL = {"law564", "lawMay", "law668", "debtLaw"}
AMOUNT = re.compile(r"(?<!\d)-?\s*\d{1,3}(?: \d{3})*,\d{2}(?!\d)")


def inventory():
    return json_bytes(
        files("municipal_framework").joinpath("assets/sk-finance-v1.json").read_bytes()
    )


def checked(raw, expected):
    if sha(raw) != expected:
        raise ValueError(f"Unexpected revision, expected SHA-256 {expected}")
    return raw


def verify_identity(city, entity, statement, code):
    if (
        code != "513997"
        or "<li>IČO: 00318094," not in city
        or "Mesto Handlová" not in city
        or entity["ico"] != ICO
        or entity["sidlo"] != "SK0227513997"
        or entity["pravnaForma"] != "801"
        or entity["nazovUJ"] != "Mesto Handlová"
        or entity["id"] != 30508
        or statement["idUJ"] != entity["id"]
        or statement["id"] not in entity["idUctovnychZavierok"]
        or statement["konsolidovana"] is not True
        or statement["obdobieOd"] != "2025-01"
        or statement["obdobieDo"] != "2025-12"
        or statement["datumZostaveniaK"] != "2025-12-31"
    ):
        raise ValueError("Incompatible municipality, entity or consolidated statement")


def load(folder, code):
    sources = inventory()
    data = {}
    for name, spec in sources.items():
        path = folder / name
        if name in LEGAL and not path.exists():
            spec["status"] = "unavailable"
            continue
        raw = checked(path.read_bytes(), spec["sha256"])
        if "member" in spec:
            with ZipFile(BytesIO(raw), metadata_encoding="cp852") as archive:
                raw = checked(archive.read(spec["member"]), spec["member_sha256"])
        data[name] = raw
        spec["status"] = "verified"
    verify_identity(
        data["contacts"].decode(),
        json_bytes(data["entity.json"]),
        json_bytes(data["statement"]),
        code,
    )
    return sources, data


def cents(token):
    if token is None:
        return None
    if not AMOUNT.fullmatch(token):
        raise ValueError("Expected grouped EUR with two decimals")
    return int(token.replace(" ", "").replace(",", ""))


# PDF page 3. In 2022–24 current columns include RO. Memo rows are not additive.
BASE = (
    "income",
    "current_in",
    "capital_in",
    "fo_in",
    "ro_in",
    "expense",
    "current_out",
    "capital_out",
    "fo_out",
    "ro_out",
    "balance",
)
ROWS = {
    2021: dict(zip(BASE, (24, 26, 27, 28, 29, 31, 33, 34, 35, 36, 39), strict=True)),
    2022: dict(zip(BASE, (22, 23, 24, 25, 26, 29, 30, 31, 32, 33, 36), strict=True)),
    2023: dict(zip(BASE, (22, 23, 24, 25, 26, 28, 29, 30, 31, 32, 34), strict=True)),
    2024: dict(zip(BASE, (27, 28, 29, 30, 31, 33, 34, 35, 36, 37, 39), strict=True)),
    2025: dict(
        zip(BASE, (26, 27, 28, 29, 30, 33, 34, 35, 36, 37, 40), strict=True),
        ro_capital_in=32,
        ro_capital_out=39,
    ),
}
# physical = printed page, normalized nonempty line, one-based monetary field
DETAIL = {
    "tax": (4, 17, 3),
    "dpfo": (4, 20, 1),
    "property_tax": (4, 23, 2),
    "waste_fee": (5, 12, 1),
    "current_grants": (6, 17, 3),
    "capital_grants": (8, 29, 2),
    "current_income": (15, 10, 1),
    "current_expense": (15, 13, 1),
    "current_balance": (15, 16, 1),
    "capital_income": (15, 17, 1),
    "capital_expense": (15, 20, 1),
    "capital_balance": (15, 23, 1),
    "nonfinancial": (15, 24, 1),
    "deposit_in": (15, 28, 1),
    "deposit_out": (15, 30, 1),
    "net_fo": (15, 31, 1),
    "net_income": (15, 32, 1),
    "net_expense": (15, 33, 1),
    "net_balance": (15, 34, 1),
    "excluded": (15, 35, 1),
    "adjusted_balance": (15, 36, 1),
    "reserve": (17, 13, 1),
    "bank_loans_and_aid": (19, 34, 2),
    "liabilities": (20, 14, 1),
    "reported_debt": (21, 30, 1),
    "principal": (22, 12, 1),
    "interest": (22, 18, 1),
    "service": (22, 19, 1),
    "early_adjustment": (22, 20, 1),
    "reported_service": (22, 21, 1),
}
RO_DETAIL = {f"ro_item_{i}": 33 + i for i in range(1, 7)}
# Prior-year base and signed adjustments as reported in the following year's account.
DEBT_BASE = {
    "previous_current": 6,
    "less_subsidies": 10,
    "less_eu": 11,
    "less_foreign": 12,
    "less_replant": 14,
    "less_development": 15,
    "less_waste": 16,
    "less_tuition": 17,
    "less_food": 18,
    "less_rent": 19,
    "less_gifts": 20,
    "service_base": 21,
}
STOCKS = {"reserve", "bank_loans_and_aid", "liabilities", "reported_debt"}
CODES = {
    "principal": "820",
    "interest": "650",
    "deposit_in": "456002",
    "deposit_out": "819002",
    "road_interest": "650",
    "road_principal": "820",
}


def classification(year, key):
    scope = "city+RO"
    if key.startswith("ro_"):
        scope = "RO" if year in (2021, 2025) else "RO_memo"
    elif (
        year in (2021, 2025)
        and key in {"current_in", "current_out", "capital_in", "capital_out", "fo_in", "fo_out"}
    ) or key in {
        "tax",
        "dpfo",
        "property_tax",
        "waste_fee",
        "current_grants",
        "capital_grants",
        "deposit_in",
        "deposit_out",
        *STOCKS,
        "principal",
        "interest",
        "service",
        "early_adjustment",
        "reported_service",
    }:
        scope = "city"
    elif key.startswith("road"):
        scope = "program_7.2"
    elif key in {"mf_dpfo", "mf_base"}:
        scope = "MF_including_2024_settlement"
    return dict(
        map_version=MAP,
        scope=scope,
        basis="accrual"
        if key in {"bank_loans_and_aid", "liabilities"}
        else "stock"
        if key in STOCKS
        else "cash",
        economic=CODES.get(key),
        functional="01.7.0" if key in {"road_interest", "road_principal"} else None,
    )


def extract(sources, data):
    @lru_cache
    def pdf(name):
        return PdfReader(BytesIO(data[name]))

    @lru_cache
    def page(name, number):
        text = pdf(name).pages[number - 1].extract_text(extraction_mode="layout")
        return list(filter(None, (" ".join(line.split()) for line in text.splitlines())))

    cells = []

    def add(key, p, line, col, phase="actual", year=2025, name="2025.pdf"):
        row = page(name, p)[line - 1]
        if key in {"mf_dpfo", "mf_base"}:
            match = re.fullmatch(
                r"513997 Handlová [\d ]+,\d [\d ]+,\d (\d{1,3} \d{3}) (\d{1,3} \d{3} \d{3})", row
            )
            if not match:
                raise ValueError("Unexpected MF row")
            token = match[2]
            amount = int(token.replace(" ", "")) * 100
        else:
            if key == "principal":
                row = row.split("Kategória 820 ", 1)[1]
            if key == "road_crosscheck":
                row = row.split("komunikácií ", 1)[1].split(" ", 4)[4]
                col_index = 0
            else:
                col_index = col - 1
            token = AMOUNT.findall(row)[col_index].strip()
            amount = cents(token)
        cells.append(
            dict(
                id=f"{year}.{phase}.{key}",
                key=key,
                ico=ICO,
                territory=TERRITORY,
                year=year,
                period_end=f"{year}-12-31",
                phase=phase,
                consolidated=False,
                unit="EUR",
                scale=1,
                **classification(year, key),
                original=token,
                precision="1" if key in {"mf_dpfo", "mf_base"} else "0.01",
                cents=amount,
                status="observed",
                source=name,
                sha256=sources[name]["sha256"],
                edition=sources[name]["edition"],
                selector=dict(page=p, printed=p, line=line, column=col),
            )
        )

    for year, rows in ROWS.items():
        name = f"{year}.zip" if year in (2023, 2024) else f"{year}.pdf"
        if page(name, 1)[:2] != ["Záverečný účet mesta Handlová", f"za rok {year}"]:
            raise ValueError("Wrong financial period")
        for key, line in rows.items():
            for col, phase in enumerate(PHASES, 1):
                add(key, 3, line, col, phase, year, name)
    rates = {}
    for key, line in {"ro_in": ROWS[2025]["ro_in"], **RO_DETAIL, "ro_subtotal": 40}.items():
        number = 3 if key == "ro_in" else 9
        if number == 9:
            for col, phase in enumerate(PHASES, 1):
                add(key, number, line, col, phase)
        row = page("2025.pdf", number)[line - 1]
        match = re.search(r"\s(-?\d+,\d)\s*%?$", row)
        rates[key] = dict(
            original=match[1] if match else None,
            source="2025.pdf",
            selector=dict(page=number, printed=number, line=line, column=4),
        )
    for key, line in DEBT_BASE.items():
        add(key, 21, line, 1, year=2024)
    for key, selector in DETAIL.items():
        add(key, *selector)
    for col, phase in enumerate(PHASES, 1):
        add("road", 60, 5, col, phase, name="performance.pdf")
    for col, key in enumerate(("road_interest", "road_principal"), 1):
        add(key, 60, 14, col, name="performance.pdf")
    add("road_crosscheck", 28, 34, 3, name="actual.pdf")
    add("mf_base", 9, 29, 7, "forecast", name="initial.pdf")
    add("mf_dpfo", 9, 37, 7, "forecast", name="forecast.pdf")
    return cells, rates
