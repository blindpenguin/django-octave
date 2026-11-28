"""Shared types of the action layer.

An :class:`Action` couples a command's name and arguments with the function that does
the work. ``run`` returns an :class:`ActionOutcome` (notes and follow-up commands);
``run_action`` turns it into an :class:`ActionResult` that also lists the files that
changed. Nothing here imports Typer, Rich or the MCP SDK.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import MISSING, dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any, NotRequired, TypedDict

from django_octave.errors import MissingArgumentError

PROJECT_ROOT_TOKEN = "{project_root}"
"""Placeholder an action puts in its text for the project directory.

``run_action`` replaces it with the real path (CLI) or a caller-chosen label (MCP), so
an action never prints the path it was given, which is a scratch copy in a dry run.
"""


PROJECT_PATH_HELP = (
    "Project root. A relative path resolves against the root the tool runs in "
    "(default: that root)."
)
"""Description of every action's ``path`` argument, worded for tool callers."""


def require_arguments(args: object, *names: str) -> None:
    """Raise :class:`MissingArgumentError` naming every empty required argument."""
    missing = [name for name in names if not getattr(args, name)]
    if missing:
        msg = f"Missing required arguments: {', '.join(missing)}"
        raise MissingArgumentError(msg)


def arg_field(
    description: str,
    *,
    default: object = MISSING,
    default_factory: Callable[[], object] | None = None,
) -> Any:  # dataclasses.field() is typed Any so it fits every field type
    """A dataclass field that carries its help text for schema generation.

    The description becomes the property description of the tool schema, so it should
    read like the CLI option help it mirrors.
    """
    metadata = {"description": description}
    if default_factory is not None:
        return field(default_factory=default_factory, metadata=metadata)
    if default is not MISSING:
        return field(default=default, metadata=metadata)
    return field(metadata=metadata)


class FileChange(StrEnum):
    """What happened to one file during an action."""

    CREATED = "created"
    MODIFIED = "modified"
    DELETED = "deleted"
    REWRITTEN_SAME = "unchanged"
    """Written again with identical bytes (detected by mtime; best effort)."""


@dataclass(frozen=True, slots=True)
class FileDelta:
    """One changed file; ``diff`` is a unified diff, or a marker for binary files."""

    path: str
    change: FileChange
    diff: str | None = None


@dataclass(frozen=True, slots=True)
class ActionOutcome:
    """What an action's ``run`` returns: text for the user, not file lists.

    ``title`` heads the CLI summary. ``notes`` are one-line facts (the CLI shows them
    as bullets). ``sections`` are longer Markdown blocks that start with a ``## ``
    heading. ``{project_root}`` in any of them is replaced with the real project.
    """

    title: str = ""
    warnings: tuple[str, ...] = ()
    """Heads-up lines shown before the notes (for example, a skipped optional step)."""
    notes: tuple[str, ...] = ()
    sections: tuple[str, ...] = ()
    next_steps: tuple[str, ...] = ()
    """Commands to run afterwards, as text; nothing here is ever run for the user."""
    next_intro: str = ""
    """A sentence shown just above the next-step commands, when they need context."""
    next_outro: str = ""
    """Text shown after the next-step commands (more advice, or a second block)."""
    failure: str = ""
    """Set when a later step failed after earlier ones were kept; the message to show.

    An action raises when everything should be undone. It sets ``failure`` when part of
    the work is worth keeping, as in ``add-frontend`` whose CRUD step undoes only itself.
    """


class ActionResultDict(TypedDict):
    """The JSON shape of an :class:`ActionResult` (the MCP structured content)."""

    ok: bool
    dry_run: bool
    created: list[str]
    modified: list[str]
    unchanged: list[str]
    deleted: list[str]
    diffs: dict[str, str]
    notes: list[str]
    next_steps: list[str]
    failure: NotRequired[str]
    """Only present when a later step failed and the earlier ones were kept."""


