"""``agents-md``: instructions in ``AGENTS.md`` plus the shared skill; works with any agent."""

from __future__ import annotations

from django_octave.agent_assets import SKILL_NAME
from django_octave.agent_install.base import (
    Block,
    InstallOptions,
    InstallPlan,
    PlannedFile,
    Target,
)
from django_octave.agent_install.targets.shared_skill import (
    SHARED_SKILLS_DIR,
    instructions,
    skill_files,
)


def _plan(options: InstallOptions) -> InstallPlan:
    skill_path = f"{SHARED_SKILLS_DIR}/{SKILL_NAME}/SKILL.md"
    block = PlannedFile(
        options.root / "AGENTS.md", Block(instructions(skill_path), "markdown")
    )
    return InstallPlan(files=(*skill_files(options.root), block))


TARGET = Target(
    name="agents-md",
    summary="An AGENTS.md block and the skill in .agents/skills (read by many agents).",
    plan=_plan,
)
