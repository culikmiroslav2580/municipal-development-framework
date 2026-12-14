"""Load a municipality profile and verify the referenced data before use."""

import json
from hashlib import file_digest
from importlib.resources import files
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def load(path: Path) -> dict:
    profile = yaml.safe_load(path.read_text(encoding="utf-8"))
    schema = json.loads(
        files("municipal_framework").joinpath("schemas/municipality.schema.json").read_text()
    )
    Draft202012Validator(schema).validate(profile)
    first, last = (profile["periods"][k] for k in ("first_year", "last_complete_year"))
    if first >= last or any(
        not first <= start <= end <= last for start, end in profile["periods"]["comparison_windows"]
    ):
        raise ValueError("Comparison windows must lie in the declared observed period")
    low, high = profile["comparisons"]["size_band"]
    if low >= high:
        raise ValueError("Population band bounds must be ordered")
    if profile.get("model", {}).get("end_year", last + 1) <= last:
        raise ValueError("The projection horizon must follow the opening year")
    return profile


def local_path(root: Path, value: str) -> Path:
    relative = Path(value)
    resolved = (root / relative).resolve()
    if relative.is_absolute() or not resolved.is_relative_to(root.resolve()):
        raise ValueError(f"Path outside the municipality workspace: {value}")
    return resolved


def verify_inputs(profile: dict, directory: Path) -> dict[str, Path]:
    paths = {}
    for key in ("annual_panel", "opening_stock", "cohort_schedules"):
        record = profile["inputs"][key]
        path = local_path(directory, record["path"])
        if sha256(path) != record["sha256"]:
            raise ValueError(f"{key}: source checksum differs")
        paths[key] = path
    return paths
