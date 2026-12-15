"""Save and verify immutable source snapshots."""

import hashlib
import json
import shutil
import tempfile
from datetime import UTC, datetime
from http.client import HTTPException
from pathlib import Path
from urllib.request import Request, urlopen


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def source_entries(config):
    for name, spec in config["sources"].items():
        if "years" not in spec:
            yield name, spec
            continue
        first, last = spec["years"]
        for year in range(first, last + 1):
            yield (
                name.format(year=year),
                {
                    **{key: value for key, value in spec.items() if key != "years"},
                    "url": spec["url"].format(year=year),
                    "reference_period": [year, year],
                },
            )


def download(config, raw, previous=None):
    raw.mkdir(parents=True, exist_ok=True)
    objects = raw / "sha256"
    objects.mkdir(exist_ok=True)
    manifest = {}
    if previous:
        manifest = json.loads(previous.read_text(encoding="utf-8"))
        validate_objects(raw, manifest, dict(source_entries(config)))
    for name, spec in source_entries(config):
        if name in manifest:
            continue
        request = Request(spec["url"], headers={"User-Agent": "MunicipalDevelopmentFramework/0.1"})
        with tempfile.TemporaryDirectory(dir=raw) as tmp:
            candidate = Path(tmp) / "download"
            last_error = None
            for attempt in range(3):
                candidate.unlink(missing_ok=True)
                try:
                    with urlopen(request, timeout=120) as response:
                        if response.headers.get_content_type() == "text/html":
                            raise ValueError(f"{name}: received HTML from {response.url}")
                        resolved_url = response.url
                        length = response.headers.get("Content-Length")
                        with candidate.open("wb") as target:
                            shutil.copyfileobj(response, target)
                    if length and length.isdigit() and candidate.stat().st_size != int(length):
                        raise HTTPException(
                            f"incomplete response {candidate.stat().st_size}/{length} bytes"
                        )
                    last_error = None
                    break
                except (OSError, HTTPException) as error:
                    last_error = error
            if last_error is not None:
                raise RuntimeError(
                    f"{name}: could not download {spec['url']}: {last_error}"
                ) from last_error
            if candidate.stat().st_size == 0:
                raise ValueError(f"{name}: empty download")
            digest = checksum(candidate)
            destination = objects / digest
            try:
                candidate.chmod(0o444)
                destination.hardlink_to(candidate)
            except FileExistsError:
                if checksum(destination) != digest:
                    raise ValueError(f"Corrupt existing object {digest}") from None
        manifest[name] = {
            **spec,
            "sha256": digest,
            "downloaded_at": datetime.now(UTC).isoformat(),
            "resolved_url": resolved_url,
        }

    manifests = raw / "manifests"
    manifests.mkdir(exist_ok=True)
    version = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    manifest_path = manifests / f"{version}.json"
    with manifest_path.open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    manifest_path.chmod(0o444)
    return manifest_path


def restore(config, raw, manifest_path):
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected = dict(source_entries(config))
    if manifest.keys() != expected.keys():
        raise ValueError("Snapshot manifest does not cover the configured sources")
    return manifest, validate_objects(raw, manifest, expected)


def validate_objects(raw, manifest, expected):
    paths = {}
    for name, entry in manifest.items():
        if name not in expected:
            raise ValueError(f"{name}: source is not in the configured inventory")
        for key in ("url", "reference_period", "revision_status", "limitations"):
            if entry[key] != expected[name][key]:
                raise ValueError(f"{name}: snapshot {key} differs from source configuration")
        datetime.fromisoformat(entry["downloaded_at"])
        digest = entry["sha256"]
        if len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest):
            raise ValueError(f"{name}: malformed SHA-256")
        path = raw / "sha256" / digest
        if not path.is_file() or checksum(path) != digest:
            raise ValueError(f"{name}: missing or corrupt SHA-256 object {digest}")
        paths[name] = path
    return paths
