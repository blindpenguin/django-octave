"""``add_celery``: configure Celery, Redis broker settings and optional Compose services."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from django_octave.actions.base import (
    PROJECT_PATH_HELP,
    Action,
    ActionOutcome,
    arg_field,
)
from django_octave.celery_gen import setup_celery
from django_octave.project.detect import detect_project


@dataclass(frozen=True, slots=True)
class AddCeleryArgs:
    path: Path = arg_field(PROJECT_PATH_HELP, default=Path("."))
    force: bool = arg_field(
        "Refresh Celery wiring even if already present.", default=False
    )


def run(args: AddCeleryArgs) -> ActionOutcome:
    project = detect_project(args.path)
    written = setup_celery(project.root, force=args.force)
    rel = [p.relative_to(project.root) for p in written if p.exists()]
    return ActionOutcome(
        title="Celery configured",
        notes=tuple(f"Updated `{r}`" for r in rel),
        next_steps=(
            "uv sync",
            "uv run celery -A config worker -l INFO",
            "uv run celery -A config beat -l INFO",
            "django-octave add-task blog send_digest --every 3600",
        ),
        next_outro="Do not use `worker --beat` in production — run Beat as a separate process.",
    )


ACTION = Action(
    name="add_celery",
    summary="Configure Celery, Redis broker settings, and optional Compose services.",
    args=AddCeleryArgs,
    run=run,
    force_field="force",
)
