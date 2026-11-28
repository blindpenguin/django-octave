"""``django-octave add-permission`` — create a DRF permission class."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from django_octave.actions.add_permission import ACTION, AddPermissionArgs
from django_octave.actions.runner import run_action
from django_octave.api_parts.permission_gen import PRESETS
from django_octave.cli import app
from django_octave.commands._common import (
    DryRunOption,
    console,
    err_console,
    handle_errors,
    plan_renderable,
    summary_markdown,
)


@app.command("add-permission")
def add_permission_cmd(
    app_name: Annotated[
        str | None,
        typer.Argument(help="Existing app under apps/."),
    ] = None,
    class_name: Annotated[
        str | None,
        typer.Argument(help="Permission class name (PascalCase, e.g. IsOwner)."),
    ] = None,
    preset: Annotated[
        str,
        typer.Option(
            "--preset",
            help=f"Preset: {', '.join(sorted(PRESETS))} (default: owner).",
        ),
    ] = "owner",
    owner_attr: Annotated[
        str,
        typer.Option(
            "--owner-attr",
            help="Object attribute for owner preset (default: owner).",
        ),
    ] = "owner",
    viewset: Annotated[
        str | None,
        typer.Option(
            "--viewset",
            help="Wire onto Model or ModelViewSet (sets permission_classes).",
        ),
    ] = None,
    append: Annotated[
        bool,
        typer.Option(
            "--append",
            help="With --viewset: append instead of replacing permission_classes.",
        ),
    ] = False,
    path: Annotated[
        Path,
        typer.Option("--path", help="Project root (default: current directory)."),
    ] = Path("."),
    force: Annotated[
        bool,
        typer.Option("--force", help="Replace an existing permission class."),
    ] = False,
    dry_run: DryRunOption = False,
) -> None:
    """Create or refresh a DRF BasePermission subclass in permissions.py."""
    from django_octave.prompts.add_permission import resolve_add_permission_options

    options = resolve_add_permission_options(
        app=app_name,
        class_name=class_name,
        preset=preset,
        owner_attr=owner_attr,
        viewset=viewset,
        append=append,
        path=path,
        force=force,
    )
    with handle_errors():
        result = run_action(
            ACTION,
            AddPermissionArgs(
                app=options.app,
                class_name=options.class_name,
                preset=options.preset,
                owner_attr=options.owner_attr,
                viewset=options.viewset,
                append=options.append,
                path=options.path,
                force=options.force,
            ),
            dry_run=dry_run,
        )
    for warning in result.warnings:
        err_console.print(f"[yellow]{warning}[/yellow]")
    console.print(
        plan_renderable(result)
        if dry_run
        else summary_markdown(result, show_warnings=False)
    )
