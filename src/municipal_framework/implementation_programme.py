"""Shared components extracted from implementation programme."""

import re


def quarter(text):
    if not re.fullmatch(r"20\d{2}-Q[1-4]", text):
        raise ValueError(f"Invalid planning quarter: {text}")
    return int(text[:4]) * 4 + int(text[-1])
