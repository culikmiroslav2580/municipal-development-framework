"""Read and verify a deliberately bounded STATdata export and its documentation."""

import csv
import io
import json
import re
from socket import EAI_AGAIN, gaierror
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlsplit
from urllib.request import Request, build_opener

from municipal_framework.sk.population import validate_metadata
from municipal_framework.sk.sources import (
    MAX_BYTES,
    SameHostRedirect,
    Unavailable,
    atomic_write,
    sha,
)

PUBLIC_HOSTS = {"statdata.statistics.sk", "slovak.statistics.sk"}
FILTERED_PATH = re.compile(
    r"/public/api/dc/opendata/cube/dataset/[^/]+/rows/[^/]+/columns/[^/]+/context/[^/]+"
)


def pinned(raw, expected, label):
    if sha(raw) != expected:
        raise ValueError(f"{label} SHA-256 mismatch")
    return raw


def local_bytes(path):
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
    except OSError as exc:
        raise Unavailable(f"Missing or inaccessible local input: {path.name}") from exc
    if len(raw) > MAX_BYTES:
        raise ValueError(f"Local input exceeds byte limit: {path.name}")
    return raw


def unique_object(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("Duplicate JSON member")
    return result


def json_bytes(raw):
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_object)


def official_url(url, hosts=PUBLIC_HOSTS):
    target = urlsplit(url)
    if (
        target.scheme != "https"
        or target.netloc not in hosts
        or target.fragment
        or any(ord(char) < 33 for char in url)
    ):
        raise ValueError("Source must use an allowed official HTTPS URL")
    return target


def refresh(url, media_type):
    target = official_url(url, {"statdata.statistics.sk"})
    if not FILTERED_PATH.fullmatch(target.path):
        raise ValueError("Refresh requires a documented filtered STATdata operation")
    query = parse_qsl(target.query, keep_blank_values=True, strict_parsing=True)
    if set(key for key, _ in query) - {"lang", "type"} or len(dict(query)) != len(query):
        raise ValueError("Unexpected or duplicate STATdata query parameter")
    if any(not re.fullmatch(r"[a-zA-Z0-9_-]+", value) for _, value in query):
        raise ValueError("Invalid STATdata query parameter")

    opener = build_opener(SameHostRedirect())
    request = Request(url, headers={"Accept": media_type})
    for attempt in range(2):
        try:
            with opener.open(request, timeout=16) as response:
                official_url(response.geturl(), {"statdata.statistics.sk"})
                if response.status != 200 or response.headers.get_content_type() != media_type:
                    raise ValueError("Unexpected STATdata response status or media type")
                raw = response.read(MAX_BYTES + 1)
                if len(raw) > MAX_BYTES:
                    raise ValueError("STATdata response exceeds byte limit")
                return raw
        except HTTPError as exc:
            if attempt or exc.code not in {429, 500, 502, 503, 504}:
                raise Unavailable(f"STATdata HTTP {exc.code}") from exc
        except (URLError, OSError) as exc:
            cause = exc.reason if isinstance(exc, URLError) else exc
            retryable = isinstance(cause, (TimeoutError, ConnectionError)) or (
                isinstance(cause, gaierror) and cause.errno == EAI_AGAIN
            )
            if attempt or not retryable:
                raise Unavailable(f"STATdata connection failed: {cause}") from exc
    raise AssertionError("Unreachable retry state")


def export_rows(raw, layout):
    names = layout["header"]
    if layout["format"] == "csv":
        if "delimiter" not in layout:
            raise ValueError("CSV export requires a documented delimiter")
        reader = csv.reader(
            io.StringIO(raw.decode(layout["encoding"]), newline=""),
            delimiter=layout["delimiter"],
            strict=True,
        )
        if next(reader, None) != names:
            raise ValueError("Unexpected CSV header")
        for row in reader:
            if len(row) != len(names):
                raise ValueError("CSV export contains an incomplete row")
            yield f"csv:end_line={reader.line_num}", dict(zip(names, row, strict=True))
    else:
        if layout["encoding"] not in {"utf-8", "utf-8-sig"}:
            raise ValueError("JSON export must use UTF-8")
        records = json_bytes(raw)
        if not isinstance(records, list):
            raise ValueError("JSON export must be an array of records")
        for index, row in enumerate(records):
            if not isinstance(row, dict) or set(row) != set(names):
                raise ValueError("Unexpected JSON record schema")
            if any(type(value) not in {str, int} for value in row.values()):
                raise ValueError("JSON cells must be strings or whole numbers")
            yield f"json:/{index}", row


def inputs(args):
    raw_metadata = pinned(local_bytes(args.metadata), args.metadata_sha256, "Input metadata")
    metadata = json_bytes(raw_metadata)
    validate_metadata(metadata)
    if metadata["synthetic"] != args.synthetic:
        raise ValueError("Synthetic input requires the explicit --synthetic flag")
    if metadata["synthetic"] and args.refresh:
        raise ValueError("Synthetic inputs cannot be fetched")
    hosts = {"example.test"} if metadata["synthetic"] else PUBLIC_HOSTS
    official_url(metadata["url"], hosts)
    if not metadata["synthetic"] and metadata["publisher"] != "Štatistický úrad SR":
        raise ValueError("Unsupported population publisher")
    docs = {}
    objects = args.cache / "objects"
    for role, details in metadata["evidence"].items():
        official_url(details["url"], hosts)
        pin = details["sha256"]
        path = (args.evidence_dir or objects) / pin
        docs[role] = pinned(local_bytes(path), pin, f"{role} evidence")
        if not docs[role].strip():
            raise ValueError(f"Missing {role} evidence content")

    pin = metadata["data_sha256"]
    if args.refresh:
        if "refresh_url" not in metadata or not metadata["public_id"]:
            raise ValueError("Refresh needs a verified STATdata public ID and filtered export URL")
        target = urlsplit(metadata["refresh_url"])
        if target.path.split("/")[7:8] != [metadata["public_id"]]:
            raise ValueError("Filtered export and pinned metadata public ID differ")
        media = {"csv": "text/csv", "json": "application/json"}[metadata["layout"]["format"]]
        raw_data = refresh(metadata["refresh_url"], media)
    else:
        raw_data = local_bytes(args.import_file or objects / pin)
    pinned(raw_data, pin, "Population export")
    pins = {
        "data": pin,
        "metadata": args.metadata_sha256,
        "documents": {role: item["sha256"] for role, item in metadata["evidence"].items()},
    }
    blobs = [(pin, raw_data), (args.metadata_sha256, raw_metadata)]
    blobs.extend((pins["documents"][role], raw) for role, raw in docs.items())
    return metadata, list(export_rows(raw_data, metadata["layout"])), pins, blobs


def preserve(cache, blobs):
    for pin, raw in blobs:
        atomic_write(cache / "objects" / pin, raw)
