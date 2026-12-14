"""Shared components extracted from snapshot store."""

import json
import re
import shutil
import tempfile
from collections import defaultdict
from pathlib import Path

from municipal_framework.ingest import checksum
from municipal_framework.publish import save_json

DIGEST = re.compile(r"[0-9a-f]{64}")

RAW = Path("data/raw")


def source_records(value, locator=""):
    if isinstance(value, dict):
        if "sha256" in value and "url" in value:
            yield locator, value
        else:
            for key, child in value.items():
                yield from source_records(child, f"{locator}/{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from source_records(child, f"{locator}/{index}")


def read_refs(root, manifests):
    references = defaultdict(list)
    issues = []
    for path, modules in sorted(manifests.items()):
        try:
            content = json.loads((root / path).read_bytes())
        except (OSError, ValueError) as error:
            issues.append(f"{path}: {error}")
            continue
        records = list(source_records(content))
        if not records:
            issues.append(f"{path}: no source records")
        for locator, record in records:
            digest = record["sha256"]
            if not isinstance(digest, str) or not DIGEST.fullmatch(digest):
                issues.append(f"{path}{locator}: invalid object digest")
                continue
            references[digest].append(
                {
                    "manifest": path,
                    "locator": locator,
                    "url": record["url"],
                    "modules": modules,
                    "license": record.get("license", record.get("licence")),
                    "recorded_bytes": record.get("bytes", record.get("size_bytes")),
                }
            )
    return references, issues


def object_state(path, digest):
    if not path.is_file():
        return "missing", None
    size = path.stat().st_size
    return ("verified" if checksum(path) == digest else "corrupted"), size


def required_errors(root, required_manifests):
    root = Path(root)
    references, errors = read_refs(root, required_manifests)
    for digest, entries in sorted(references.items()):
        state, size = object_state(root / RAW / "sha256" / digest, digest)
        if state != "verified":
            errors.append(f"{state} {digest} ({entries[0]['manifest']}{entries[0]['locator']})")
        elif any(e["recorded_bytes"] not in (None, size) for e in entries):
            errors.append(f"Recorded byte count differs for {digest}")
    return errors


def inventory(root, required_manifests=None):
    raw = root / RAW
    manifests = {
        **(required_manifests or {}),
        **{p.relative_to(root).as_posix(): [] for p in (raw / "manifests").glob("*.json")},
    }
    refs, issues = read_refs(root, manifests)
    object_dir = raw / "sha256"
    files = {path.name for path in object_dir.iterdir()} if object_dir.is_dir() else set()
    objects = []
    for digest in sorted(set(refs) | {name for name in files if DIGEST.fullmatch(name)}):
        state, size = object_state(object_dir / digest, digest)
        references = refs.get(digest, [])
        objects.append(
            {
                "sha256": digest,
                "bytes": size,
                "status": state,
                "required": any(item["modules"] for item in references),
                "references": references,
            }
        )
        if state == "verified" and any(r["recorded_bytes"] not in (None, size) for r in references):
            issues.append(f"Recorded byte count differs for {digest}")
    return {
        "schema_version": 1,
        "license_note": "Null means no license recorded in that entry. Review publisher "
        "terms before redistribution. Backup is for owner-controlled preservation.",
        "metadata": {
            p: checksum(root / p)
            for p in sorted(
                set(manifests)
                | {path.relative_to(root).as_posix() for path in (root / "config").glob("*.yaml")}
            )
            if (root / p).is_file()
        },
        "objects": objects,
        "inventory_issues": [
            *issues,
            *(
                f"Unexpected store path {name}"
                for name in sorted(files)
                if not DIGEST.fullmatch(name)
            ),
        ],
    }


def copy_new(source, target, digest):
    """Copy without replacing an existing file, including on retry."""
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        if target.is_file() and checksum(target) == digest:
            return
        raise ValueError(f"Destination conflict: {target}")
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        candidate = Path(temp) / "copy"
        shutil.copyfile(source, candidate)
        if checksum(candidate) != digest:
            raise ValueError(f"Copy did not match {source}")
        candidate.chmod(0o444)
        try:
            target.hardlink_to(candidate)
        except FileExistsError:
            if not target.is_file() or checksum(target) != digest:
                raise ValueError(f"Destination conflict: {target}") from None


def bundle_members(summary):
    files = dict(summary["metadata"])
    files.update(
        {
            f"data/raw/sha256/{obj['sha256']}": obj["sha256"]
            for obj in summary["objects"]
            if obj["status"] == "verified"
        }
    )
    for name, digest in files.items():
        path = Path(name)
        if path.is_absolute() or ".." in path.parts or not DIGEST.fullmatch(digest):
            raise ValueError(f"Invalid bundle entry {name}")
    return files


def copy_bundle(source, destination, summary):
    files = bundle_members(summary)
    root = destination.resolve()
    for name, digest in files.items():
        s, t = source / name, destination / name
        if not s.is_file() or checksum(s) != digest:
            raise ValueError(f"Missing or corrupt bundle member {s}")
        if t.is_symlink() or not t.parent.resolve().is_relative_to(root):
            raise ValueError(f"Destination is outside the restore tree: {t}")
        if t.exists() and (not t.is_file() or checksum(t) != digest):
            raise ValueError(f"Destination conflict: {t}")
    for name, digest in files.items():
        copy_new(source / name, destination / name, digest)


def backup(root, destination, required_manifests=None):
    summary = inventory(root, required_manifests)
    if summary["inventory_issues"] or any(
        obj["status"] != "verified" for obj in summary["objects"]
    ):
        raise ValueError("Source inventory has issues. Run inventory before backing up.")
    if destination.exists() or destination.is_relative_to(root):
        raise ValueError("Choose a new backup directory outside the repository")
    destination.mkdir(parents=True, exist_ok=False)
    copy_bundle(root, destination, summary)
    save_json(destination / "snapshot-backup.json", summary)


def restore(backup_directory, root):
    summary = json.loads((backup_directory / "snapshot-backup.json").read_bytes())
    copy_bundle(backup_directory, root, summary)
