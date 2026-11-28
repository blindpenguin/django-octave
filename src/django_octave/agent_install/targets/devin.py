"""``devin`` (alias ``windsurf``): ``.devin/mcp_config.json``, the shared skill, ``AGENTS.md``.

Facts from the Devin documentation (docs.devin.ai, which docs.windsurf.com redirects to;
read 2026-11-27) that shape this target:

* Project MCP servers live in ``.devin/mcp_config.json`` (a ``.devin/mcp_config.local.json``
  override is gitignored; the user file is ``~/.config/devin/mcp_config.json``), under the
  key ``mcpServers``. A stdio entry has ``command`` (required), ``args``, ``env`` and
  ``disabled``; ``type`` is not documented for stdio, so it is left out.
* Project skills are read from ``.devin/skills`` and ``.agents/skills``, so the shared
  skill is used; ``AGENTS.md`` is read from the project root and below.
* Not documented: the directory a stdio server starts in, a project-directory variable,
  and any trust step for project config. So the project file carries no ``--root``.
"""

from __future__ import annotations

from django_octave.agent_assets import SKILL_NAME
from django_octave.agent_install.base import (
    SERVER_NAME,
    Block,
    InstallOptions,
    InstallPlan,
    JsonKey,
    PlannedFile,
    Target,
)
from django_octave.agent_install.targets.server_entry import stdio_entry
from django_octave.agent_install.targets.shared_skill import (
    SHARED_SKILLS_DIR,
    instructions,
    skill_files,
)

NOTES = (
    "The Devin docs do not say which directory a stdio MCP server starts in. The server "
    "works in the directory Devin starts it in; if it works in the wrong place, pass a "
    "`--server-command` that ends in `--root <project>`.",
    'Devin asks for approval before running an MCP tool by default ("MCP tools default '
    'to prompting for approval" in its docs).',
)


def _plan(options: InstallOptions) -> InstallPlan:
    skill_path = f"{SHARED_SKILLS_DIR}/{SKILL_NAME}/SKILL.md"
    key = ("mcpServers", SERVER_NAME)
    files = [
        *skill_files(options.root),
        PlannedFile(
            options.root / "AGENTS.md", Block(instructions(skill_path), "markdown")
        ),
        PlannedFile(
            options.root / ".devin" / "mcp_config.json",
            JsonKey(key, stdio_entry(options.server_command, with_type=False)),
        ),
    ]
    if options.user_path is not None:
        entry = stdio_entry(options.server_command, str(options.root), with_type=False)
        files.append(
            PlannedFile(options.user_path, JsonKey(key, entry), user_level=True)
        )
    return InstallPlan(files=tuple(files), notes=NOTES)


TARGET = Target(
    name="devin",
    summary="The server in .devin/mcp_config.json, the skill in .agents/skills and AGENTS.md.",
    plan=_plan,
    aliases=("windsurf",),
    alias_note="`{typed}` is the former name of `{name}`: the Windsurf docs now live at docs.devin.ai.",
)
