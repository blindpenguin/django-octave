"""What the checks need to know about a project, worked out once."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from django_octave.doctor.files import ProjectFiles
from django_octave.project.marker import (
    FILENAME,
    Marker,
    MarkerError,
    check_compatible,
    read_marker,
)

MarkerState = Literal["ok", "missing", "invalid", "newer"]

NON_DOMAIN_APPS = frozenset({"core", "users"})
"""Apps every project has; the stub and API checks apply only to the others."""


@dataclass(frozen=True, slots=True)
class Facts:
    marker: Marker | None
    marker_state: MarkerState
    marker_message: str
    use_multitenancy: bool
    has_frontend: bool
    apps: tuple[str, ...]
    """Every ``apps/<name>/`` package, sorted."""

    @property
    def domain_apps(self) -> tuple[str, ...]:
        return tuple(name for name in self.apps if name not in NON_DOMAIN_APPS)


def _marker(files: ProjectFiles) -> tuple[Marker | None, MarkerState, str]:
    if files.resolve(FILENAME) is None or not files.is_file(FILENAME):
        return None, "missing", ""
    try:
        marker = read_marker(files.root)
    except MarkerError as exc:
        return None, "invalid", _relative(str(exc), files)
    if marker is None:
        return None, "missing", ""
    try:
        check_compatible(marker)
    except MarkerError as exc:
        return marker, "newer", _relative(str(exc), files)
    return marker, "ok", ""


def _relative(message: str, files: ProjectFiles) -> str:
    """Show the project's files relative to it, so a report never carries the root path."""
    return message.replace(f"{files.root}/", "").replace(str(files.root), ".")


def _uses_multitenancy(files: ProjectFiles) -> bool:
    """The same signs ``detect_project`` looks for, read through the confined reader."""
    models = files.text("apps/core/models.py") or ""
    middleware = files.text("apps/core/middleware.py") or ""
    return (
        "class TenantAwareModel" in models
        or files.is_file("apps/core/tenancy.py")
        or "TenantMiddleware" in middleware
    )


def build_facts(files: ProjectFiles) -> Facts:
    marker, state, message = _marker(files)
    apps = tuple(
        name
        for name in files.listing("apps")
        if files.is_file(f"apps/{name}/__init__.py")
    )
    return Facts(
        marker=marker,
        marker_state=state,
        marker_message=message,
        use_multitenancy=_uses_multitenancy(files),
        has_frontend=files.is_file("frontend/package.json"),
        apps=apps,
    )
