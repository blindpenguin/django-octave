"""The vocabulary of the installer: edits, planned files, options and targets."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

SERVER_NAME = "django-octave"
"""The key under which the MCP server is registered in an agent's config file."""

DEFAULT_SERVER_COMMAND: tuple[str, ...] = (
    "uvx",
    "--from",
    "django-octave[mcp]",
    "django-octave-mcp",
)
"""How an agent starts the server unless the user passes ``--server-command``."""


@dataclass(frozen=True, slots=True)
class Whole:
    """A file django-octave owns completely (a rule file, the skill)."""

    text: str


@dataclass(frozen=True, slots=True)
class JsonKey:
    """One entry in a JSON config file; every other key of the file is kept."""

    key_path: tuple[str, ...]
    """Where the entry goes, for example ``("mcpServers", "django-octave")``."""

    value: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class Block:
    """A marked section of a text file the user also edits; the rest is never touched."""

    body: str
    style: Literal["markdown", "toml"]
    unique: tuple[str, str] | None = None
    """For a TOML array of tables, ``(array, key)``: no other entry may have the same
    ``key`` value as the one in ``body``. Duplicate entries are valid TOML, so the parser
    would not notice them."""


Edit = Whole | JsonKey | Block


@dataclass(frozen=True, slots=True)
class PlannedFile:
    """One file a target wants to change, and how."""

    path: Path
    edit: Edit
    user_level: bool = False
    """The file is outside the project (a user-level config) and the user asked for it."""


@dataclass(frozen=True, slots=True)
class InstallOptions:
    """What the user asked ``agent-install`` to do."""

    target: str
    root: Path
    dry_run: bool = False
    force: bool = False
    user_path: Path | None = None
    """An explicit path to a user-level config file; targets write one only when given."""

    server_command: tuple[str, ...] = DEFAULT_SERVER_COMMAND


@dataclass(frozen=True, slots=True)
class InstallPlan:
    """What one target wants done: the files to change and notes to show the user."""

    files: tuple[PlannedFile, ...]
    notes: tuple[str, ...] = ()
    """Facts the user should know afterwards (a trust prompt, a setting to turn on)."""
    sections: tuple[str, ...] = ()
    """Longer Markdown blocks to show (a config snippet to paste), after the notes."""


@dataclass(frozen=True, slots=True)
class Target:
    """One agent: what to write, in which format, for that agent."""

    name: str
    summary: str
    plan: Callable[[InstallOptions], InstallPlan]
    aliases: tuple[str, ...] = ()
    """Other names the command accepts (a renamed product keeps its old name)."""
    alias_note: str = ""
    """Said when the user typed an alias, for example that the product was renamed."""
