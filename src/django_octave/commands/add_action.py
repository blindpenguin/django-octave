"""``django-octave add-action`` — inject a DRF ``@action`` onto a viewset."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from django_octave.actions.add_action import ACTION, AddActionArgs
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


@app.command("add-action")
def add_action_cmd(
    app_name: Annotated[
        str | None,
        typer.Argument(help="Existing app under apps/."),
    ] = None,
    viewset: Annotated[
        str | None,
        typer.Argument(help="Model or ModelViewSet class name."),
    ] = None,
    action_name: Annotated[
        str | None,
        typer.Argument(help="Action method name (snake_case)."),
    ] = None,
    detail: Annotated[
        bool,
        typer.Option("--detail/--list", help="Detail (pk) vs collection action."),
    ] = True,
    methods: Annotated[
        str | None,
        typer.Option(
            "--methods",
            help="Comma-separated HTTP methods (default: post detail / get list).",
        ),
    ] = None,
    url_path: Annotated[
        str | None,
        typer.Option("--url-path", help="Optional @action url_path."),
    ] = None,
    url_name: Annotated[
        str | None,
        typer.Option("--url-name", help="Optional @action url_name."),
    ] = None,
    permission: Annotated[
        str | None,
        typer.Option(
            "--permission",
            help="Optional per-action permission (stock or apps.<app>.permissions).",
        ),
    ] = None,
    serializer: Annotated[
        str | None,
        typer.Option(
            "--serializer",
            help="Optional serializer_class (must exist in serializers.py).",
        ),
    ] = None,
    tag: Annotated[
        str | None,
        typer.Option("--tag", help="Spectacular tag (default: detect or snake)."),
    ] = None,
    path: Annotated[
        Path,
        typer.Option("--path", help="Project root (default: current directory)."),
    ] = Path("."),
    force: Annotated[
        bool,
        typer.Option("--force", help="Replace an existing action method."),
    ] = False,
    dry_run: DryRunOption = False,
) -> None:
    """Add a DRF @action stub to an existing ModelViewSet."""
    from django_octave.prompts.add_action import resolve_add_action_options

    options = resolve_add_action_options(
        app=app_name,
        viewset=viewset,
        action_name=action_name,
        detail=detail,
        list_action=not detail,
        methods=methods,
        url_path=url_path,
        url_name=url_name,
        permission=permission,
        serializer=serializer,
        tag=tag,
        path=path,
        force=force,
    )
    with handle_errors():
        result = run_action(
            ACTION,
            AddActionArgs(
                app=options.app,
                viewset=options.viewset,
                action_name=options.action_name,
                detail=options.detail,
                methods=csv_to_list(options.methods),
                url_path=options.url_path,
                url_name=options.url_name,
                permission=options.permission,
                serializer=options.serializer,
                tag=options.tag,
                path=options.path,
                force=options.force,
            ),
            dry_run=dry_run,
        )
    console.print(plan_renderable(result) if dry_run else summary_markdown(result))
