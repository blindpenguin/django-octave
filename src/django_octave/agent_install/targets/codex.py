"""``codex``: the server in ``.codex/config.toml``, the skill in ``.agents/skills``, ``AGENTS.md``.

Facts from the Codex documentation (read 2026-11-27) that shape this target:

* A stdio server is a ``[mcp_servers.<name>]`` table with ``command`` and ``args``.
* A project's ``.codex/config.toml`` loads only when the project is trusted.
* The docs do not say which directory a stdio server starts in, so the project-level
  table carries no ``--root``: the server then works in the directory it is started in.
* The docs give no rule for server names and every example uses underscores, so the
  table is ``django_octave`` rather than ``django-octave``.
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

SERVER_TABLE = "django_octave"
"""The table name under ``mcp_servers``; underscores because the docs only show those."""

TRUST_NOTE = (
    "Codex loads a project's `.codex/config.toml` only when the project is trusted. If "
    "the django_octave server does not show up in Codex, trust the project (the Codex "
    "config reference lists `projects.<path>.trust_level`; the pages we read do not say "
    "how a project first becomes trusted) or write your user-level config with "
    "`--user-config ~/.codex/config.toml`."
)


def server_block(command: Sequence[str], root: str | None = None) -> str:
    """The ``[mcp_servers.django_octave]`` table for ``command``.

    ``root`` is added as ``--root`` for a user-level file, which belongs to no project
    and so cannot rely on the directory the server happens to start in.
    """
    program, *args = command
    if root is not None and "--root" not in args:
        args += ["--root", root]
    return "\n".join(
        [
            f"[mcp_servers.{SERVER_TABLE}]",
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
            options.root / ".codex" / "config.toml",
            Block(server_block(options.server_command), "toml"),
        ),
    ]
    if options.user_path is not None:
        user_block = server_block(options.server_command, root=str(options.root))
        files.append(
            PlannedFile(options.user_path, Block(user_block, "toml"), user_level=True)
        )
    return InstallPlan(files=tuple(files), notes=(TRUST_NOTE,))


TARGET = Target(
    name="codex",
    summary="The server in .codex/config.toml, the skill in .agents/skills and AGENTS.md.",
    plan=_plan,
)
