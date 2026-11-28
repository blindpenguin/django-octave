"""``django-octave add-serializer`` — create or refresh a ModelSerializer."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from django_octave.actions.add_serializer import ACTION, AddSerializerArgs
from django_octave.actions.runner import run_action
from django_octave.cli import app
from django_octave.commands._common import (
    DryRunOption,
    console,
    handle_errors,
    plan_renderable,
    summary_markdown,
)
from django_octave.prompts.add_serializer import csv_to_list


@app.command("add-serializer")
def add_serializer_cmd(
    app_name: Annotated[
        str | None,
        typer.Argument(help="Existing app under apps/."),
    ] = None,
    model_name: Annotated[
        str | None,
        typer.Argument(help="Model class name (PascalCase)."),
    ] = None,
    fields: Annotated[
        str | None,
        typer.Option(
            "--fields", help="Comma-separated Meta.fields (default: inspected)."
        ),
    ] = None,
    read_only: Annotated[
        str | None,
        typer.Option("--read-only", help="Comma-separated read_only_fields."),
    ] = None,
    no_id: Annotated[
        bool,
        typer.Option("--no-id", help="Omit id from Meta.fields."),
    ] = False,
    nested: Annotated[
        list[str] | None,
        typer.Option(
            "--nested",
            "-n",
            help="Relation to nest read-only (repeatable). Form: field or field=ClassName.",
        ),
    ] = None,
    path: Annotated[
        Path,
        typer.Option("--path", help="Project root (default: current directory)."),
    ] = Path("."),
    force: Annotated[
        bool,
        typer.Option("--force", help="Replace an existing serializer class."),
    ] = False,
    dry_run: DryRunOption = False,
) -> None:
    """Create or refresh a DRF ModelSerializer for an existing model."""
    from django_octave.prompts.add_serializer import resolve_add_serializer_options

    options = resolve_add_serializer_options(
        app=app_name,
        model=model_name,
        fields=fields,
        read_only=read_only,
        no_id=no_id,
        nested=nested,
        path=path,
        force=force,
    )
    with handle_errors():
        result = run_action(
            ACTION,
            AddSerializerArgs(
                app=options.app,
                model=options.model,
                fields=csv_to_list(options.fields),
                read_only=csv_to_list(options.read_only),
                include_id=options.include_id,
                nested=options.nested,
                path=options.path,
                force=options.force,
            ),
            dry_run=dry_run,
        )
    console.print(plan_renderable(result) if dry_run else summary_markdown(result))
