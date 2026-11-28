"""``add_frontend``: scaffold a Vue 3 + Vite + Nuxt UI frontend wired to JWT auth."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from django_octave.actions.base import (
    PROJECT_PATH_HELP,
    Action,
    ActionOutcome,
    arg_field,
)
from django_octave.errors import EXPECTED_ERRORS
from django_octave.frontend_gen import generate_crud_all, setup_frontend
from django_octave.languages import parse_locales, untranslated
from django_octave.project.detect import detect_project
from django_octave.rollback import rollback_on_error

_API_NOTE = (
    "API: ensure Django is running (e.g. `uv run python manage.py runserver`) "
    "and `VITE_API_BASE_URL` points at it (see `frontend/.env.example`)."
)
_DOCKER_NOTE = "With Docker:\n\n```bash\ndocker compose up web frontend\n```"


@dataclass(frozen=True, slots=True)
class AddFrontendArgs:
    path: Path = arg_field(PROJECT_PATH_HELP, default=Path("."))
    register: bool = arg_field("Include signup page + registration API.", default=False)
    crud: bool = arg_field(
        "Generate Vue CRUD pages for all ModelViewSets.", default=False
    )
    force: bool = arg_field("Refresh frontend even if already present.", default=False)
    form_mode: str = arg_field(
        "With crud: where the create and edit form opens: `page` (a page of its own, the "
        "default) or `modal` (a dialog). Applies to every model generated.",
        default="page",
    )
    locale: str = arg_field(
        "Languages of the frontend, comma-separated (for example en,de). The first one "
        "is the fallback. English and German come translated; any other language gets "
        "English placeholder texts.",
        default="en",
    )


def run(args: AddFrontendArgs) -> ActionOutcome:
    project = detect_project(args.path)
    locales = parse_locales(
        args.locale
    )  # refuses a bad code before anything is written
    written = setup_frontend(
        project.root,
        include_register=args.register,
        force=args.force,
        locales=locales,
    )

    crud_skips: list[str] = []
    crud_warnings: list[str] = []
    failure = ""
    if args.crud:
        # A failing CRUD step undoes only itself: the frontend above stays, as before.
        try:
            with rollback_on_error(project.root):
                crud_written, crud_warnings, crud_skips = generate_crud_all(
                    project.root,
                    force=args.force,
                    form_mode=args.form_mode,
                )
                written.extend(crud_written)
        except EXPECTED_ERRORS as exc:
            failure = f"CRUD generation failed: {exc}"

    rel = sorted({str(p.relative_to(project.root)) for p in written if p.exists()})
    sections: tuple[str, ...] = ()
    if crud_warnings or crud_skips:
        sections = (
            "\n".join(
                [
                    "## Notes",
                    "",
                    *[f"- {w}" for w in crud_warnings],
                    *[f"- Skipped: {s}" for s in crud_skips],
                ]
            ),
        )
    outro = _API_NOTE
    if (project.root / "docker-compose.yml").is_file():
        outro = f"{_API_NOTE}\n\n{_DOCKER_NOTE}"
    placeholders = untranslated(locales)
    warnings = (
        (
            f"No translation is bundled for {', '.join(placeholders)}: the texts in "
            f"frontend/src/locales/ are English placeholders to translate.",
        )
        if placeholders
        else ()
    )
    return ActionOutcome(
        title="Frontend configured",
        warnings=warnings,
        notes=tuple(f"Updated `{r}`" for r in rel),
        sections=sections,
        next_steps=("cd frontend", "pnpm install", "pnpm dev"),
        next_outro=outro,
        failure=failure,
    )


ACTION = Action(
    name="add_frontend",
    summary="Scaffold a Vue 3 + Vite + Nuxt UI frontend wired to JWT auth.",
    args=AddFrontendArgs,
    run=run,
    force_field="force",
)
