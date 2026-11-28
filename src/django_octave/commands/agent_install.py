"""``django-octave agent-install`` — set up an AI coding agent to use django-octave."""

from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Annotated

import typer
from rich.markdown import Markdown

from django_octave.actions.base import ActionResult
from django_octave.agent_install.service import install_target, parse_server_command
from django_octave.agent_install.targets import TARGETS
from django_octave.cli import app
from django_octave.commands._common import (
    DryRunOption,
    console,
    handle_errors,
    plan_renderable,
    summary_markdown,
)

_TARGET_HELP = f"The agent to set up: {', '.join(TARGETS)}."


def _summary(
    target: str,
    result: ActionResult,
    plan_notes: tuple[str, ...],
    sections: tuple[str, ...] = (),
) -> ActionResult:
    verbs = (
        *(("Created", p) for p in result.created),
        *(("Updated", p) for p in result.modified),
        *(("Already up to date:", p) for p in result.unchanged),
    )
    notes = (*(f"{verb} `{path}`" for verb, path in verbs), *plan_notes)
    return dataclasses.replace(
        result, title=f"Set up `{target}`", notes=notes, sections=sections
    )


@app.command("agent-install")
def agent_install_cmd(
    target: Annotated[
        str | None,
        typer.Option("--target", metavar="TARGET", help=_TARGET_HELP),
    ] = None,
    path: Annotated[
        Path,
        typer.Option("--path", help="Project root (default: current directory)."),
    ] = Path("."),
    user_config: Annotated[
        Path | None,
        typer.Option(
            "--user-config",
            help="A user-level config file to write too, for the agents that have one. "
            "Nothing outside the project is written without it.",
        ),
    ] = None,
    server_command: Annotated[
        str | None,
        typer.Option(
            "--server-command",
            help="The command that starts the MCP server "
            "(default: uvx --from 'django-octave\\[mcp]' django-octave-mcp).",
        ),
    ] = None,
    force: Annotated[
        bool,
        typer.Option("--force", help="Replace files that were edited or are not ours."),
    ] = False,
    dry_run: DryRunOption = False,
) -> None:
    """Set up an AI coding agent: install the django-octave skill and MCP server config."""
    if target is None:
        msg = f"Missing option '--target'. {_TARGET_HELP}"
        raise typer.BadParameter(msg)
    with handle_errors():
        root = path.expanduser().resolve()
        if not root.is_dir():
            msg = f"Project directory {root} does not exist"
            raise FileNotFoundError(msg)
        report = install_target(
            root,
            target,
            parse_server_command(server_command),
            force=force,
            dry_run=dry_run,
            user_path=user_config.expanduser().resolve() if user_config else None,
        )
    notes = report.notes
    result = _summary(report.target, report.result, notes, report.sections)
    if dry_run:
        console.print(plan_renderable(result))
        for note in notes:
            console.print(Markdown(f"- {note}"))
        for section in report.sections:
            console.print(Markdown(section))
    else:
        console.print(summary_markdown(result))
