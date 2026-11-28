"""``add_viewset``: create or refresh a DRF ModelViewSet and its router registration."""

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
from django_octave.api_parts.viewset_gen import ViewSetOptions, write_viewset
from django_octave.safe_names import validate_tag
from django_octave.targets import resolve_target


@dataclass(frozen=True, slots=True)
class AddViewSetArgs:
    app: str = arg_field("Existing app under apps/.")
    model: str = arg_field("Model class name (PascalCase).")
    permission: str = arg_field(
        "Permission class: IsAuthenticated, AllowAny, IsAdminUser, "
        "or a class in apps.<app>.permissions.",
        default="IsAuthenticated",
    )
    filters: list[str] | None = arg_field("filterset_fields.", default=None)
    search: list[str] | None = arg_field("search_fields.", default=None)
    ordering: list[str] | None = arg_field("ordering_fields.", default=None)
    tag: str | None = arg_field(
        "Spectacular tag (default: snake_case model).", default=None
    )
    path: Path = arg_field(PROJECT_PATH_HELP, default=Path("."))
    force: bool = arg_field("Replace an existing viewset class.", default=False)


def run(args: AddViewSetArgs) -> ActionOutcome:
    require_arguments(args, "app", "model")
    if args.tag is not None:
        validate_tag(args.tag)
    target = resolve_target(args.path, args.app, args.model)
    scoping_notes: list[str] = []
    views_path, urls_path = write_viewset(
        target.app_dir,
        options=ViewSetOptions(
            app_name=target.app,
            model_name=target.model,
            permission=args.permission,
            filters=args.filters or None,
            search=args.search or None,
            ordering=args.ordering or None,
            tag=args.tag,
            force=args.force,
            use_multitenancy=target.project.use_multitenancy,
        ),
        notes=scoping_notes,
    )
    root = target.project.root
    return ActionOutcome(
        title=f"ViewSet `{target.model}ViewSet`",
        notes=(
            f"Updated `{views_path.relative_to(root)}`",
            f"Router: `{urls_path.relative_to(root)}`",
            f"Permission: `{args.permission}`",
            *scoping_notes,
        ),
        next_steps=(
            f"cd {PROJECT_ROOT_TOKEN}",
            "uv run python manage.py runserver",
        ),
    )


ACTION = Action(
    name="add_viewset",
    summary="Create or refresh a DRF ModelViewSet and ensure router registration.",
    args=AddViewSetArgs,
    run=run,
    force_field="force",
)
