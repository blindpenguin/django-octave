"""`django-octave new` — create an opinionated Django REST API project."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from rich.markup import escape

from django_octave.actions.new_project import ACTION, NewProjectArgs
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
from django_octave.options import DatabaseChoice


@app.command("new")
def new_project(
    name: Annotated[
        str | None,
        typer.Argument(help="Project directory name."),
    ] = None,
    path: Annotated[
        Path,
        typer.Option(
            "--path",
            help="Parent directory for the project (default: current directory).",
        ),
    ] = Path("."),
    database: Annotated[
        DatabaseChoice | None,
        typer.Option(
            "--database",
            "-d",
            help="Database backend.",
            case_sensitive=False,
        ),
    ] = None,
    docker: Annotated[
        bool | None,
        typer.Option(
            "--docker/--no-docker",
            help="Include Dockerfile and Compose files for dev and prod.",
        ),
    ] = None,
    multitenancy: Annotated[
        bool | None,
        typer.Option(
            "--multitenancy/--no-multitenancy",
            help="Enable first-party row-level multitenancy.",
        ),
    ] = None,
    frontend: Annotated[
        bool | None,
        typer.Option(
            "--frontend/--no-frontend",
            help="Scaffold Vue + Nuxt UI frontend after create.",
        ),
    ] = None,
    register: Annotated[
        bool | None,
        typer.Option(
            "--register/--no-register",
            help="With --frontend: include signup page + registration API.",
        ),
    ] = None,
    crud: Annotated[
        bool | None,
        typer.Option(
            "--crud/--no-crud",
            help="With --frontend: generate Vue CRUD for all ModelViewSets.",
        ),
    ] = None,
    force: Annotated[
        bool,
        typer.Option(
            "--force",
            help=(
                "Generate into a non-empty directory: generated files are overwritten, "
                "everything else is kept."
            ),
        ),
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
                "Languages, comma-separated, the first is the fallback (default: en; "
                "prompted with --frontend when omitted). English and German come "
                "translated, other languages get English placeholders."
            ),
        ),
    ] = None,
    celery: Annotated[
        bool,
        typer.Option(
            "--celery/--no-celery",
            help="Wire Celery + Redis after project create (default: off).",
        ),
    ] = False,
    agent: Annotated[
        list[str] | None,
        typer.Option(
            "--agent",
            metavar="TARGET",
            help=(
                "Set up an AI coding agent in the project, as agent-install does "
                "(repeatable; see agent-install for the targets). Default: none; "
                "prompted in a terminal when omitted."
            ),
        ),
    ] = None,
    agent_server_command: Annotated[
        str | None,
        typer.Option(
            "--agent-server-command",
            help=(
                "With --agent: the command that starts the MCP server "
                "(default: uvx --from 'django-octave\\[mcp]' django-octave-mcp)."
            ),
        ),
    ] = None,
    dry_run: DryRunOption = False,
) -> None:
    """Create a production-ready Django REST API project."""
    from django_octave.prompts.new_project import resolve_new_project_options

    options = resolve_new_project_options(
        name=name,
        path=path,
        database=database,
        docker=docker,
        multitenancy=multitenancy,
        frontend=frontend,
        register=register,
        crud=crud,
        force=force,
        locale=locale,
        agents=agent,
        agent_server_command=agent_server_command,
    )
    with handle_errors():
        result = run_action(
            ACTION,
            NewProjectArgs(
                name=options.name,
                path=options.path,
                database=options.database,
                docker=options.docker,
                multitenancy=options.multitenancy,
                frontend=options.frontend,
                register=options.register,
                crud=options.crud,
                force=options.force,
                celery=celery,
                locale=options.locale,
                form_mode=form_mode,
                agents=list(options.agents),
                agent_server_command=options.agent_server_command,
            ),
            dry_run=dry_run,
        )
    for warning in result.warnings:
        console.print(f"[yellow]{escape(warning)}[/yellow]")
    exit_if_failed(result)
    console.print(
        plan_renderable(result)
        if dry_run
        else summary_markdown(result, show_warnings=False)
    )
