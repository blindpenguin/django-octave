"""Run an action for real or as a dry run and report what changed.

A dry run is the real run on a copy of the project: the copy lives in a temporary
directory, the action's ``path`` argument is pointed at it, and the two snapshots of
the copy are compared. Nothing in the real tree is read for writing, so a preview
cannot change it, and the preview equals the real result by construction.

Every action's args dataclass has a ``path: Path`` field (the project root; for
``new`` the parent directory), which this module may replace.
"""

from __future__ import annotations

import dataclasses
import shutil
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from django_octave.actions.base import (
    PROJECT_ROOT_TOKEN,
    Action,
    ActionOutcome,
    ActionResult,
    FileDelta,
)
from django_octave.actions.sandbox import check_no_escaping_symlinks, resolve_inside
from django_octave.actions.tree import copy_project, diff_trees
from django_octave.rollback import rollback_on_error, snapshot_tree


def run_action(
    action: Action,
    args: Any,  # each action has its own frozen args dataclass
    *,
    dry_run: bool = False,
    root: Path | None = None,
    project_root_label: str | None = None,
) -> ActionResult:
    """Run ``action`` with ``args`` and return what it changed.

    With ``dry_run`` nothing in the real tree is touched and the result lists what a
    real run would write. With ``root`` the project (and, for ``new``, its target
    directory) must lie inside it and may not contain a symlink that leaves the
    project. ``{project_root}`` in the action's text becomes the project directory, or
    ``project_root_label`` when given (the MCP server passes a relative label so no
    absolute path reaches a client). An action's own ``OctaveError`` propagates, and
    the tree is left as it was.
    """
    if not isinstance(args, action.args):
        msg = f"{action.name} expects {action.args.__name__}, got {type(args).__name__}"
        raise TypeError(msg)

    base = Path(args.path).expanduser().resolve()
    if root is not None:
        base = resolve_inside(root, base)
    args = dataclasses.replace(args, path=base)
    tracked = _tracked_dir(action, args)
    if root is not None:
        resolve_inside(root, tracked)
        if tracked.is_dir():
            check_no_escaping_symlinks(tracked)

    if dry_run:
        outcome, deltas = _dry_run(action, args, base, tracked)
    else:
        outcome, deltas = _execute(action, args, tracked)

    label = project_root_label if project_root_label is not None else str(tracked)
    outcome = _with_project_root(outcome, label)
    return ActionResult.from_deltas(deltas, dry_run=dry_run, outcome=outcome)


def _tracked_dir(action: Action, args: Any) -> Path:
    """The directory whose files are watched: ``args.path`` unless the action says so."""
    if action.target is None:
        return Path(args.path)
    return Path(action.target(args)).resolve()


def _execute(
    action: Action, args: Any, tracked: Path
) -> tuple[ActionOutcome, list[FileDelta]]:
    existed = tracked.is_dir()
    before = snapshot_tree(tracked) if existed else {}
    try:
        with rollback_on_error(tracked, before=before):
            outcome = action.run(args)
    except BaseException:
        if not existed:
            _remove_created(tracked)
        raise
    return outcome, diff_trees(before, snapshot_tree(tracked), tracked)


def _dry_run(
    action: Action, args: Any, base: Path, tracked: Path
) -> tuple[ActionOutcome, list[FileDelta]]:
    relative = tracked.relative_to(base)
    with tempfile.TemporaryDirectory(prefix="django-octave-dry-") as tmp:
        scratch_base = Path(tmp).resolve() / "base"
        scratch_tracked = scratch_base / relative
        if tracked.is_dir():
            copy_project(tracked, scratch_tracked)
        else:
            scratch_base.mkdir(parents=True)
        scratch_args = dataclasses.replace(args, path=scratch_base)
        try:
            outcome, deltas = _execute(action, scratch_args, scratch_tracked)
        except Exception as exc:
            _rebase_exception(exc, str(scratch_base), str(base))
            raise
        return _rebase_text(outcome, str(scratch_base), str(base)), deltas


def _map_text(outcome: ActionOutcome, change: Callable[[str], str]) -> ActionOutcome:
    """Apply ``change`` to every human-facing text of an outcome."""
    return dataclasses.replace(
        outcome,
        title=change(outcome.title),
        warnings=tuple(change(text) for text in outcome.warnings),
        notes=tuple(change(text) for text in outcome.notes),
        sections=tuple(change(text) for text in outcome.sections),
        next_steps=tuple(change(text) for text in outcome.next_steps),
        next_intro=change(outcome.next_intro),
        next_outro=change(outcome.next_outro),
        failure=change(outcome.failure),
    )


def _with_project_root(outcome: ActionOutcome, label: str) -> ActionOutcome:
    return _map_text(outcome, lambda text: text.replace(PROJECT_ROOT_TOKEN, label))


def _rebase_text(outcome: ActionOutcome, scratch: str, real: str) -> ActionOutcome:
    """Point a path the action printed from the scratch copy back at the real project.

    Only the human-facing text is rewritten. File contents and diffs are left alone on
    purpose, so a generator that wrote the scratch path into a file shows up as a
    difference between a dry run and a real run instead of being hidden.
    """
    return _map_text(outcome, lambda text: text.replace(scratch, real))


def _rebase_exception(exc: BaseException, scratch: str, real: str) -> None:
    """Point the paths in a dry run's error (and its causes) back at the real project.

    The action ran on a scratch copy, so its messages name scratch paths; a dry run has
    to fail with the message a real run would give.
    """
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        current.args = tuple(
            arg.replace(scratch, real) if isinstance(arg, str) else arg
            for arg in current.args
        )
        if isinstance(current, OSError):
            for name in ("filename", "filename2", "strerror"):
                value = getattr(current, name, None)
                if isinstance(value, str):
                    setattr(current, name, value.replace(scratch, real))
        current = current.__cause__ or current.__context__


def _remove_created(directory: Path) -> None:
    """Remove a directory that did not exist before the failed action created it.

    Rollback restores only the files it snapshotted and skips ``IGNORED_DIRS`` (such as
    ``staticfiles``), so a project created from nothing would keep those. The directory
    was not there before, so everything in it was written by this run.
    """
    shutil.rmtree(directory, ignore_errors=True)
