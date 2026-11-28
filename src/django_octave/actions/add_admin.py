"""``add_admin``: create or refresh a Django ModelAdmin for an existing model."""

from __future__ import annotations

import re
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
from django_octave.api_parts.admin_gen import AdminOptions, write_admin
from django_octave.targets import resolve_target


@dataclass(frozen=True, slots=True)
class AddAdminArgs:
    app: str = arg_field("Existing app under apps/.")
    model: str = arg_field("Model class name (PascalCase).")
    list_display: list[str] | None = arg_field(
        "list_display (default: inspected heuristic).", default=None
    )
    search: list[str] | None = arg_field("search_fields.", default=None)
    list_filter: list[str] | None = arg_field("list_filter.", default=None)
    ordering: list[str] | None = arg_field("ModelAdmin.ordering.", default=None)
    date_hierarchy: bool = arg_field(
        "Set date_hierarchy when timestamps exist.", default=True
    )
    path: Path = arg_field(PROJECT_PATH_HELP, default=Path("."))
    force: bool = arg_field("Replace an existing ModelAdmin class.", default=False)


def run(args: AddAdminArgs) -> ActionOutcome:
    require_arguments(args, "app", "model")
    target = resolve_target(args.path, args.app, args.model)
    admin_path = write_admin(
        target.app_dir,
        options=AdminOptions(
            app_name=target.app,
            model_name=target.model,
            list_display=args.list_display or None,
            search=args.search or None,
            list_filter=args.list_filter or None,
            ordering=args.ordering or None,
            date_hierarchy=args.date_hierarchy,
            force=args.force,
        ),
    )
    text = admin_path.read_text(encoding="utf-8")
    match = re.search(r"list_display\s*=\s*\(([^)]*)\)", text)
    columns = len([p for p in match.group(1).split(",") if p.strip()]) if match else 0
    return ActionOutcome(
        title=f"Admin `{target.model}Admin`",
        notes=(
            f"Updated `{admin_path.relative_to(target.project.root)}`",
            f"`list_display`: {columns} column(s)",
        ),
        next_steps=(
            f"cd {PROJECT_ROOT_TOKEN}",
            "uv run python manage.py createsuperuser",
            "uv run python manage.py runserver",
            "# open /admin/",
        ),
    )


ACTION = Action(
    name="add_admin",
    summary="Create or refresh a Django ModelAdmin for an existing model.",
    args=AddAdminArgs,
    run=run,
    force_field="force",
)
