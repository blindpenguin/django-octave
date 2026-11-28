"""The checks, one module per area.

A check is a function ``check(files, facts) -> list[Finding]``. Add it to ``CHECKS`` in
the order its findings should be computed (the report sorts them by area anyway).
"""

from __future__ import annotations

from collections.abc import Callable

from django_octave.doctor.facts import Facts
from django_octave.doctor.files import ProjectFiles
from django_octave.doctor.findings import Finding

Check = Callable[[ProjectFiles, Facts], list[Finding]]

from django_octave.doctor.checks import (  # noqa: E402
    agents,
    api_parts,
    apps,
    frontend,
    layout,
    marker,
    tenancy,
)

CHECKS: tuple[Check, ...] = (
    layout.check,
    marker.check,
    apps.check,
    api_parts.check,
    tenancy.check,
    frontend.check,
    agents.check,
)
