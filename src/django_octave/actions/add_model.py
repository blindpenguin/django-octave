"""``add_model``: add a Django model with fields and keep the API stubs in sync."""

from __future__ import annotations

from collections.abc import Mapping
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
from django_octave.fields.parser import parse_fields
from django_octave.fields.related import resolve_related_names
from django_octave.models_gen.api_sync import sync_api_stubs
from django_octave.models_gen.placeholder import placeholder_blocker
from django_octave.models_gen.writer import (
    ModelExistsError,
    model_exists,
    write_model,
)
from django_octave.naming import validate_app_name, validate_model_name
from django_octave.project.compose import database_start_steps
from django_octave.project.detect import detect_project


@dataclass(frozen=True, slots=True)
class AddModelArgs:
    app: str = arg_field("Existing app under apps/.")
    model: str = arg_field("Model class name (PascalCase).")
    fields: list[str] = arg_field(
        "Fields as name:type[:options] specs, e.g. title:char:max=200. "
        "Default: name:char:max=255.",
        default_factory=list,
    )
    path: Path = arg_field(PROJECT_PATH_HELP, default=Path("."))
    force: bool = arg_field(
        "Replace an existing model and its stubs. Not needed for the untouched "
        "placeholder of `add`.",
        default=False,
    )


def related_name_sections(generated: Mapping[str, str]) -> tuple[str, ...]:
    """The Markdown section that tells which reverse names were generated, if any."""
    if not generated:
        return ()
    lines = [
        "## related_name",
        "",
        "Several relations point at the same model, so each got its own reverse name:",
        "",
        *[f"- `{field}` → `{name}`" for field, name in generated.items()],
        "",
        "Set `related_name=` on a field to choose another name "
        "(`+` turns the reverse relation off).",
    ]
    return ("\n".join(lines),)


def replaces_placeholder(
    models_path: Path, *, app: str, model: str, use_multitenancy: bool
) -> bool:
    """True for an untouched placeholder; raise for any other existing model."""
    if not models_path.is_file():
        return False
    if not model_exists(models_path.read_text(encoding="utf-8"), model):
        return False
    blocker = placeholder_blocker(
        models_path.parent,
        app_name=app,
        model_name=model,
        use_multitenancy=use_multitenancy,
    )
    if blocker:
        raise ModelExistsError(
            f"Model {model} already exists in {models_path}, and {blocker}. "
            "Use --force to replace it."
        )
    return True


def run(args: AddModelArgs) -> ActionOutcome:
    require_arguments(args, "app", "model")
    project = detect_project(args.path)
    app = validate_app_name(args.app)
    model = validate_model_name(args.model)
    fields = parse_fields(args.fields)
    resolved = resolve_related_names(fields, app=app, model=model)
    app_dir = project.apps_dir / app
    if not app_dir.is_dir():
        raise FileNotFoundError(
            f"App apps.{app} not found. Run: django-octave add {app}"
        )
    placeholder = not args.force and replaces_placeholder(
        app_dir / "models.py",
        app=app,
        model=model,
        use_multitenancy=project.use_multitenancy,
    )
    force = args.force or placeholder
    write_model(
        app_dir / "models.py",
        model_name=model,
        fields=resolved.fields,
        use_multitenancy=project.use_multitenancy,
        force=force,
    )
    sync_api_stubs(
        app_dir,
        app_name=app,
        model_name=model,
        fields=resolved.fields,
        force=force,
        use_multitenancy=project.use_multitenancy,
    )
    return ActionOutcome(
        title=f"Added model `{model}` to `apps.{app}`",
        notes=(
            f"Fields: {', '.join(f.name for f in fields)}",
            "Serializer / admin / viewset / router updated",
            *(
                (f"Replaced the untouched placeholder `{model}` that `add` wrote",)
                if placeholder
                else ()
            ),
        ),
        sections=related_name_sections(resolved.generated),
        next_steps=(
            f"cd {PROJECT_ROOT_TOKEN}",
            f"uv run python manage.py makemigrations {app}",
            *database_start_steps(project.root),
            "uv run python manage.py migrate",
        ),
    )


ACTION = Action(
    name="add_model",
    summary="Add a Django model with fields and keep API stubs in sync.",
    args=AddModelArgs,
    run=run,
    force_field="force",
)
