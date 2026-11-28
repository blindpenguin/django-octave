"""``django-octave doctor`` (also ``check``) — look at a project and say what is wrong."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer

from django_octave.cli import app
from django_octave.commands._common import console
from django_octave.doctor import diagnose
from django_octave.doctor.render import print_report


def doctor_cmd(
    path: Annotated[
        Path,
        typer.Option("--path", help="Project root (default: current directory)."),
    ] = Path("."),
    strict: Annotated[
        bool,
        typer.Option(
            "--strict",
            help="Also exit with status 1 when there are warnings (default: errors only).",
        ),
    ] = False,
    as_json: Annotated[
        bool,
        typer.Option("--json", help="Print the report as JSON and nothing else."),
    ] = False,
) -> None:
    """Check a project's structure by reading its files (changes nothing, runs no code)."""
    root = path.expanduser().resolve()
    if not root.is_dir():
        msg = f"Project path is not a directory: {root}"
        raise typer.BadParameter(msg)
    report = diagnose(root, strict=strict)
    if as_json:
        typer.echo(json.dumps(report.as_dict(), indent=2, ensure_ascii=False))
    else:
        print_report(report, console)
    if not report.ok:
        raise typer.Exit(code=1)


app.command("doctor")(doctor_cmd)
app.command("check", hidden=True)(doctor_cmd)
