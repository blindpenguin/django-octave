"""What the doctor reports: findings, their severity and the report that holds them."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Severity(StrEnum):
    """How much a finding matters.

    ``error``: the project will break or is unsafe. ``warning``: it drifts from what the
    generator writes, or something is likely missing. ``info``: a fact that is often
    intentional.
    """

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


NOTE = (
    "Checks structure by reading files; it does not run Django, the tests or the "
    "migrations (use manage.py check, makemigrations --check and pytest for that). "
    "A clean report is not a guarantee."
)
"""The limits of the doctor, printed at the end of every report."""


@dataclass(frozen=True, slots=True)
class Finding:
    """One thing the doctor found."""

    code: str
    """A stable name such as ``apps.not-installed``; the part before the dot is the area."""
    severity: Severity
    path: str
    """The file or directory it is about, relative to the project (POSIX style)."""
    message: str
    hint: str
    """What to do about it: a command, or the file to edit."""

    @property
    def area(self) -> str:
        return self.code.split(".", 1)[0]

    def as_dict(self) -> dict[str, str]:
        return {
            "code": self.code,
            "severity": self.severity.value,
            "path": self.path,
            "message": self.message,
            "hint": self.hint,
        }


@dataclass(frozen=True, slots=True)
class Report:
    """Every finding of one run, in a fixed order."""

    findings: tuple[Finding, ...] = ()
    strict: bool = False
    """Warnings also fail the report (``--strict``)."""

    @property
    def summary(self) -> dict[str, int]:
        counts = {severity.value: 0 for severity in Severity}
        for finding in self.findings:
            counts[finding.severity.value] += 1
        return counts

    @property
    def ok(self) -> bool:
        counts = self.summary
        if counts[Severity.ERROR.value]:
            return False
        return not (self.strict and counts[Severity.WARNING.value])

    def as_dict(self) -> dict[str, object]:
        return {
            "ok": self.ok,
            "strict": self.strict,
            "summary": self.summary,
            "findings": [finding.as_dict() for finding in self.findings],
            "note": NOTE,
        }
