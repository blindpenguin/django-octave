"""``add_app``: add a domain app with DRF API stubs under apps/."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from django_octave.actions.base import (
    PROJECT_PATH_HELP,
    PROJECT_ROOT_TOKEN,
    Action,
    ActionOutcome,
    arg_field,
    require_arguments,
)
from django_octave.project.compose import database_start_steps
from django_octave.project.detect import detect_project
from django_octave.project.patch import patch_installed_apps, patch_urls
from django_octave.rendering.app_context import AppContext
from django_octave.rendering.app_writer import render_app


@dataclass(frozen=True, slots=True)
class AddAppArgs:
    name: str = arg_field("App module name (snake_case).")
    path: Path = arg_field(PROJECT_PATH_HELP, default=Path("."))
    force: bool = arg_field("Replace an existing apps/<name> directory.", default=False)
    model: str | None = arg_field(
        "Starter model class name (PascalCase). Default: derived from app name.",
        default=None,
    )


def run(args: AddAppArgs) -> ActionOutcome:
    require_arguments(args, "name")
    project = detect_project(args.path)
    ctx = AppContext.build(
        project=project,
        raw_name=args.name,
        force=args.force,
        model_name=args.model,
    )
    # The runner makes this all or nothing: a refused patch leaves no half-added app.
    render_app(ctx)
    patch_installed_apps(ctx.settings_base, ctx.installed_app)
    patch_urls(ctx.urls_path, ctx.app_name)
    return ActionOutcome(
        title=f"Added `apps.{ctx.app_name}`",
        notes=(
            f"Model: `{ctx.model_name}`",
            f"API: `/{ctx.api_mount}`",
            "Registered in `INSTALLED_APPS`",
        ),
        next_steps=(
            f"cd {PROJECT_ROOT_TOKEN}",
            f"uv run python manage.py makemigrations {ctx.app_name}",
            *database_start_steps(project.root),
            "uv run python manage.py migrate",
        ),
    )


ACTION = Action(
    name="add_app",
    summary="Add a domain app with DRF API stubs under apps/.",
    args=AddAppArgs,
    run=run,
    force_field="force",
    command="add",
)
