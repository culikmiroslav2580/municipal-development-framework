"""Install repository-local discovery links without editable copies."""

import argparse
import os
from pathlib import Path

SKILLS = ("municipal-analysis", "municipal-evidence-review", "municipal-publication")


def install(framework, project, check=False):
    for directory in (".agents/skills", ".claude/skills"):
        for name in SKILLS:
            source = framework / ".agents/skills" / name
            destination = project / directory / name
            target = os.path.relpath(source, destination.parent)
            if destination.is_symlink() and destination.resolve() == source.resolve():
                continue
            if destination.exists() or destination.is_symlink():
                raise ValueError(f"Existing skill path needs a manual decision: {destination}")
            if check:
                raise ValueError(f"Missing skill link: {destination}")
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.symlink_to(target, target_is_directory=True)
    source = framework / ".agents/shared"
    shared = project / ".agents/shared"
    if shared.is_symlink() and shared.resolve() == source.resolve():
        return
    if check or shared.exists() or shared.is_symlink():
        raise ValueError(f"Missing or existing shared reference path needs a decision: {shared}")
    shared.symlink_to(os.path.relpath(source, shared.parent), target_is_directory=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    install(Path(__file__).resolve().parents[1], args.project.resolve(), args.check)
