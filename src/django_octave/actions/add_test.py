"""``add_test``: create a factory-boy factory and pytest stubs for a model."""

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
from django_octave.api_parts.test_gen import StubOptions, write_tests
from django_octave.targets import resolve_target


@dataclass(frozen=True, slots=True)
class AddTestArgs:
    app: str = arg_field("Existing app under apps/.")
    model: str = arg_field("Model class name (PascalCase).")
    path: Path = arg_field(PROJECT_PATH_HELP, default=Path("."))
    force: bool = arg_field(
        "Replace existing factory/test files for this model.", default=False
    )


def run(args: AddTestArgs) -> ActionOutcome:
    require_arguments(args, "app", "model")
    target = resolve_target(args.path, args.app, args.model)
    written = write_tests(
        target.project.root,
        target.app_dir,
        options=StubOptions(
            app_name=target.app,
            model_name=target.model,
            force=args.force,
        ),
        use_multitenancy=target.project.use_multitenancy,
    )
    warnings: tuple[str, ...] = ()
    views = target.app_dir / "views.py"
    if not views.is_file() or f"class {target.model}ViewSet" not in views.read_text(
        encoding="utf-8"
    ):
        warnings = (
            f"No `{target.model}ViewSet` found — wrote model smoke tests "
            "(run `add-viewset` then `add-test --force` for API tests).",
        )
    return ActionOutcome(
        title=f"Tests for `{target.app}.{target.model}`",
        warnings=warnings,
        notes=tuple(f"Updated `{p.relative_to(target.project.root)}`" for p in written),
        next_steps=(f"cd {PROJECT_ROOT_TOKEN}", "uv run pytest"),
    )


ACTION = Action(
    name="add_test",
    summary="Create factory-boy factory and pytest stubs for a model.",
    args=AddTestArgs,
    run=run,
    force_field="force",
)
