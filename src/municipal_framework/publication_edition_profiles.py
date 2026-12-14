"""Shared components extracted from edition profiles."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Profile:
    name: str
    strategy: bool
    audit: bool

    def includes(self, product: str | None) -> bool:
        return {None: True, "strategy": self.strategy, "audit": self.audit}[product]

    def excludes_file(self, path: str, *, strategy_files: set, audit_files: set) -> bool:
        return (
            not self.strategy
            and path in strategy_files
            or not self.audit
            and (path in audit_files or path.startswith("data/audit/"))
        )

    @property
    def output(self) -> Path:
        return Path("outputs/publication-profiles") / self.name
