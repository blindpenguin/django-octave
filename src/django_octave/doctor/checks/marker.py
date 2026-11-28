"""The ``.octave.toml`` marker: present, readable, not from the future, in step with the files."""

from __future__ import annotations

from django_octave.doctor.catalog import finding
from django_octave.doctor.facts import Facts
from django_octave.doctor.files import ProjectFiles
from django_octave.doctor.findings import Finding

MARKER = ".octave.toml"


def check(files: ProjectFiles, facts: Facts) -> list[Finding]:
    if facts.marker_state == "missing":
        return [finding("marker.missing", MARKER, f"{MARKER} does not exist")]
    if facts.marker_state == "invalid":
        return [finding("marker.invalid", MARKER, facts.marker_message)]
    if facts.marker_state == "newer":
        return [finding("marker.newer", MARKER, facts.marker_message)]
    marker = facts.marker
    assert marker is not None
    found: list[Finding] = []
    if marker.multitenancy != facts.use_multitenancy:
        says, files_say = _yes_no(marker.multitenancy), _yes_no(facts.use_multitenancy)
        found.append(
            finding(
                "marker.multitenancy-drift",
                MARKER,
                f"{MARKER} says multitenancy is {says}, the files say {files_say}",
            )
        )
    if marker.frontend != facts.has_frontend:
        says, files_say = _yes_no(marker.frontend), _yes_no(facts.has_frontend)
        found.append(
            finding(
                "marker.frontend-drift",
                MARKER,
                f"{MARKER} says the frontend is {says}, frontend/package.json says {files_say}",
            )
        )
    has_celery = files.is_file("config/celery.py")
    if marker.celery != has_celery:
        says, files_say = _yes_no(marker.celery), _yes_no(has_celery)
        found.append(
            finding(
                "marker.celery-drift",
                MARKER,
                f"{MARKER} says Celery is {says}, config/celery.py says {files_say}",
            )
        )
    return found


def _yes_no(value: bool) -> str:
    return "on" if value else "off"
