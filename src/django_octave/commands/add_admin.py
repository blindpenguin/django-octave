"""``django-octave add-admin`` — create or refresh a ModelAdmin."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from django_octave.actions.add_admin import ACTION, AddAdminArgs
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


@app.command("add-admin")
def add_admin_cmd(
    app_name: Annotated[
        str | None,
        typer.Argument(help="Existing app under apps/."),
    ] = None,
    model_name: Annotated[
        str | None,
        typer.Argument(help="Model class name (PascalCase)."),
    ] = None,
    list_display: Annotated[
        str | None,
        typer.Option(
            "--list-display",
            help="Comma-separated list_display (default: inspected heuristic).",
        ),
    ] = None,
    search: Annotated[
        str | None,
        typer.Option("--search", help="Comma-separated search_fields."),
    ] = None,
    list_filter: Annotated[
        str | None,
        typer.Option("--filter", help="Comma-separated list_filter."),
    ] = None,
    ordering: Annotated[
        str | None,
        typer.Option("--ordering", help="Comma-separated ModelAdmin.ordering."),
    ] = None,
    no_date_hierarchy: Annotated[
        bool,
        typer.Option(
            "--no-date-hierarchy",
            help="Omit date_hierarchy even when timestamps exist.",
        ),
    ] = False,
    path: Annotated[
        Path,
        typer.Option("--path", help="Project root (default: current directory)."),
    ] = Path("."),
    force: Annotated[
        bool,
        typer.Option("--force", help="Replace an existing ModelAdmin class."),
    ] = False,
    dry_run: DryRunOption = False,
) -> None:
    """Create or refresh a Django ModelAdmin for an existing model."""
    from django_octave.prompts.add_admin import resolve_add_admin_options

    options = resolve_add_admin_options(
        app=app_name,
        model=model_name,
        list_display=list_display,
        search=search,
        list_filter=list_filter,
        ordering=ordering,
        no_date_hierarchy=no_date_hierarchy,
        path=path,
        force=force,
    )
    with handle_errors():
        result = run_action(
            ACTION,
            AddAdminArgs(
                app=options.app,
                model=options.model,
                list_display=csv_to_list(options.list_display),
                search=csv_to_list(options.search),
                list_filter=csv_to_list(options.list_filter),
                ordering=csv_to_list(options.ordering),
                date_hierarchy=options.date_hierarchy,
                path=options.path,
                force=options.force,
            ),
            dry_run=dry_run,
        )
    console.print(plan_renderable(result) if dry_run else summary_markdown(result))
