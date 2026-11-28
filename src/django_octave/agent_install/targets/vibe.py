"""``vibe`` (Mistral Vibe): a ``[[mcp_servers]]`` entry in ``.vibe/config.toml``, the shared skill.

Facts from the Mistral Vibe documentation (docs.mistral.ai/vibe/code/cli/*, read directly
as page text on 2026-11-27) that shape this target:

* A server is a ``[[mcp_servers]]`` array-of-tables entry with ``name``, ``transport``
  (``stdio``), ``command`` and ``args``. A project can ship its own ``.vibe/config.toml``
  with MCP servers, but "project configuration is loaded only when its folder is trusted":
  Vibe asks on the first interactive start, ``vibe --trust`` trusts one run, and
  programmatic mode never prompts. Without trust it prints a warning and ignores the
  project config (also ``.agents/skills`` and ``AGENTS.md``).
* ``vibe mcp add`` writes only the user config (no project scope is documented).
* Skills are read from ``.vibe/skills`` and ``.agents/skills`` (trusted folders only), so
  the shared skill is used. ``AGENTS.md`` is read from the trusted folder up.
* ``enable_mcp = false`` (for instance by an administrator) blocks all MCP servers.
* The start directory of a stdio server is not stated, so the project block has no
  ``--root``. The docs show only underscores in server names, so ``django_octave``.
"""

from __future__ import annotations

from collections.abc import Sequence

from django_octave.agent_assets import SKILL_NAME
from django_octave.agent_install.base import (
    Block,
    InstallOptions,
    InstallPlan,
    PlannedFile,
    Target,
)
from django_octave.agent_install.targets.server_entry import toml_array, toml_string
from django_octave.agent_install.targets.shared_skill import (
    SHARED_SKILLS_DIR,
    instructions,
    skill_files,
)

SERVER_NAME = "django_octave"
UNIQUE = ("mcp_servers", "name")

NOTES = (
    "Vibe loads project configuration, `.agents/skills` and `AGENTS.md` only from a "
    "trusted folder. It asks the first time you start `vibe` here; `vibe --trust` trusts "
    "the folder for one run, and programmatic mode never prompts. Until then Vibe prints "
    "a warning and ignores them.",
    "`vibe mcp add` writes only your user config, so the project entry is written here "
    "instead. If `enable_mcp` is false (an administrator can set it) Vibe blocks all MCP "
    "servers.",
)


def server_block(command: Sequence[str], root: str | None = None) -> str:
    """The ``[[mcp_servers]]`` entry for ``command``; ``root`` adds ``--root`` (user file)."""
    program, *args = command
    if root is not None and "--root" not in args:
        args += ["--root", root]
    return "\n".join(
        [
            "[[mcp_servers]]",
            f"name = {toml_string(SERVER_NAME)}",
            'transport = "stdio"',
            f"command = {toml_string(program)}",
            f"args = {toml_array(args)}",
        ]
    )


def _plan(options: InstallOptions) -> InstallPlan:
    skill_path = f"{SHARED_SKILLS_DIR}/{SKILL_NAME}/SKILL.md"
    files = [
        *skill_files(options.root),
        PlannedFile(
            options.root / "AGENTS.md", Block(instructions(skill_path), "markdown")
        ),
        PlannedFile(
            options.root / ".vibe" / "config.toml",
            Block(server_block(options.server_command), "toml", unique=UNIQUE),
        ),
    ]
    if options.user_path is not None:
        body = server_block(options.server_command, root=str(options.root))
        files.append(
            PlannedFile(
                options.user_path, Block(body, "toml", unique=UNIQUE), user_level=True
            )
        )
    return InstallPlan(files=tuple(files), notes=NOTES)


TARGET = Target(
    name="vibe",
    summary="The server in .vibe/config.toml, the skill in .agents/skills and AGENTS.md.",
    plan=_plan,
)
