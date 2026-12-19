"""Populate a separate local cache from the packaged, reviewed URL list."""

import argparse
import json
from importlib.resources import files
from pathlib import Path
from urllib.request import urlopen

from municipal_framework.sk.housing_analysis import canonical, digest


def prepare(folder):
    pins = json.loads(files("municipal_framework").joinpath("assets/sk-housing.json").read_bytes())
    folder.mkdir(parents=True, exist_ok=True)
    for name, pin in pins.items():
        path = folder / name
        if path.exists():
            raw = path.read_bytes()
        elif name == "PHASE_2_PROJECTION.md":
            raw = (Path(__file__).resolve().parents[1] / pin["url"]).read_bytes()
        else:
            with urlopen(pin["url"], timeout=120) as response:
                raw = response.read()
        if digest(canonical(name, raw)) != pin["content_sha256"]:
            raise ValueError(f"{name}: edition changed, review before updating pins")
        if not path.exists():
            with path.open("xb") as output:
                output.write(raw)
        print(name, digest(raw))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    prepare(parser.parse_args().folder)
