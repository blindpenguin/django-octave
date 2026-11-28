"""Run the checks and build the report."""

from __future__ import annotations

from pathlib import Path

import libcst as cst

from django_octave.doctor.catalog import AREAS, finding
from django_octave.doctor.checks import CHECKS
from django_octave.doctor.facts import build_facts
from django_octave.doctor.files import ProjectFiles
from django_octave.doctor.findings import Finding, Report
from django_octave.errors import OctaveError

# What one check may fail with without hiding the others. Anything else is a bug and
# keeps its traceback.
_CHECK_ERRORS: tuple[type[Exception], ...] = (
    OctaveError,
    OSError,
    UnicodeError,
    cst.ParserSyntaxError,
)


def _order(item: Finding) -> tuple[int, str, str, str]:
    area = AREAS.index(item.area) if item.area in AREAS else len(AREAS)
    return (area, item.path, item.code, item.message)


def diagnose(root: Path, *, strict: bool = False) -> Report:
    """Check the project at ``root`` and return every finding, in a fixed order.

    Nothing is written and no project code is run. ``strict`` only changes whether a
    warning makes the report fail (:attr:`Report.ok`).
    """
    files = ProjectFiles(root)
    facts = build_facts(files)
    found: list[Finding] = []
    for check in CHECKS:
        try:
            found.extend(check(files, facts))
        except _CHECK_ERRORS as exc:
            name = getattr(check, "__module__", "check").rsplit(".", 1)[-1]
            found.append(
                finding(
                    "check.failed", ".", f"The {name} check could not finish: {exc}"
                )
            )
    found.extend(files.problems)
    return Report(findings=tuple(sorted(found, key=_order)), strict=strict)
