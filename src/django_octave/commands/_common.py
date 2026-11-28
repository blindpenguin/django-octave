"""Plumbing shared by the command modules.

Not a command itself (the leading underscore keeps it out of command discovery): the
consoles, the "print the error and exit 1" handler, the ``--dry-run`` option, and the
printing of an action's result (the summary after a run, the plan after a dry run).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

import typer
from rich.console import Console, Group
from rich.markdown import Markdown
from rich.syntax import Syntax

from django_octave.actions.base import ActionResult
from django_octave.errors import EXPECTED_ERRORS
from django_octave.targets import ModelTarget, Target, resolve_target

__all__ = [
    "DryRunOption",
    "ModelTarget",
    "Target",
    "console",
    "err_console",
    "handle_errors",
    "plan_renderable",
    "resolve_target",
    "summary_markdown",
]

DryRunOption = Annotated[
    bool,
    typer.Option(
        "--dry-run",
        help="Show what would change and write nothing.",
    ),
]
"""The ``--dry-run`` flag every generating command shares."""

err_console = Console(stderr=True)
console = Console()


@contextmanager
def handle_errors(prefix: str | None = None) -> Iterator[None]:
    """Print an expected failure in red to stderr and exit with code 1.

    With ``prefix`` the message reads ``<prefix>: <error>`` (for a later step of a
    command, such as ``CRUD generation failed``). Only the failures a user can cause
    are handled; anything else is a bug and keeps its traceback.
    """
    try:
        yield
    except EXPECTED_ERRORS as exc:
        message = f"{prefix}: {exc}" if prefix else str(exc)
        err_console.print(f"[red]{message}[/red]")
        raise typer.Exit(code=1) from exc


def exit_if_failed(result: ActionResult) -> None:
    """Print a partial failure in red and exit 1, as ``handle_errors`` would have.

    An action reports a failing later step in ``failure`` (the earlier steps were kept)
    instead of raising, so nothing is rolled back; the command still has to fail.
    """
    if result.failure:
        err_console.print(f"[red]{result.failure}[/red]")
        raise typer.Exit(code=1)


def summary_markdown(
    result: ActionResult,
    *,
    next_heading: str = "Next steps",
    show_warnings: bool = True,
) -> Markdown:
    """The Markdown summary a command prints after a successful action.

    Title, the warnings (their own paragraph, unless ``show_warnings`` is off because
    the command prints them elsewhere), one bullet per note, each section, then the
    follow-up commands in a ``bash`` block under ``next_heading``, preceded by the
    intro sentence and followed by the outro text when the action gave them.
    """
    lines = [f"# {result.title}", ""]
    if result.warnings and show_warnings:
        lines += [*[f"- {warning}" for warning in result.warnings], ""]
    lines += [*[f"- {note}" for note in result.notes], ""]
    for section in result.sections:
        lines += [section, ""]
    if result.next_steps:
        lines += [f"## {next_heading}", ""]
        if result.next_intro:
            lines += [result.next_intro, ""]
        lines += ["```bash", *result.next_steps, "```", ""]
        if result.next_outro:
            lines += [result.next_outro, ""]
    return Markdown("\n".join(lines))


def _added_lines(diff: str) -> int:
    return sum(
        1
        for line in diff.splitlines()
        if line.startswith("+") and not line.startswith("+++")
    )


def plan_renderable(result: ActionResult) -> Group:
    """What ``--dry-run`` prints: the files a real run would touch, and the changes.

    Files that would be created are listed with their size, not their whole content
    (``new`` creates dozens); modified and deleted files come with their unified diff.
    The MCP tools return every diff in full.
    """
    lines = ["# Dry run", "", "Nothing was written."]
    groups = (
        ("Would create", result.created),
        ("Would modify", result.modified),
        ("Would delete", result.deleted),
        ("Would rewrite without changing", result.unchanged),
    )
    if not any(paths for _, paths in groups):
        lines += ["", "A real run would not change any file."]
    for label, paths in groups:
        if not paths:
            continue
        lines += ["", f"## {label} ({len(paths)})", ""]
        for path in paths:
            size = ""
            if label == "Would create" and path in result.diffs:
                size = f" (+{_added_lines(result.diffs[path])} lines)"
            lines.append(f"- `{path}`{size}")
    parts: list[Markdown | Syntax] = [Markdown("\n".join(lines))]
    for path in (*result.modified, *result.deleted):
        if path in result.diffs:
            parts.append(Syntax(result.diffs[path], "diff", word_wrap=True))
    return Group(*parts)
