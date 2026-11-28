"""``django-octave add-viewset`` — create or refresh a ModelViewSet + router."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from django_octave.actions.add_viewset import ACTION, AddViewSetArgs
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


@app.command("add-viewset")
def add_viewset_cmd(
    app_name: Annotated[
        str | None,
        typer.Argument(help="Existing app under apps/."),
    ] = None,
    model_name: Annotated[
        str | None,
        typer.Argument(help="Model class name (PascalCase)."),
    ] = None,
    permission: Annotated[
        str,
        typer.Option(
            "--permission",
            help=(
                "Permission class: IsAuthenticated, AllowAny, IsAdminUser, "
                "or a class in apps.<app>.permissions."
            ),
        ),
    ] = "IsAuthenticated",
    filter_fields: Annotated[
        str | None,
        typer.Option("--filter", help="Comma-separated filterset_fields."),
    ] = None,
    search: Annotated[
        str | None,
        typer.Option("--search", help="Comma-separated search_fields."),
    ] = None,
    ordering: Annotated[
        str | None,
        typer.Option("--ordering", help="Comma-separated ordering_fields."),
    ] = None,
    tag: Annotated[
        str | None,
        typer.Option("--tag", help="Spectacular tag (default: snake_case model)."),
    ] = None,
    path: Annotated[
        Path,
        typer.Option("--path", help="Project root (default: current directory)."),
    ] = Path("."),
    force: Annotated[
        bool,
        typer.Option("--force", help="Replace an existing viewset class."),
    ] = False,
    dry_run: DryRunOption = False,
) -> None:
    """Create or refresh a DRF ModelViewSet and ensure router registration."""
    from django_octave.prompts.add_viewset import resolve_add_viewset_options

    options = resolve_add_viewset_options(
        app=app_name,
        model=model_name,
        permission=permission,
        filters=filter_fields,
        search=search,
        ordering=ordering,
        tag=tag,
        path=path,
        force=force,
    )
    with handle_errors():
        result = run_action(
            ACTION,
            AddViewSetArgs(
                app=options.app,
                model=options.model,
                permission=options.permission,
                filters=csv_to_list(options.filters),
                search=csv_to_list(options.search),
                ordering=csv_to_list(options.ordering),
                tag=options.tag,
                path=options.path,
                force=options.force,
            ),
            dry_run=dry_run,
        )
    console.print(plan_renderable(result) if dry_run else summary_markdown(result))
