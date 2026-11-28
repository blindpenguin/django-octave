"""Copy a project tree and describe what changed between two snapshots of it.

A dry run copies the project, runs the real action on the copy and compares two
snapshots of the copy (:func:`diff_trees`). The same comparison reports a real run.
"""

from __future__ import annotations

import difflib
import os
import shutil
from collections.abc import Mapping
from pathlib import Path

from django_octave.actions.base import FileChange, FileDelta
from django_octave.rollback import IGNORED_DIRS, FileState

BINARY_DIFF = "Binary file changed"


def copy_project(root: Path, dest: Path) -> None:
    """Copy the files of ``root`` into ``dest``, keeping modification times.

    Directories in ``IGNORED_DIRS`` are skipped and symlinks are not followed, which is
    the same view of a project that the rollback snapshot has. ``dest`` is created if
    needed and must not already hold files that would be overwritten silently, so it
    should be empty.
    """
    dest.mkdir(parents=True, exist_ok=True)
    for current, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in IGNORED_DIRS]
        target_dir = dest / Path(current).relative_to(root)
        target_dir.mkdir(parents=True, exist_ok=True)
        for name in names:
            source = Path(current) / name
            if source.is_file() and not source.is_symlink():
                shutil.copy2(source, target_dir / name)


def _text(data: bytes) -> list[str] | None:
    try:
        return data.decode("utf-8").splitlines(keepends=True)
    except UnicodeDecodeError:
        return None


def unified_diff(label: str, old: bytes | None, new: bytes | None) -> str:
    """A unified diff of one file (``None`` for absent), or a marker for binary content."""
    old_lines = [] if old is None else _text(old)
    new_lines = [] if new is None else _text(new)
    if old_lines is None or new_lines is None:
        return BINARY_DIFF
    lines = difflib.unified_diff(
        old_lines,
        new_lines,
        fromfile="/dev/null" if old is None else f"a/{label}",
        tofile="/dev/null" if new is None else f"b/{label}",
        lineterm="",
    )
    # Lines keep their own newline; strip it so the joined diff has one per line.
    return "\n".join(line.rstrip("\n") for line in lines)


def diff_trees(
    before: Mapping[Path, FileState],
    after: Mapping[Path, FileState],
    root: Path,
) -> list[FileDelta]:
    """Compare two snapshots of ``root`` and list what changed, sorted by path.

    Created, modified and deleted files are exact. A file whose bytes are equal but
    whose modification time changed was written again without a change
    (``REWRITTEN_SAME``); that relies on the file system's mtime resolution, so it is
    best effort. Paths in the result are relative to ``root`` with forward slashes.
    """
    deltas: list[FileDelta] = []
    for path in sorted(set(before) | set(after)):
        old = before.get(path)
        new = after.get(path)
        relative = path.relative_to(root).as_posix()
        if old is None and new is not None:
            deltas.append(
                FileDelta(
                    relative, FileChange.CREATED, unified_diff(relative, None, new.data)
                )
            )
        elif new is None and old is not None:
            deltas.append(
                FileDelta(
                    relative, FileChange.DELETED, unified_diff(relative, old.data, None)
                )
            )
        elif old is not None and new is not None:
            if old.data != new.data:
                deltas.append(
                    FileDelta(
                        relative,
                        FileChange.MODIFIED,
                        unified_diff(relative, old.data, new.data),
                    )
                )
            elif old.mtime_ns != new.mtime_ns:
                deltas.append(FileDelta(relative, FileChange.REWRITTEN_SAME))
    return deltas
