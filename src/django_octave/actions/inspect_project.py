"""``inspect_project``: what a generated project contains, without changing it."""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from django_octave.actions.base import PROJECT_PATH_HELP, Query, arg_field
from django_octave.inspect.model_fields import inspect_model_fields, list_model_names
from django_octave.models_gen.writer import ModelWriteError
from django_octave.project.detect import detect_project


@dataclass(frozen=True, slots=True)
class InspectProjectArgs:
    path: Path = arg_field(PROJECT_PATH_HELP, default=Path("."))


def _models_of(models_path: Path) -> dict[str, object]:
    """The models of one app; a models.py that cannot be parsed is reported, not fatal."""
    if not models_path.is_file():
        return {"models": []}
    source = models_path.read_text(encoding="utf-8")
    try:
        models = []
        for name in list_model_names(source):
            info = inspect_model_fields(source, name)
            models.append(
                {
                    "name": name,
                    "fields": dict(info.fields),
                    "relations": {
                        field: {"kind": rel.kind, "to": rel.to}
                        for field, rel in info.relations.items()
                    },
                }
            )
    except ModelWriteError as exc:
        return {"models": [], "error": str(exc)}
    return {"models": models}


def run(args: InspectProjectArgs) -> Mapping[str, object]:
    project = detect_project(args.path)
    apps = [
        {"name": directory.name, **_models_of(directory / "models.py")}
        for directory in sorted(project.apps_dir.iterdir())
        if directory.is_dir() and (directory / "__init__.py").is_file()
    ]
    return {
        "marker": dataclasses.asdict(project.marker) if project.marker else None,
        "multitenancy": project.use_multitenancy,
        "has_frontend": (project.root / "frontend").is_dir(),
        "has_celery": (project.root / "config" / "celery.py").is_file(),
        "apps": apps,
    }


QUERY = Query(
    name="inspect_project",
    summary=(
        "Describe a django-octave project: the generator version and options recorded "
        "in .octave.toml, whether it has multitenancy, a frontend and Celery, and each "
        "app with its models, fields and relations. Changes nothing."
    ),
    args=InspectProjectArgs,
    run=run,
)
