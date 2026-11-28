"""Confine a call to an allowed root directory.

The MCP server only works inside a root chosen by its operator. :func:`resolve_inside`
checks one path against that root; :func:`check_no_escaping_symlinks` checks that a
project does not reach outside itself through a symlink, which the rollback snapshot
would otherwise skip without notice while a generator still wrote through it.
"""

from __future__ import annotations

import os
from pathlib import Path

from django_octave.errors import PathOutsideRootError
from django_octave.rollback import IGNORED_DIRS


def resolve_inside(root: Path, candidate: Path | str) -> Path:
    """Return ``candidate`` resolved, if it lies inside ``root``.

    A relative candidate is taken relative to ``root``. Symlinks are resolved before
    the comparison, so a link that leaves the root is refused, and ``..`` segments
    cannot climb out. The target does not have to exist yet (``new`` creates it). The
    error repeats only what the caller passed in, never the root.
    """
    resolved_root = root.expanduser().resolve()
    path = Path(candidate).expanduser()
    if not path.is_absolute():
        path = resolved_root / path
    resolved = path.resolve()
    if not resolved.is_relative_to(resolved_root):
        msg = f"Path {str(candidate)!r} is outside the allowed root"
        raise PathOutsideRootError(msg)
    return resolved


def check_no_escaping_symlinks(project_root: Path) -> None:
    """Refuse a project that contains a symlink pointing outside of it.

    Walks the project once, skipping the ignored directories the generators never
    touch. Symlinks that stay inside the project are fine. Raises
    :class:`PathOutsideRootError` naming the link relative to the project.
    """
    root = project_root.resolve()
    for current, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in IGNORED_DIRS]
        for name in (*dirs, *names):
            link = Path(current) / name
            if link.is_symlink() and not link.resolve().is_relative_to(root):
                where = link.relative_to(root).as_posix()
                msg = f"{where} is a symlink that points outside the project"
                raise PathOutsideRootError(msg)
