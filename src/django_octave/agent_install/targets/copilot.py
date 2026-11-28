"""``copilot``: GitHub Copilot in VS Code: the workspace ``.mcp.json``, ``.github/skills``, instructions.

Facts from the VS Code documentation (code.visualstudio.com/docs/agents/reference/
mcp-configuration and /agent-customization/*, read 2026-11-27) that shape this target:

* The current Copilot formats use the top-level key ``mcpServers``: the workspace
  ``.mcp.json`` and the user file ``~/.copilot/mcp-config.json``. ``.vscode/mcp.json``
  (key ``servers``) belongs to the deprecated Local harness (removal announced for
  February 2027) and is never written here.
* The guided "MCP: Add Server" offers the workspace ``.mcp.json`` only while the
  experimental setting ``chat.mcp.workspaceRootConfig.enabled`` is on, but an existing
  file "remains available when this setting is off".
* The Copilot harness reads skills from ``.github/skills`` (the shared ``.agents/skills``
  is listed for the Local harness only) and instructions from
  ``.github/copilot-instructions.md``.
* ``${workspaceFolder}`` is not documented for the portable ``.mcp.json`` and the start
  directory of a server is not stated, so the project file carries no ``--root``.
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
from django_octave.agent_install.targets.shared_skill import instructions, skill_files

SKILLS_DIR = ".github/skills"
INSTRUCTIONS_FILE = ".github/copilot-instructions.md"
SETTING = "chat.mcp.workspaceRootConfig.enabled"

SETTING_NOTE = (
    f'VS Code offers the workspace `.mcp.json` in "MCP: Add Server" only while the '
    f"experimental setting `{SETTING}` is on; a `.mcp.json` that already exists stays "
    "available when it is off. This target does not write `.vscode/mcp.json`, which "
    "belongs to the deprecated Local harness."
)


def _plan(options: InstallOptions) -> InstallPlan:
    skill_path = f"{SKILLS_DIR}/{SKILL_NAME}/SKILL.md"
    files = [
        *skill_files(options.root, SKILLS_DIR),
        PlannedFile(
            options.root / INSTRUCTIONS_FILE,
            Block(instructions(skill_path), "markdown"),
        ),
        PlannedFile(
            options.root / ".mcp.json",
            JsonKey(("mcpServers", SERVER_NAME), stdio_entry(options.server_command)),
        ),
    ]
    if options.user_path is not None:
        entry = stdio_entry(options.server_command, str(options.root))
        files.append(
            PlannedFile(
                options.user_path,
                JsonKey(("mcpServers", SERVER_NAME), entry),
                user_level=True,
            )
        )
    return InstallPlan(files=tuple(files), notes=(SETTING_NOTE,))


TARGET = Target(
    name="copilot",
    summary="The workspace .mcp.json, the skill in .github/skills and copilot-instructions.md.",
    plan=_plan,
)
