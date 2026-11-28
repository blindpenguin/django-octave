"""``django-octave add-task`` — create a Celery ``@shared_task`` stub."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from django_octave.actions.add_task import ACTION, AddTaskArgs
from django_octave.actions.runner import run_action
from django_octave.cli import app
from django_octave.commands._common import (
    DryRunOption,
    console,
    handle_errors,
    plan_renderable,
    summary_markdown,
)


@app.command("add-task")
def add_task_cmd(
    app_name: Annotated[
        str | None,
        typer.Argument(help="Existing app under apps/."),
    ] = None,
    task_name: Annotated[
        str | None,
        typer.Argument(help="Task function name (snake_case)."),
    ] = None,
    bind: Annotated[
        bool,
        typer.Option("--bind", help="Use @shared_task(bind=True)."),
    ] = False,
    every: Annotated[
        float | None,
        typer.Option("--every", help="Beat interval in seconds."),
    ] = None,
    crontab: Annotated[
        str | None,
        typer.Option("--crontab", help='5-field cron expression, e.g. "0 8 * * *".'),
    ] = None,
    path: Annotated[
        Path,
        typer.Option("--path", help="Project root (default: current directory)."),
    ] = Path("."),
    force: Annotated[
        bool,
        typer.Option("--force", help="Replace an existing task / schedule entry."),
    ] = False,
    dry_run: DryRunOption = False,
) -> None:
    """Create or refresh a Celery shared_task in apps/<app>/tasks.py."""
    from django_octave.prompts.add_task import resolve_add_task_options

    options = resolve_add_task_options(
        app=app_name,
        task_name=task_name,
        bind=bind,
        every=every,
        crontab=crontab,
        path=path,
        force=force,
    )
    with handle_errors():
        result = run_action(
            ACTION,
            AddTaskArgs(
                app=options.app,
                task_name=options.task_name,
                bind=options.bind,
                every=options.every,
                crontab=options.crontab,
                path=options.path,
                force=options.force,
            ),
            dry_run=dry_run,
        )
    console.print(plan_renderable(result) if dry_run else summary_markdown(result))
