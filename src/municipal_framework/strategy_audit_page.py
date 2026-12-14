"""Shared components extracted from strategy audit page."""

from __future__ import annotations


def fmt(value, decimals: int | None = None) -> str:
    if isinstance(value, str):
        return value
    if decimals is None:
        decimals = 0 if float(value).is_integer() else 1
    s = f"{float(value):,.{decimals}f}".replace(",", " ").replace(".", ",")
    return s.replace("-", "−")