@dataclass(frozen=True, slots=True)
class ActionResult:
    """The full outcome of a (real or dry) run, ready to print or send as JSON."""

    ok: bool
    dry_run: bool
    created: tuple[str, ...] = ()
    modified: tuple[str, ...] = ()
    unchanged: tuple[str, ...] = ()
    deleted: tuple[str, ...] = ()
    diffs: dict[str, str] = field(default_factory=dict)
    notes: tuple[str, ...] = ()
    next_steps: tuple[str, ...] = ()
    title: str = ""
    sections: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    next_intro: str = ""
    next_outro: str = ""
    failure: str = ""

    @classmethod
    def from_deltas(
        cls,
        deltas: Iterable[FileDelta],
        *,
        dry_run: bool,
        outcome: ActionOutcome | None = None,
    ) -> ActionResult:
        """Group ``deltas`` by kind (each list sorted) and attach the outcome text."""
        by_kind: dict[FileChange, list[str]] = {kind: [] for kind in FileChange}
        diffs: dict[str, str] = {}
        for delta in deltas:
            by_kind[delta.change].append(delta.path)
            if delta.diff is not None:
                diffs[delta.path] = delta.diff
        outcome = outcome or ActionOutcome()
        return cls(
            ok=not outcome.failure,
            dry_run=dry_run,
            created=tuple(sorted(by_kind[FileChange.CREATED])),
            modified=tuple(sorted(by_kind[FileChange.MODIFIED])),
            unchanged=tuple(sorted(by_kind[FileChange.REWRITTEN_SAME])),
            deleted=tuple(sorted(by_kind[FileChange.DELETED])),
            diffs=dict(sorted(diffs.items())),
            notes=outcome.notes,
            next_steps=outcome.next_steps,
            title=outcome.title,
            sections=outcome.sections,
            warnings=outcome.warnings,
            next_intro=outcome.next_intro,
            next_outro=outcome.next_outro,
            failure=outcome.failure,
        )

    def to_dict(self) -> ActionResultDict:
        """The wire format of design.md 'Data Models' (plain JSON types only).

        ``notes`` carries the warnings, the one-line notes, the longer sections and the
        next-steps intro and outro, so a client reads everything the CLI would have
        printed; the title stays CLI-only. ``failure`` appears only when set.
        """
        data: ActionResultDict = {
            "ok": self.ok,
            "dry_run": self.dry_run,
            "created": list(self.created),
            "modified": list(self.modified),
            "unchanged": list(self.unchanged),
            "deleted": list(self.deleted),
            "diffs": dict(self.diffs),
            "notes": [
                *self.warnings,
                *self.notes,
                *self.sections,
                *([self.next_intro] if self.next_intro else []),
                *([self.next_outro] if self.next_outro else []),
            ],
            "next_steps": list(self.next_steps),
        }
        if self.failure:
            data["failure"] = self.failure
        return data


@dataclass(frozen=True, slots=True)
class Query:
    """A read-only tool: it inspects a project or the generator and changes nothing.

    ``run`` returns plain JSON data (not file changes), so a query is not an
    :class:`Action`. It is listed next to the actions wherever the tools are listed
    (the MCP server, ``agent-schema``), but has no CLI command and no ``dry_run``.
    """

    name: str
    summary: str
    args: type
    run: Callable[[Any], Mapping[str, object]]
    writes: bool = False


@dataclass(frozen=True, slots=True)
class Action:
    """One generator command as data.

    ``name`` is the tool name (``add_model``). The CLI command defaults to the same
    name with dashes; ``command`` overrides it where they differ (``new_project`` is
    ``new``, ``add_app`` is ``add``).
    """

    name: str
    summary: str
    args: type
    run: Callable[[Any], ActionOutcome]
    writes: bool = True
    force_field: str | None = None
    command: str = ""
    target: Callable[[Any], Path] | None = None
    """Directory whose files the action changes, when it is not ``args.path`` itself.

    ``new`` creates ``args.path / args.name``. The directory must lie inside
    ``args.path``; it does not have to exist yet.
    """

    @property
    def cli_name(self) -> str:
        return self.command or self.name.replace("_", "-")
