"""Shared option types for django-octave (no CLI dependencies)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


class DatabaseChoice(StrEnum):
    SQLITE = "sqlite"
    POSTGRES = "postgres"
    MARIADB = "mariadb"


@dataclass(frozen=True, slots=True)
class NewProjectOptions:
    """Resolved options for project creation (flags + prompts)."""

    name: str
    path: Path
    database: DatabaseChoice
    docker: bool
    multitenancy: bool
    frontend: bool
    register: bool
    crud: bool
    force: bool
    locale: str = "en"
    agents: tuple[str, ...] = ()
    agent_server_command: str | None = None
