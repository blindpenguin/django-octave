"""``django-octave add-frontend-crud`` — Vue CRUD pages for a ModelViewSet."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from django_octave.actions.add_frontend_crud import ACTION, AddFrontendCrudArgs
from django_octave.actions.runner import run_action
from django_octave.cli import app
from django_octave.commands._common import (
    DryRunOption,
    console,
    handle_errors,
    plan_renderable,
    summary_markdown,
)


@app.command("add-frontend-crud")
def add_frontend_crud_cmd(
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
        typer.Option("--force", help="Overwrite existing CRUD pages."),
    ] = False,
    fk_label: Annotated[
        list[str] | None,
        typer.Option(
            "--fk-label",
            help=(
                "Override FK dropdown label attr: FIELD=ATTR "
                "(repeatable). Default: related model __str__ / heuristic. "
                "SPA also prefers API `label` when present."
            ),
        ),
    ] = None,
    form_mode: Annotated[
        str,
        typer.Option(
            "--form-mode",
            help="Where the create and edit form opens: page (default) or modal (a dialog).",
        ),
    ] = "page",
    dry_run: DryRunOption = False,
) -> None:
    """Generate list/detail/create/edit Vue pages for a DRF ModelViewSet."""
    from django_octave.prompts.add_frontend_crud import (
        resolve_add_frontend_crud_options,
    )

    options = resolve_add_frontend_crud_options(
        app=app_name,
        model=model_name,
        path=path,
        force=force,
        fk_labels=fk_label,
    )
    with handle_errors():
        result = run_action(
            ACTION,
            AddFrontendCrudArgs(
                app=options.app,
                model=options.model,
                path=options.path,
                force=options.force,
                fk_labels=list(fk_label or []),
                form_mode=form_mode,
            ),
            dry_run=dry_run,
        )
    console.print(plan_renderable(result) if dry_run else summary_markdown(result))
