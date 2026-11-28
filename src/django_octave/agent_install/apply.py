"""Apply a plan of file edits all-or-nothing, or only report it.

Every edit is computed first, so a file that cannot be changed safely stops the whole
install before anything is written. The writes then go one file at a time (through a
temporary file, so a file is never half written); if one fails, the files already
written are put back and the directories created for them are removed.
"""

from __future__ import annotations

import os
import shutil
from collections.abc import Sequence
from pathlib import Path

from django_octave.actions.base import (
    ActionOutcome,
    ActionResult,
    FileChange,
    FileDelta,
)
from django_octave.actions.sandbox import resolve_inside
from django_octave.actions.tree import unified_diff
from django_octave.agent_install.base import PlannedFile
from django_octave.agent_install.edits import InstallError, apply_edit


def _read(path: Path) -> str | None:
    """The file's text exactly as stored (no newline translation), or None if absent."""
    if path.is_dir():
        msg = f"{path} is a directory, but a file is expected here"
        raise InstallError(msg)
    if not path.exists():
        return None
    try:
        return path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as exc:
        msg = f"{path} is not UTF-8 text, so it is left alone"
        raise InstallError(msg) from exc


def _write(path: Path, text: str) -> None:
    """Replace the file through a temporary file in the same directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.django-octave-tmp")
    temporary.write_bytes(text.encode("utf-8"))
    if path.exists():
        shutil.copymode(path, temporary)
    os.replace(temporary, path)


def _label(path: Path, root: Path) -> str:
    """The path as shown to the user: relative to the project when inside it."""
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(path)


def _missing_parents(path: Path) -> list[Path]:
    """Directories above ``path`` that do not exist yet, nearest to the root first."""
    missing = []
    for parent in path.parents:
        if parent.exists():
            break
        missing.append(parent)
    return list(reversed(missing))


def _restore(written: dict[Path, str | None], created_dirs: list[Path]) -> None:
    for path, original in written.items():
        if original is None:
            path.unlink(missing_ok=True)
        else:
            _write(path, original)
    for directory in reversed(created_dirs):
        try:
            directory.rmdir()
        except OSError:
            pass  # not empty: something else put a file there; leave it


def apply_plan(
    files: Sequence[PlannedFile],
    *,
    root: Path,
    dry_run: bool = False,
    force: bool = False,
) -> ActionResult:
    """Apply ``files`` (or, with ``dry_run``, only compute the result).

    The result lists files created, modified or unchanged (already as wanted) with a
    unified diff for each changed one. Raises :class:`InstallError` (or
    ``PathOutsideRootError`` for a project file that resolves outside ``root``) before
    writing anything.
    """
    originals: dict[Path, str | None] = {}
    current: dict[Path, str | None] = {}
    for planned in files:
        path = planned.path
        if not planned.user_level:
            path = resolve_inside(root, path)
        where = _label(path, root)
        if path not in originals:
            originals[path] = current[path] = _read(path)
        current[path] = apply_edit(current[path], planned.edit, where, force=force)

    deltas: list[FileDelta] = []
    changed: list[Path] = []
    for path, original in originals.items():
        final = current[path]
        assert final is not None
        label = _label(path, root)
        if original == final:
            deltas.append(FileDelta(label, FileChange.REWRITTEN_SAME))
            continue
        changed.append(path)
        old = None if original is None else original.encode("utf-8")
        change = FileChange.CREATED if original is None else FileChange.MODIFIED
        deltas.append(
            FileDelta(label, change, unified_diff(label, old, final.encode("utf-8")))
        )

    if not dry_run:
        written: dict[Path, str | None] = {}
        created_dirs: list[Path] = []
        try:
            for path in changed:
                created_dirs.extend(
                    d for d in _missing_parents(path) if d not in created_dirs
                )
                written[path] = originals[path]
                _write(path, current[path])  # type: ignore[arg-type]
        except BaseException:
            _restore(written, created_dirs)
            raise
    return ActionResult.from_deltas(deltas, dry_run=dry_run, outcome=ActionOutcome())
