"""``django-octave add`` — scaffold a domain app with API stubs."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from django_octave.actions.add_app import ACTION, AddAppArgs
from django_octave.actions.runner import run_action
from django_octave.cli import app
from django_octave.commands._common import (
    DryRunOption,
    console,
    handle_errors,
    plan_renderable,
    summary_markdown,
)


@app.command("add")
def add_app(
    name: Annotated[
        str | None,
        typer.Argument(help="App module name (snake_case)."),
    ] = None,
    path: Annotated[
        Path,
        typer.Option(
            "--path",
            help="Project root (default: current directory).",
        ),
    ] = Path("."),
    force: Annotated[
        bool,
        typer.Option(
            "--force",
            help="Replace an existing apps/<name> directory.",
        ),
    ] = False,
    model: Annotated[
        str | None,
        typer.Option(
            "--model",
            "-m",
            help="Starter model class name (PascalCase). Default: derived from app name.",
        ),
    ] = None,
    dry_run: DryRunOption = False,
) -> None:
    """Add a domain app with DRF API stubs under apps/."""
    from django_octave.prompts.add_app import resolve_add_app_options

    options = resolve_add_app_options(name=name, path=path, force=force, model=model)
    with handle_errors():
        result = run_action(
            ACTION,
            AddAppArgs(
                name=options.name,
                path=options.path,
                force=options.force,
                model=options.model,
            ),
            dry_run=dry_run,
        )
    console.print(plan_renderable(result) if dry_run else summary_markdown(result))
