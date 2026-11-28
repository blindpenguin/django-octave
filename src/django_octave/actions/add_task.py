"""``add_task``: create or refresh a Celery ``shared_task`` in apps/<app>/tasks.py."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from django_octave.actions.base import (
    PROJECT_PATH_HELP,
    Action,
    ActionOutcome,
    arg_field,
    require_arguments,
)
from django_octave.celery_gen import write_task
from django_octave.celery_gen.task_gen import TaskOptions, validate_task_name
from django_octave.naming import validate_app_name
from django_octave.project.detect import detect_project


@dataclass(frozen=True, slots=True)
class AddTaskArgs:
    app: str = arg_field("Existing app under apps/.")
    task_name: str = arg_field("Task function name (snake_case).")
    bind: bool = arg_field("Use @shared_task(bind=True).", default=False)
    every: float | None = arg_field("Beat interval in seconds.", default=None)
    crontab: str | None = arg_field(
        '5-field cron expression, e.g. "0 8 * * *".', default=None
    )
    path: Path = arg_field(PROJECT_PATH_HELP, default=Path("."))
    force: bool = arg_field("Replace an existing task / schedule entry.", default=False)


def run(args: AddTaskArgs) -> ActionOutcome:
    require_arguments(args, "app", "task_name")
    project = detect_project(args.path)
    app = validate_app_name(args.app)
    name = validate_task_name(args.task_name)
    tasks_path = write_task(
        project.root,
        options=TaskOptions(
            app_name=app,
            task_name=name,
            bind=args.bind,
            every=args.every,
            crontab=args.crontab,
            force=args.force,
        ),
    )
    notes = [f"Updated `{tasks_path.relative_to(project.root)}`"]
    if args.every is not None or args.crontab is not None:
        notes.append(f"Beat schedule key `{app}.{name}` in `config/celery.py`")
    return ActionOutcome(
        title=f"Task `{name}`",
        notes=tuple(notes),
        next_steps=(
            "uv run celery -A config worker -l INFO",
            "uv run celery -A config beat -l INFO",
        ),
    )


ACTION = Action(
    name="add_task",
    summary="Create or refresh a Celery shared_task in apps/<app>/tasks.py.",
    args=AddTaskArgs,
    run=run,
    force_field="force",
)
