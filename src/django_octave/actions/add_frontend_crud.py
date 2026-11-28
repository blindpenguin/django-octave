"""``add_frontend_crud``: list/detail/create/edit Vue pages for a DRF ModelViewSet."""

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
from django_octave.frontend_gen import generate_crud
from django_octave.frontend_gen.str_label import parse_fk_label_overrides
from django_octave.naming import validate_app_name, validate_model_name
from django_octave.project.detect import detect_project


@dataclass(frozen=True, slots=True)
class AddFrontendCrudArgs:
    app: str = arg_field("Existing app under apps/.")
    model: str = arg_field("Model class name (PascalCase).")
    path: Path = arg_field(PROJECT_PATH_HELP, default=Path("."))
    force: bool = arg_field("Overwrite existing CRUD pages.", default=False)
    fk_labels: list[str] = arg_field(
        "Override the FK dropdown label attribute as FIELD=ATTR specs. Default: related "
        "model __str__ / heuristic. The SPA also prefers the API `label` when present.",
        default_factory=list,
    )
    form_mode: str = arg_field(
        "Where the create and edit form opens: `page` (a page of its own, the default) "
        "or `modal` (a dialog over the list and the detail page). `modal` generates no "
        "create and edit pages or routes.",
        default="page",
    )


def _next_steps_section(plural: str | None) -> str:
    if plural:
        return "\n".join(
            [
                "## Next steps",
                "",
                f"Open `/{plural}` while logged in (after `pnpm dev`).",
                "",
                f"- List: `/{plural}`",
                f"- Create: `/{plural}/new`",
                f"- Detail: `/{plural}/:id`",
                f"- Edit: `/{plural}/:id/edit`",
            ]
        )
    return "\n".join(
        [
            "## Next steps",
            "",
            "Run the SPA (`cd frontend && pnpm install && pnpm dev`) "
            "and open the new nav links while authenticated.",
        ]
    )


def run(args: AddFrontendCrudArgs) -> ActionOutcome:
    require_arguments(args, "app", "model")
    project = detect_project(args.path)
    app = validate_app_name(args.app)
    model = validate_model_name(args.model)
    written, warnings = generate_crud(
        project.root,
        app,
        model,
        force=args.force,
        fk_label_overrides=parse_fk_label_overrides(args.fk_labels or None),
        form_mode=args.form_mode,
    )
    rel = sorted({str(p.relative_to(project.root)) for p in written if p.exists()})
    # Infer the plural from a pages path when possible.
    plural = None
    for r in rel:
        if "/pages/" in r and r.endswith("ListView.vue"):
            plural = Path(r).parent.name
            break
    sections: list[str] = []
    if warnings:
        sections.append("\n".join(["## Notes", "", *[f"- {w}" for w in warnings]]))
    sections.append(_next_steps_section(plural))
    return ActionOutcome(
        title=f"Frontend CRUD for `{app}.{model}`",
        notes=tuple(f"Updated `{r}`" for r in rel),
        sections=tuple(sections),
    )


ACTION = Action(
    name="add_frontend_crud",
    summary="Generate list/detail/create/edit Vue pages for a DRF ModelViewSet.",
    args=AddFrontendCrudArgs,
    run=run,
    force_field="force",
)
