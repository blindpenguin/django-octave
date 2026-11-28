"""``cursor``: the server in ``.cursor/mcp.json``, a ``.mdc`` rule, and an ``AGENTS.md`` block.

Facts from the Cursor documentation (cursor.com/docs/context/mcp and /rules, read
2026-11-27) that shape this target:

* A project server lives in ``.cursor/mcp.json`` under ``mcpServers``; a stdio entry has
  ``type: "stdio"``, ``command`` and ``args``, and ``${workspaceFolder}`` expands in them.
* A project rule is a ``.mdc`` file in ``.cursor/rules`` (a plain ``.md`` there is
  ignored) whose frontmatter has ``description``, ``globs`` and ``alwaysApply``.
* ``AGENTS.md`` is read from the project root.
* The skills pages could not be read (they answered 404), so no ``SKILL.md`` is
  installed: the rule carries the guidance on its own.
"""

from __future__ import annotations

from django_octave.agent_assets.render import commands_table, field_type_list
from django_octave.agent_install.base import (
    SERVER_NAME,
    Block,
    InstallOptions,
    InstallPlan,
    JsonKey,
    PlannedFile,
    Target,
    Whole,
)
from django_octave.agent_install.targets.server_entry import stdio_entry
from django_octave.agent_install.targets.shared_skill import instructions

RULE_PATH = ".cursor/rules/django-octave.mdc"
PROJECT_ROOT = "${workspaceFolder}"
"""Cursor's variable for the open project, expanded in ``command`` and ``args``."""

_DESCRIPTION = (
    "Generate and extend Django REST API code with django-octave: apps, models, "
    "serializers, viewsets, permissions, actions, admin, tests, Celery tasks and a Vue "
    "frontend. Use it when adding or changing those in a project that has a "
    ".octave.toml file."
)
_GLOBS = "apps/**/*.py,config/**/*.py"


def rule_text() -> str:
    """The rule file: Cursor frontmatter, the shared instructions, and the tool table."""
    return "\n".join(
        [
            "---",
            f'description: "{_DESCRIPTION}"',
            f"globs: {_GLOBS}",
            "alwaysApply: false",
            "---",
            "",
            instructions(),
            "",
            "## Tools and commands",
            "",
            "If tools with these names are available (django-octave's MCP server), use "
            "them; otherwise run the command with `uvx django-octave <command>`. "
            "`list_field_types` describes the field syntax.",
            "",
            commands_table(),
            "",
            "## Fields",
            "",
            "Model fields are written `name:type[:option=value]`, for example "
            "`title:char:max=200` or `author:fk:to=Author`. Relations (`fk`, `o2o`, `m2m`) "
            f"need `to=`. The types are {field_type_list()}.",
        ]
    )


def _plan(options: InstallOptions) -> InstallPlan:
    entry = stdio_entry(options.server_command, PROJECT_ROOT)
    key = JsonKey(("mcpServers", SERVER_NAME), entry)
    files = [
        PlannedFile(options.root / ".cursor" / "mcp.json", key),
        PlannedFile(options.root / RULE_PATH, Whole(rule_text())),
        PlannedFile(
            options.root / "AGENTS.md", Block(instructions(RULE_PATH), "markdown")
        ),
    ]
    if options.user_path is not None:
        files.append(PlannedFile(options.user_path, key, user_level=True))
    notes = (
        "No skill is installed for Cursor: its skills documentation could not be read, "
        f"so the rule `{RULE_PATH}` carries the guidance instead.",
    )
    return InstallPlan(files=tuple(files), notes=notes)


TARGET = Target(
    name="cursor",
    summary="The server in .cursor/mcp.json, a .cursor/rules rule and an AGENTS.md block.",
    plan=_plan,
)
