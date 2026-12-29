"""Public ITMS21+ list contract: /public/v1/openapi.json, GET /vyzva."""
import gzip
import hashlib
import json
import socket
import time
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

API = "https://api.itms21.sk/public/v1/vyzva"
PROGRAM = "401000"
LOCAL_ZONE = ZoneInfo("Europe/Bratislava")


def _transient(exc):
    if isinstance(exc, HTTPError):
        return exc.code in {408, 500, 502, 503, 504}
    reason = exc.reason if isinstance(exc, URLError) else exc
    return (isinstance(reason, (TimeoutError, ConnectionError))
            or isinstance(reason, socket.gaierror) and reason.errno == socket.EAI_AGAIN)


def read_page(url, deadline=None):
    """Retry temporary transport failures only, within a shared collection budget."""
    if deadline is None:
        deadline = time.monotonic() + 120
    req = Request(url, headers={"Accept": "application/json"})
    for attempt in range(3):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("ITMS collection time budget exhausted")
        try:
            with urlopen(req, timeout=min(40, remaining)) as response:
                if response.geturl() != url or response.headers.get_content_type() != "application/json":
                    raise ValueError("Unexpected ITMS response")
                raw = response.read(12_000_001)
            if len(raw) > 12_000_000:
                raise ValueError("ITMS page too large")
            return raw
        except OSError as exc:
            if not _transient(exc) or attempt == 2:
                raise
            delay = 2 ** attempt
            if time.monotonic() + delay >= deadline:
                raise TimeoutError("ITMS collection time budget exhausted") from exc
            time.sleep(delay)


def pages(reader=None, archive=None, limit=20):
    if reader is None:
        deadline = time.monotonic() + 480
        def reader(url):
            return read_page(url, deadline=deadline)
    offset, expected, seen = 0, None, set()
    while True:
        params = dict(program=PROGRAM, ajUkoncene="true", ascending="true",
                      expression="KOD", offset=offset, limit=limit)
        try:
            raw = reader(API + "?" + urlencode(params))
        except OSError as exc:
            raise OSError(f"ITMS offset {offset}: {type(exc).__name__}: {exc}") from exc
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


def replay(directory, today):
    """Validate a complete raw page archive without networking or publishing.

    The caller must establish the provenance and original collection date.
    A matching digest proves reproducibility, not source authenticity.
    """
    directory = Path(directory)
    expected_files = {p.name for p in directory.glob("vyzva-*.json.gz")}
    visited = set()

    def reader(url):
        offset = int(parse_qs(urlsplit(url).query)["offset"][0])
        name = f"vyzva-{offset:05}.json.gz"
        with gzip.open(directory / name, "rb") as stream:
            raw = stream.read(12_000_001)
        if len(raw) > 12_000_000:
            raise ValueError(f"Oversized archive page: {name}")
        visited.add(name)
        return raw

    calls = sorted((extract(row, today) for row in pages(reader=reader)),
                   key=lambda row: row["api_id"])
    if not calls or expected_files != visited:
        raise ValueError("Empty, extra or incomplete ITMS archive")
    fingerprint = hashlib.sha256(
        json.dumps(calls, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()
    return dict(records=len(calls), pages=len(visited), as_of=today, fingerprint=fingerprint)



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
