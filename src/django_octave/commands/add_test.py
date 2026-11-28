"""``django-octave add-test`` — scaffold factories and pytest stubs."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from django_octave.actions.add_test import ACTION, AddTestArgs
from django_octave.actions.runner import run_action
from django_octave.cli import app
from django_octave.commands._common import (
    DryRunOption,
    console,
    handle_errors,
    plan_renderable,
    summary_markdown,
)


@app.command("add-test")
def add_test_cmd(
    app_name: Annotated[
        str | None,
        typer.Argument(help="Existing app under apps/."),
    ] = None,
    model_name: Annotated[
        str | None,
        typer.Argument(help="Model class name (PascalCase)."),
    ] = None,
    path: Annotated[
        Path,
        typer.Option("--path", help="Project root (default: current directory)."),
    ] = Path("."),
    force: Annotated[
        bool,
        typer.Option(
            "--force", help="Replace existing factory/test files for this model."
        ),
    ] = False,
    dry_run: DryRunOption = False,
) -> None:
    """Create factory-boy factory and pytest stubs for a model."""
    from django_octave.prompts.add_test import resolve_add_test_options

    options = resolve_add_test_options(
        app=app_name,
        model=model_name,
        path=path,
        force=force,
    )
    with handle_errors():
        result = run_action(
            ACTION,
            AddTestArgs(
                app=options.app,
                model=options.model,
                path=options.path,
                force=options.force,
            ),
            dry_run=dry_run,
        )
    console.print(
        plan_renderable(result)
        if dry_run
        else summary_markdown(result, next_heading="Run")
    )
