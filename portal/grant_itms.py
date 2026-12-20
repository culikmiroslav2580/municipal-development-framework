"""Public ITMS21+ list contract: /public/v1/openapi.json, GET /vyzva."""
import gzip
import json
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

API = "https://api.itms21.sk/public/v1/vyzva"
PROGRAM = "401000"
LOCAL_ZONE = ZoneInfo("Europe/Bratislava")


def read_page(url):
    req = Request(url, headers={"Accept": "application/json"})
    with urlopen(req, timeout=40) as response:
        if response.geturl() != url or response.headers.get_content_type() != "application/json":
            raise ValueError("Unexpected ITMS response")
        raw = response.read(12_000_001)
    if len(raw) > 12_000_000:
        raise ValueError("ITMS page too large")
    return raw


def pages(reader=read_page, archive=None, limit=20):
    offset, expected, seen = 0, None, set()
    while True:
        params = dict(program=PROGRAM, ajUkoncene="true", ascending="true",
                      expression="KOD", offset=offset, limit=limit)
        raw = reader(API + "?" + urlencode(params))
        if archive:
            Path(archive).mkdir(parents=True, exist_ok=True)
            (Path(archive) / f"vyzva-{offset:05}.json.gz").write_bytes(gzip.compress(raw, mtime=0))
        data = json.loads(raw)
        rows = data["results"]
        size = data["size"]
        if (type(size) is not int or not 0 <= size <= 10000 or data["offset"] != offset
                or not isinstance(rows, list) or len(rows) > limit or offset + len(rows) > size
                or (expected is not None and size != expected) or (not rows and offset < size)):
            raise ValueError("Incomplete or changing ITMS pagination")
        expected = size
        for row in rows:
            if (row["program"]["kod"] != PROGRAM or type(row["id"]) is not int
                    or row["id"] in seen or not row["kod"] or not row["nazovSk"]):
                raise ValueError("Unexpected program, duplicate or incomplete ITMS row")
            seen.add(row["id"])
            yield row
        offset += len(rows)
        if offset == size:
            return


def local_day(milliseconds):
    if milliseconds is None:
        return None
    return datetime.fromtimestamp(milliseconds / 1000, LOCAL_ZONE).date().isoformat()


def extract(row, today):
    ident = row["id"]
    deadline = local_day(row.get("datumUkoncenia"))
    if row.get("zrusena") or row.get("uzavreta") or (deadline and deadline < today):
        status = "closed"
    elif (row.get("vyhlasena") is True and row.get("pozastavenePredkladanieZonfp") is False
          and row.get("zrusena") is False and row.get("uzavreta") is False
          and row.get("vylucenaZFinacovania") is False):
        status = "open"
    else:
        status = "lead"
    return dict(api_id=ident, code=row["kod"], title=row["nazovSk"],
                url=f"https://portal.itms21.sk/vyhlasena-vyzva/?id={ident}",
                status=status, deadline=deadline, eu_eur=row.get("sumaEu"),
                sr_eur=row.get("sumaSr"), targeting=row.get("zameranieProjektu"),
                applicants=[r["nazovSk"] for r in row.get("ziadatel", [])],
                regions=[r["nazovSk"] for r in row.get("miestoRealizacie", [])],
                updated=row.get("updatedAt"))
