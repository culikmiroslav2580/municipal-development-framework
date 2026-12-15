"""Public-source discovery and resumable download for Czech municipal demography."""

import json
import logging
import os
import tempfile
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from difflib import get_close_matches
from importlib.resources import files
from pathlib import Path

from municipal_framework.ingest import download, restore

LOG = logging.getLogger(__name__)


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=path.parent, delete=False, mode="w", encoding="utf-8"
    ) as f:
        try:
            json.dump(value, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.write("\n")
        except BaseException:
            Path(f.name).unlink()
            raise
    os.replace(f.name, path)


def catalogue(first, last):
    raw = json.loads(
        files("municipal_framework")
        .joinpath("schemas/cz-demography-sources.json")
        .read_text(encoding="utf-8")
    )
    sources = raw["sources"]
    annual = sources.pop("mos_{year}")
    sources.update(
        {
            f"mos_{year}": {
                **annual,
                "url": annual["url"].format(year=year),
                "reference_period": [year, year],
            }
            for year in range(first, last + 1)
        }
    )
    return sources


def acquire(sources, cache, *, offline=False, refresh=False):
    """Checkpoint each source independently, with content hashes checked on cache reuse."""

    def one(item):
        name, spec = item
        config = {"sources": {name: spec}}
        pin = cache / "pins" / f"{name}.json"
        try:
            if pin.is_file() and not refresh:
                try:
                    record, paths = restore(config, cache, pin)
                    return name, record[name], paths[name], None
                except (ValueError, KeyError) as error:
                    if offline:
                        return name, None, None, str(error)
            if offline:
                return name, None, None, "Source has no verified cached object"
            LOG.info("Stahuji %s", name)
            manifest_path = download(config, cache)
            record, paths = restore(config, cache, manifest_path)
            write_json(pin, record)
            LOG.info("Ověřen a uložen %s", name)
            return name, record[name], paths[name], None
        except (RuntimeError, ValueError, OSError) as error:
            return name, None, None, str(error)

    LOG.info("Ověřuji místní cache pro %d zdrojů", len(sources))
    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(one, sources.items()))
    return (
        {name: path for name, _, path, error in results if error is None},
        {name: record for name, record, _, error in results if error is None},
        {name: error for name, _, _, error in results if error is not None},
    )


def normalized(text):
    return "".join(
        char
        for char in unicodedata.normalize("NFKD", text.casefold())
        if not unicodedata.combining(char)
    ).strip()


def identify(territories, query, district, year):
    places = [
        {"code": code, "name": name, "district": area, "orp_name": orp}
        for (code, period), (name, area, orp) in territories.items()
        if period == year and (not district or normalized(district) == normalized(area))
    ]
    requested = normalized(query)
    matches = [p for p in places if requested in (normalized(p["name"]), p["code"])]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        names = {normalized(p["name"]) for p in places}
        prefix = {name for name in names if requested.startswith(name + " ")}
        if prefix:
            closest = {name for name in prefix if len(name) == max(map(len, prefix))}
        else:
            closest = get_close_matches(requested, sorted(names), n=4, cutoff=0.65)
        matches = [p for p in places if normalized(p["name"]) in closest]
    choices = ", ".join(f"{r['name']} ({r['district']}, {r['code']})" for r in matches[:12])
    raise ValueError(f"Municipality {query!r}: {choices or 'no match'}; specify district or code")
