"""Reproducibly package the public-only Baník runtime for Vercel's portal root."""
import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "portal" / "banik_runtime"
MODULES = ("banik", "banik_chat", "banik_city", "banik_gtfs", "banik_notices",
           "banik_places", "banik_transport")
CONFIGS = ("banik_city_2026.json", "banik_mhd_2026.json", "banik_places.json",
           "banik_rail_2027.json", "banik_sources.json", "banik_transport_sources.json")


def public_router(source):
    start = '    if intent == "finance" and private_db is not None:'
    end = '    if intent == "office_hours" and day'
    first, last = source.index(start), source.index(end, source.index(start))
    source = source[:first] + source[last:]
    source = source[:source.index("\ndef main():")].rstrip() + "\n"
    source = source.replace(", banik_egov", "").replace("    import banik_egov\n", "")
    signature = ', private_db=None, document_type=None, metric=None, period_start=None, period_end=None, topic=None'
    if source.count(signature) != 1:
        raise ValueError("Unexpected private router signature")
    source = source.replace(signature, "")
    if "private_db" in source or "banik_egov" in source:
        raise ValueError("Private adapter in preview router")
    return source


def package(out):
    out = Path(out)
    (out / "tools").mkdir(parents=True, exist_ok=True)
    (out / "config").mkdir(parents=True, exist_ok=True)
    (out / "__init__.py").write_text('"""Generated public Baník preview runtime."""\n', encoding="utf-8")
    (out / "tools" / "__init__.py").write_text('"""Public tool adapters."""\n', encoding="utf-8")
    for module in MODULES:
        src = ROOT / "tools" / (module + ".py")
        dest = out / "tools" / src.name
        if module == "banik":
            dest.write_text(public_router(src.read_text(encoding="utf-8")), encoding="utf-8")
        else:
            shutil.copyfile(src, dest)
    for name in CONFIGS:
        shutil.copyfile(ROOT / "config" / name, out / "config" / name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT)
    args = parser.parse_args()
    package(args.out)
