"""Shared components extracted from audit."""

from __future__ import annotations


def exposure(row: dict[str, float]) -> float | None:
    value = row.get("population_midyear")
    return value if value and value > 0 else None
