"""Set up one agent in a project: the code behind ``agent-install`` and ``new --agent``.

The command line, the action layer and ``new`` all go through here, so a target is
planned, applied and recorded the same way wherever it is asked for.
"""

from __future__ import annotations

import shlex
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from django_octave.actions.base import ActionResult
from django_octave.agent_install.apply import apply_plan
from django_octave.agent_install.base import DEFAULT_SERVER_COMMAND, InstallOptions
from django_octave.agent_install.edits import InstallError
from django_octave.agent_install.targets import TARGETS, get_target
from django_octave.project.marker import MarkerError, update_agents


@dataclass(frozen=True, slots=True)
class TargetReport:
    """What setting up one target did, and what the user should be told."""

    target: str
    """The canonical name of the target."""

    result: ActionResult
    notes: tuple[str, ...] = ()
    sections: tuple[str, ...] = ()


def resolve_agents(names: Sequence[str]) -> tuple[str, ...]:
    """Canonical target names for ``names``: aliases resolved, duplicates dropped, sorted.

    Raises :class:`~django_octave.agent_install.targets.UnknownTargetError` (naming the
    known targets) for a name that is not a target, before anything is written.
    """
    return tuple(sorted({get_target(name).name for name in names}))


def parse_server_command(raw: str | None) -> tuple[str, ...]:
    """The command that starts the MCP server: ``raw`` split like a shell, or the default."""
    if raw is None:
        return DEFAULT_SERVER_COMMAND
    parts = tuple(shlex.split(raw))
    if not parts:
        msg = (
            "--server-command is empty; give the command that starts django-octave-mcp"
        )
        raise InstallError(msg)
    return parts


def known_targets() -> str:
    """The target names for help texts and messages."""
    return ", ".join(TARGETS)


def install_target(
    root: Path,
    name: str,
    server_command: tuple[str, ...] = DEFAULT_SERVER_COMMAND,
    *,
    force: bool = False,
    dry_run: bool = False,
    user_path: Path | None = None,
) -> TargetReport:
    """Plan and apply one target inside ``root``; record it in the project's marker.

    Only files inside the project are written, unless the caller passes ``user_path`` (a
    user-level config file; ``agent-install --user-config`` does, ``new`` never does). The marker is updated only for a real run, only when the project has one, and a
    marker that cannot be read is reported in the notes instead of failing the install
    (the files are already written by then).
    """
    target = get_target(name)
    options = InstallOptions(
        target=target.name,
        root=root,
        dry_run=dry_run,
        force=force,
        user_path=user_path,
        server_command=server_command,
    )
    plan = target.plan(options)
    notes = plan.notes
    if target.alias_note and name.strip().lower() != target.name:
        notes = (
            target.alias_note.format(typed=name.strip(), name=target.name),
            *notes,
        )
    result = apply_plan(plan.files, root=root, dry_run=dry_run, force=force)
    if not dry_run:
        try:
            update_agents(root, [target.name])
        except MarkerError as exc:
            notes = (*notes, f"Could not record the agent in .octave.toml: {exc}")
    return TargetReport(
        target=target.name, result=result, notes=notes, sections=plan.sections
    )
