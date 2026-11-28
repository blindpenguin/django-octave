"""``django-octave add-frontend`` — Vue + Nuxt UI SPA shell."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from django_octave.actions.add_frontend import ACTION, AddFrontendArgs
from django_octave.actions.runner import run_action
from django_octave.cli import app
from django_octave.commands._common import (
    DryRunOption,
    console,
    exit_if_failed,
    handle_errors,
    plan_renderable,
    summary_markdown,
)


@app.command("add-frontend")
def add_frontend_cmd(
    path: Annotated[
        Path,
        typer.Option("--path", help="Project root (default: current directory)."),
    ] = Path("."),
    register: Annotated[
        bool | None,
        typer.Option(
            "--register/--no-register",
            help="Include signup page + registration API (prompted if omitted).",
        ),
    ] = None,
    crud: Annotated[
        bool | None,
        typer.Option(
            "--crud/--no-crud",
            help="Generate Vue CRUD pages for all ModelViewSets (prompted if omitted).",
        ),
    ] = None,
    force: Annotated[
        bool,
        typer.Option("--force", help="Refresh frontend even if already present."),
    ] = False,
    form_mode: Annotated[
        str,
        typer.Option(
            "--form-mode",
            help="With --crud: where the create and edit form opens: page (default) or modal (a dialog).",
        ),
    ] = "page",
    locale: Annotated[
        str | None,
        typer.Option(
            "--locale",
            help=(
                "Languages of the frontend, comma-separated, the first is the fallback "
                "(default: en; prompted when omitted). English and German come "
                "translated, other languages get English placeholders."
            ),
        ),
    ] = None,
    dry_run: DryRunOption = False,
) -> None:
    """Scaffold a Vue 3 + Vite + Nuxt UI frontend wired to JWT auth."""
    from django_octave.prompts.add_frontend import resolve_add_frontend_options

    options = resolve_add_frontend_options(
        path=path,
        register=register,
        crud=crud,
        force=force,
        locale=locale,
    )
    with handle_errors():
        result = run_action(
            ACTION,
            AddFrontendArgs(
                path=options.path,
                register=options.register,
                crud=options.crud,
                force=options.force,
                locale=options.locale,
                form_mode=form_mode,
            ),
            dry_run=dry_run,
        )
    exit_if_failed(result)
    console.print(plan_renderable(result) if dry_run else summary_markdown(result))
