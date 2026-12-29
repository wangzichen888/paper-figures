"""Lightweight shared check result model (zero heavy third-party imports)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

VALID_STATUSES = ("PASS", "WARN", "FAIL", "UNKNOWN")
STATUS_SEVERITY = {"PASS": 0, "WARN": 1, "UNKNOWN": 2, "FAIL": 3}


@dataclass(frozen=True)
class Check:
    status: str  # PASS / WARN / FAIL / UNKNOWN
    name: str
    detail: str = ""
    file: str = ""
    location: str = ""
    rule: str = ""
    coverage: str = "verified"

    def __post_init__(self) -> None:
        if self.status not in VALID_STATUSES:
            raise ValueError(f"invalid check status: {self.status!r}")

    def as_dict(self) -> dict[str, str]:
        return {
            "status": self.status,
            "rule": self.rule or self.name,
            "check": self.name,
            "file": self.file,
            "location": self.location,
            "detail": self.detail,
            "coverage": self.coverage,
        }


def worst_status(checks: Iterable[Check]) -> str:
    return max(
        (c.status for c in checks),
        key=lambda s: STATUS_SEVERITY.get(s, 0),
        default="PASS",
    )


def exit_code_for(checks: Iterable[Check], strict: bool = False) -> int:
    items = list(checks)
    if any(c.status == "FAIL" for c in items):
        return 1
    if strict and any(c.status in {"WARN", "UNKNOWN"} for c in items):
        return 1
    return 0
