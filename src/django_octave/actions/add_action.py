"""``add_action``: add a DRF ``@action`` stub to an existing ModelViewSet."""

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
from django_octave.api_parts.action_gen import (
    ActionOptions,
    action_url_hint,
    normalize_methods,
    write_action,
)
from django_octave.api_parts.permission_gen import resolve_viewset_class_name
from django_octave.naming import validate_app_name
from django_octave.project.detect import detect_project
from django_octave.safe_names import validate_tag, validate_url_name, validate_url_path


@dataclass(frozen=True, slots=True)
class AddActionArgs:
    app: str = arg_field("Existing app under apps/.")
    viewset: str = arg_field("Model or ModelViewSet class name.")
    action_name: str = arg_field("Action method name (snake_case).")
    detail: bool = arg_field(
        "Detail (pk) action; false for a collection action.", default=True
    )
    methods: list[str] | None = arg_field(
        "HTTP methods (default: post for a detail action, get for a list action).",
        default=None,
    )
    url_path: str | None = arg_field("Optional @action url_path.", default=None)
    url_name: str | None = arg_field("Optional @action url_name.", default=None)
    permission: str | None = arg_field(
        "Optional per-action permission (stock or apps.<app>.permissions).",
        default=None,
    )
    serializer: str | None = arg_field(
        "Optional serializer_class (must exist in serializers.py).", default=None
    )
    tag: str | None = arg_field(
        "Spectacular tag (default: detect or snake).", default=None
    )
    path: Path = arg_field(PROJECT_PATH_HELP, default=Path("."))
    force: bool = arg_field("Replace an existing action method.", default=False)


def run(args: AddActionArgs) -> ActionOutcome:
    require_arguments(args, "app", "viewset", "action_name")
    if args.tag is not None:
        validate_tag(args.tag)
    if args.url_path is not None:
        validate_url_path(args.url_path)
    if args.url_name is not None:
        validate_url_name(args.url_name)
    project = detect_project(args.path)
    app = validate_app_name(args.app)
    app_dir = project.apps_dir / app
    if not app_dir.is_dir():
        raise FileNotFoundError(
            f"App apps.{app} not found. Run: django-octave add {app}"
        )
    method_list = normalize_methods(args.methods, detail=args.detail)
    viewset_class = resolve_viewset_class_name(args.viewset)
    views_path = write_action(
        app_dir,
        options=ActionOptions(
            app_name=app,
            viewset=args.viewset,
            action_name=args.action_name,
            detail=args.detail,
            methods=method_list,
            url_path=args.url_path,
            url_name=args.url_name,
            permission=args.permission,
            serializer=args.serializer,
            tag=args.tag,
            force=args.force,
        ),
    )
    hint = action_url_hint(
        app_name=app,
        viewset_class=viewset_class,
        action_name=args.action_name,
        detail=args.detail,
        url_path=args.url_path,
    )
    kind = "detail" if args.detail else "list"
    return ActionOutcome(
        title=f"Action `{args.action_name}` on `{viewset_class}`",
        notes=(
            f"Updated `{views_path.relative_to(project.root)}`",
            f"Kind: `{kind}` · methods: `{', '.join(method_list)}`",
            f"Route shape: `{hint}`",
        ),
        sections=("Router registration is unchanged; `@action` is auto-discovered.",),
    )


ACTION = Action(
    name="add_action",
    summary="Add a DRF @action stub to an existing ModelViewSet.",
    args=AddActionArgs,
    run=run,
    force_field="force",
)
