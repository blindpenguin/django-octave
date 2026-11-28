"""Interactive prompts for `django-octave new`."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

import typer
from rich.console import Console
from rich.prompt import Confirm, Prompt

from django_octave.options import DatabaseChoice, NewProjectOptions
from django_octave.safe_names import InvalidProjectNameError, validate_project_name

console = Console(stderr=True)

__all__ = [
    "NewProjectOptions",
    "resolve_new_project_options",
]  # the first moved to options


def resolve_new_project_options(
    *,
    name: str | None,
    path: Path,
    database: DatabaseChoice | None,
    docker: bool | None,
    multitenancy: bool | None,
    frontend: bool | None,
    register: bool | None,
    crud: bool | None,
    force: bool,
    locale: str | None = None,
    agents: Sequence[str] | None = None,
    agent_server_command: str | None = None,
) -> NewProjectOptions:
    """Fill missing options via prompts when stdin is a TTY; else fail."""
    interactive = sys.stdin.isatty()
    missing: list[str] = []

    if name is None:
        if interactive:
            name = Prompt.ask("Project name", console=console).strip()
            if not name:
                raise typer.BadParameter("Project name must not be empty.")
        else:
            missing.append("name (argument)")

    if name is not None:
        try:
            name = validate_project_name(name)
        except InvalidProjectNameError as exc:
            raise typer.BadParameter(str(exc)) from exc

    if database is None:
        if interactive:
            choice = Prompt.ask(
                "Database",
                choices=[c.value for c in DatabaseChoice],
                default=DatabaseChoice.SQLITE.value,
                console=console,
            )
            database = DatabaseChoice(choice)
        else:
            missing.append("--database")

    if docker is None:
        if interactive:
            docker = Confirm.ask(
                "Include Docker (dev + prod)?", default=False, console=console
            )
        else:
            missing.append("--docker / --no-docker")

    if multitenancy is None:
        if interactive:
            multitenancy = Confirm.ask(
                "Enable row-level multitenancy?",
                default=False,
                console=console,
            )
        else:
            missing.append("--multitenancy / --no-multitenancy")

    if frontend is None:
        if interactive:
            frontend = Confirm.ask(
                "Include Vue + Nuxt UI frontend?",
                default=False,
                console=console,
            )
        else:
            missing.append("--frontend / --no-frontend")

    if frontend:
        if register is None:
            if interactive:
                register = Confirm.ask(
                    "Include registration (signup page + API)?",
                    default=False,
                    console=console,
                )
            else:
                missing.append("--register / --no-register")
        if crud is None:
            if interactive:
                crud = Confirm.ask(
                    "Generate Vue CRUD pages for all ModelViewSets?",
                    default=False,
                    console=console,
                )
            else:
                missing.append("--crud / --no-crud")
    else:
        register = False
        crud = False

    if locale is None:
        locale = (
            Prompt.ask(
                "Languages (comma-separated, the first is the fallback)",
                default="en",
                console=console,
            )
            if interactive and frontend
            else "en"
        )

    chosen = _resolve_agents(agents, interactive=interactive)
    if chosen and interactive and agent_server_command is None:
        agent_server_command = _ask_server_command()

    if missing:
        joined = ", ".join(missing)
        console.print(
            f"[red]Missing required options in non-interactive mode:[/red] {joined}\n"
            "Pass flags or run in a terminal to use prompts."
        )
        raise typer.Exit(code=2)

    assert name is not None
    assert database is not None
    assert docker is not None
    assert multitenancy is not None
    assert frontend is not None
    assert register is not None
    assert crud is not None

    return NewProjectOptions(
        name=name,
        path=path,
        database=database,
        docker=docker,
        multitenancy=multitenancy,
        frontend=frontend,
        register=register,
        crud=crud,
        force=force,
        locale=locale,
        agents=chosen,
        agent_server_command=agent_server_command if chosen else None,
    )


def _resolve_agents(
    agents: Sequence[str] | None, *, interactive: bool
) -> tuple[str, ...]:
    """The agents to set up: those given, else (in a terminal only) the answer to a question.

    Unknown names are refused here, before anything is written. Nothing is asked when
    ``--agent`` was given or when there is no terminal, so scripts never block.
    """
    # Imported here: the agent targets import the action registry, which imports the actions.
    from django_octave.agent_install.service import known_targets, resolve_agents
    from django_octave.agent_install.targets import UnknownTargetError

    try:
        if agents is not None:
            return resolve_agents(agents)
        if not interactive:
            return ()
        answer = Prompt.ask(
            f"AI agents to set up (comma-separated: {known_targets()}; Enter for none)",
            default="",
            show_default=False,
            console=console,
        )
        return resolve_agents(
            [part.strip() for part in answer.split(",") if part.strip()]
        )
    except UnknownTargetError as exc:
        raise typer.BadParameter(str(exc)) from exc


def _ask_server_command() -> str | None:
    """Offer the default MCP server command; ``None`` keeps it."""
    from django_octave.agent_install.base import DEFAULT_SERVER_COMMAND

    default = " ".join(DEFAULT_SERVER_COMMAND)
    answer = Prompt.ask(
        "Command that starts the MCP server", default=default, console=console
    ).strip()
    return None if answer == default else answer
