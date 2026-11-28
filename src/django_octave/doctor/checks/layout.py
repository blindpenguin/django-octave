"""Layout: the files every generated project has."""

from __future__ import annotations

from django_octave.doctor.catalog import finding
from django_octave.doctor.facts import Facts
from django_octave.doctor.files import ProjectFiles
from django_octave.doctor.findings import Finding

REQUIRED = (
    "manage.py",
    "apps/__init__.py",
    "config/settings/base.py",
    "config/urls.py",
)


def check(files: ProjectFiles, facts: Facts) -> list[Finding]:
    return [
        finding("layout.missing", rel, f"{rel} is missing")
        for rel in REQUIRED
        if not files.is_file(rel)
    ]
