"""``django-octave add-model`` — add a model with fields and sync API stubs."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from django_octave.actions.add_model import ACTION, AddModelArgs
from django_octave.actions.runner import run_action
from django_octave.cli import app
from django_octave.commands._common import (
    DryRunOption,
    console,
    handle_errors,
    plan_renderable,
    summary_markdown,
)
from django_octave.fields.parser import split_compact_fields


@app.command("add-model")
def add_model_cmd(
    app_name: Annotated[
        str | None,
        typer.Argument(help="Existing app under apps/."),
    ] = None,
    model_name: Annotated[
        str | None,
        typer.Argument(help="Model class name (PascalCase)."),
    ] = None,
    field: Annotated[
        list[str] | None,
        typer.Option(
            "--field",
            "-f",
            help="Field as name:type[:options]. Repeatable. Default: name:char:max=255.",
        ),
    ] = None,
    fields: Annotated[
        str | None,
        typer.Option(
            "--fields",
            help=(
                "Compact comma-separated field specs "
                "(e.g. title:char:max=200,published:bool). "
                "May be combined with repeatable --field."
            ),
        ),
    ] = None,
    path: Annotated[
        Path,
        typer.Option("--path", help="Project root (default: current directory)."),
    ] = Path("."),
    force: Annotated[
        bool,
        typer.Option("--force", help="Replace an existing model and its stubs."),
    ] = False,
    dry_run: DryRunOption = False,
) -> None:
    """Add a Django model with fields and keep API stubs in sync."""
    from django_octave.prompts.add_model import resolve_add_model_options

    merged_fields = list(field or [])
    if fields is not None:
        merged_fields.extend(split_compact_fields(fields))

    options = resolve_add_model_options(
        app=app_name,
        model=model_name,
        fields=merged_fields,
        path=path,
        force=force,
    )
    with handle_errors():
        result = run_action(
            ACTION,
            AddModelArgs(
                app=options.app,
                model=options.model,
                fields=options.fields,
                path=options.path,
                force=options.force,
            ),
            dry_run=dry_run,
        )
    console.print(plan_renderable(result) if dry_run else summary_markdown(result))
