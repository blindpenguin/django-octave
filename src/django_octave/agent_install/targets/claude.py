"""``claude``: the skill in ``.claude/skills`` and the server in the project ``.mcp.json``.

No ``CLAUDE.md`` is written on purpose. Claude Code reads a project ``AGENTS.md`` only
when there is no ``CLAUDE.md``, so creating one would make it stop reading the
``AGENTS.md`` the user already has. The skill carries the guidance instead.
"""

from __future__ import annotations

from collections.abc import Sequence

from django_octave.agent_install.base import (
    SERVER_NAME,
    InstallOptions,
    InstallPlan,
    JsonKey,
    PlannedFile,
    Target,
)
from django_octave.agent_install.targets.server_entry import stdio_entry
from django_octave.agent_install.targets.shared_skill import skill_files

SKILLS_DIR = ".claude/skills"
PROJECT_ROOT = "${CLAUDE_PROJECT_DIR:-.}"
"""Claude Code's variable for the project directory; the ``:-.`` default is required in a
project ``.mcp.json`` by its documentation."""


def server_entry(command: Sequence[str]) -> dict[str, object]:
    """The entry for both the project ``.mcp.json`` and the plugin's ``.mcp.json``."""
    return stdio_entry(command, PROJECT_ROOT)


def _plan(options: InstallOptions) -> InstallPlan:
    mcp = PlannedFile(
        options.root / ".mcp.json",
        JsonKey(("mcpServers", SERVER_NAME), server_entry(options.server_command)),
    )
    notes = [
        "Claude Code asks you to approve a project MCP server the first time it starts "
        "(run `claude` in the project)."
    ]
    if options.user_path is not None:
        notes.append(
            "--user-config is not used by this target; for a user-level server run "
            "`claude mcp add --scope user`."
        )
    return InstallPlan(
        files=(*skill_files(options.root, SKILLS_DIR), mcp), notes=tuple(notes)
    )


TARGET = Target(
    name="claude",
    summary="The skill in .claude/skills and the server in the project .mcp.json.",
    plan=_plan,
)
