"""``add_serializer``: create or refresh a DRF ModelSerializer for an existing model."""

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
from django_octave.api_parts.serializer_gen import (
    SerializerOptions,
    parse_nested_option,
    write_serializer,
)
from django_octave.targets import resolve_target


@dataclass(frozen=True, slots=True)
class AddSerializerArgs:
    app: str = arg_field("Existing app under apps/.")
    model: str = arg_field("Model class name (PascalCase).")
    fields: list[str] | None = arg_field(
        "Meta.fields (default: inspected from the model).", default=None
    )
    read_only: list[str] | None = arg_field("read_only_fields.", default=None)
    include_id: bool = arg_field("Include id in Meta.fields.", default=True)
    nested: list[str] = arg_field(
        "Nested serializers as field:Serializer specs.", default_factory=list
    )
    path: Path = arg_field(PROJECT_PATH_HELP, default=Path("."))
    force: bool = arg_field("Replace an existing serializer class.", default=False)


def run(args: AddSerializerArgs) -> ActionOutcome:
    require_arguments(args, "app", "model")
    target = resolve_target(args.path, args.app, args.model)
    ser_path = write_serializer(
        target.app_dir,
        options=SerializerOptions(
            app_name=target.app,
            model_name=target.model,
            fields=args.fields or None,
            read_only=args.read_only or None,
            include_id=args.include_id,
            force=args.force,
            nested=[parse_nested_option(n) for n in args.nested],
        ),
    )
    return ActionOutcome(
        title=f"Serializer `{target.model}Serializer`",
        notes=(f"Updated `{ser_path.relative_to(target.project.root)}`",),
        next_steps=(f"django-octave add-viewset {target.app} {target.model}",),
    )


ACTION = Action(
    name="add_serializer",
    summary="Create or refresh a DRF ModelSerializer for an existing model.",
    args=AddSerializerArgs,
    run=run,
    force_field="force",
)
