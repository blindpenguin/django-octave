"""``django-octave add-celery`` — wire Celery + Redis into a project."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from django_octave.actions.add_celery import ACTION, AddCeleryArgs
from django_octave.actions.runner import run_action
from django_octave.cli import app
from django_octave.commands._common import (
    DryRunOption,
    console,
    handle_errors,
    plan_renderable,
    summary_markdown,
)


@app.command("add-celery")
def add_celery_cmd(
    path: Annotated[
        Path,
        typer.Option("--path", help="Project root (default: current directory)."),
    ] = Path("."),
    force: Annotated[
        bool,
        typer.Option("--force", help="Refresh Celery wiring even if already present."),
    ] = False,
    dry_run: DryRunOption = False,
) -> None:
    """Configure Celery, Redis broker settings, and optional Compose services."""
    from django_octave.prompts.add_celery import resolve_add_celery_options

    options = resolve_add_celery_options(path=path, force=force)
    with handle_errors():
        result = run_action(
            ACTION,
            AddCeleryArgs(path=options.path, force=options.force),
            dry_run=dry_run,
        )
    console.print(plan_renderable(result) if dry_run else summary_markdown(result))
