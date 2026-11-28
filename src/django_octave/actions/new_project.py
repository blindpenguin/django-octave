"""``new_project``: create a production-ready Django REST API project."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from django_octave.actions.base import (
    PROJECT_ROOT_TOKEN,
    Action,
    ActionOutcome,
    arg_field,
    require_arguments,
)
from django_octave.celery_gen import setup_celery
from django_octave.errors import EXPECTED_ERRORS
from django_octave.frontend_gen import generate_crud_all, setup_frontend
from django_octave.languages import parse_locales, untranslated
from django_octave.options import DatabaseChoice, NewProjectOptions
from django_octave.rendering.context import ProjectContext, normalize_slug
from django_octave.rendering.next_steps import next_steps_markdown
from django_octave.rendering.writer import render_project_report
from django_octave.safe_names import validate_project_name


@dataclass(frozen=True, slots=True)
class NewProjectArgs:
    name: str = arg_field("Project directory name.")
    path: Path = arg_field(
        "Directory to create the project in. A relative path resolves against the root "
        "the tool runs in (default: that root).",
        default=Path("."),
    )
    database: DatabaseChoice = arg_field(
        "Database backend.", default=DatabaseChoice.SQLITE
    )
    docker: bool = arg_field(
        "Include Dockerfile and Compose files for dev and prod.", default=False
    )
    multitenancy: bool = arg_field(
        "Enable first-party row-level multitenancy.", default=False
    )
    frontend: bool = arg_field(
        "Scaffold Vue + Nuxt UI frontend after create.", default=False
    )
    register: bool = arg_field(
        "With frontend: include signup page + registration API.", default=False
    )
    crud: bool = arg_field(
        "With frontend: generate Vue CRUD for all ModelViewSets.", default=False
    )
    force: bool = arg_field(
        "Generate into a non-empty directory: generated files are overwritten, "
        "everything else is kept.",
        default=False,
    )
    celery: bool = arg_field("Wire Celery + Redis after project create.", default=False)
    form_mode: str = arg_field(
        "With crud: where the create and edit form opens: `page` (a page of its own, the "
        "default) or `modal` (a dialog). Applies to every model generated.",
        default="page",
    )
    locale: str = arg_field(
        "Languages of the project, comma-separated (for example en,de). The first one "
        "is the fallback. English and German come translated; any other language gets "
        "English placeholder texts. Used for the frontend and Django's LANGUAGES.",
        default="en",
    )
    agents: list[str] = arg_field(
        "Set up these AI coding agents in the new project, as `agent-install` does "
        "(`claude`, `codex`, `copilot`, `cursor`, `devin`, `lmstudio`, `vibe` or "
        "`agents-md`). Only files inside the project are written. Default: none.",
        default_factory=list,
    )
    agent_server_command: str | None = arg_field(
        "With agents: the command that starts the MCP server (default: "
        "uvx --from 'django-octave[mcp]' django-octave-mcp).",
        default=None,
    )


def project_dir(args: NewProjectArgs) -> Path:
    """The directory ``new`` creates; the runner watches it instead of ``args.path``."""
    require_arguments(args, "name")
    slug = normalize_slug(validate_project_name(args.name))
    return args.path.expanduser().resolve() / slug


@dataclass(frozen=True, slots=True)
class _Steps:
    """What the optional steps after the project report back."""

    failure: str = ""
    notes: tuple[str, ...] = ()
    sections: tuple[str, ...] = ()


def _agent_step(
    ctx: ProjectContext, agents: tuple[str, ...], command: tuple[str, ...]
) -> _Steps:
    """Set up each agent inside the new project (never ``--force``, never user files)."""
    # Imported here: the agent targets import the action registry, which imports this module.
    from django_octave.agent_install.service import install_target

    notes: list[str] = []
    sections: list[str] = []
    for name in agents:
        try:
            report = install_target(ctx.target_dir, name, command)
        except EXPECTED_ERRORS as exc:
            return _Steps(
                f"Agent setup failed: {exc} (agent: {name})",
                tuple(notes),
                tuple(sections),
            )
        notes.append(f"Set up the `{name}` agent.")
        notes.extend(report.notes)
        sections.extend(report.sections)
    return _Steps(notes=tuple(notes), sections=tuple(sections))


def _later_steps(
    args: NewProjectArgs,
    ctx: ProjectContext,
    agents: tuple[str, ...] = (),
    command: tuple[str, ...] = (),
) -> _Steps:
    """Run the optional steps after the project exists; return what they report.

    Each step reports its own failure and stops the ones after it, but the project that
    was already created stays, as it always did.
    """
    failure = _project_steps(args, ctx)
    if failure or not agents:
        return _Steps(failure=failure)
    return _agent_step(ctx, agents, command)


def _project_steps(args: NewProjectArgs, ctx: ProjectContext) -> str:
    """The frontend, CRUD and Celery steps; return the first failure."""
    if args.frontend:
        try:
            setup_frontend(
                ctx.target_dir,
                locales=parse_locales(args.locale),
                include_register=args.register,
                project_name=ctx.project_name,
                project_slug_name=ctx.project_slug,
            )
        except EXPECTED_ERRORS as exc:
            return f"Frontend setup failed: {exc}"
        if args.crud:
            try:
                generate_crud_all(ctx.target_dir, force=False, form_mode=args.form_mode)
            except EXPECTED_ERRORS as exc:
                return f"CRUD generation failed: {exc}"
    if args.celery:
        try:
            setup_celery(ctx.target_dir)
        except EXPECTED_ERRORS as exc:
            return f"Celery setup failed: {exc}"
    return ""


_DEFAULT_COMMAND_WARNING = (
    "The agents start the MCP server with `uvx --from 'django-octave[mcp]' "
    "django-octave-mcp`, which installs django-octave from PyPI. The package may not be "
    "published there yet; pass --agent-server-command to use your own command."
)


def run(args: NewProjectArgs) -> ActionOutcome:
    require_arguments(args, "name")
    from django_octave.agent_install.service import (  # see _agent_step
        parse_server_command,
        resolve_agents,
    )

    # Refused before the first file is written.
    agents = resolve_agents(args.agents)
    command = parse_server_command(args.agent_server_command) if agents else ()
    options = NewProjectOptions(
        name=args.name,
        path=args.path,
        database=args.database,
        docker=args.docker,
        multitenancy=args.multitenancy,
        frontend=args.frontend,
        register=args.register,
        crud=args.crud,
        force=args.force,
        locale=args.locale,
    )
    ctx = ProjectContext.from_options(options)
    report = render_project_report(ctx)
    warnings: tuple[str, ...] = ()
    if report.overwritten:
        warnings = (
            f"Overwrote {report.overwritten} existing file(s); "
            "files outside the generated tree were kept.",
        )
    steps = _later_steps(args, ctx, agents, command)
    placeholders = untranslated(parse_locales(args.locale)) if args.frontend else []
    if placeholders:
        warnings = (
            *warnings,
            f"No translation is bundled for {', '.join(placeholders)}: the texts in "
            "frontend/src/locales/ are English placeholders to translate.",
        )
    if agents and args.agent_server_command is None:
        warnings = (*warnings, _DEFAULT_COMMAND_WARNING)
    return ActionOutcome(
        title=f"Created `{ctx.project_slug}`",
        warnings=warnings,
        notes=steps.notes,
        sections=(next_steps_markdown(ctx, PROJECT_ROOT_TOKEN), *steps.sections),
        failure=steps.failure,
    )


ACTION = Action(
    name="new_project",
    summary="Create a production-ready Django REST API project.",
    args=NewProjectArgs,
    run=run,
    force_field="force",
    command="new",
    target=project_dir,
)
