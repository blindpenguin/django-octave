"""The target registry and the shared skill plan."""

from __future__ import annotations

from pathlib import Path

import pytest

from django_octave.agent_assets import skill_root
from django_octave.agent_install.apply import apply_plan
from django_octave.agent_install.base import InstallOptions, InstallPlan, Target, Whole
from django_octave.agent_install.targets import (
    HELPER_MODULES,
    TARGETS,
    UnknownTargetError,
    get_target,
)
from django_octave.agent_install.targets.shared_skill import (
    SHARED_SKILLS_DIR,
    instructions,
    skill_files,
)


def test_the_registry_lists_the_targets_sorted_by_name() -> None:
    assert list(TARGETS) == sorted(TARGETS)
    assert "agents-md" in TARGETS


@pytest.mark.parametrize("name", sorted(TARGETS))
def test_every_target_plans_files_inside_the_project_by_default(
    name: str, tmp_path: Path
) -> None:
    plan = get_target(name).plan(InstallOptions(target=name, root=tmp_path))

    assert isinstance(plan, InstallPlan)
    # A target either writes into the project or gives a snippet to paste (an app such as
    # LM Studio has no project files).
    assert plan.files or plan.sections
    for planned in plan.files:
        assert planned.user_level is False
        assert planned.path.is_relative_to(tmp_path), planned.path


def test_a_target_is_found_by_name_ignoring_case_and_surrounding_space() -> None:
    assert get_target("  AGENTS-md ") is TARGETS["agents-md"]


def test_an_unknown_target_lists_the_known_names() -> None:
    with pytest.raises(UnknownTargetError) as info:
        get_target("nope")

    assert "Choose one of: " in str(info.value)
    assert "agents-md" in str(info.value)
    assert info.value.code == "UnknownTargetError"


def test_the_helper_modules_are_not_targets() -> None:
    assert "shared_skill" in HELPER_MODULES
    assert all(isinstance(t, Target) for t in TARGETS.values())


def test_the_shared_skill_plans_every_packaged_file_under_the_skills_directory(
    tmp_path: Path,
) -> None:
    planned = {p.path.relative_to(tmp_path).as_posix() for p in skill_files(tmp_path)}

    packaged = {
        f"{SHARED_SKILLS_DIR}/django-octave/{rel}"
        for rel in ("SKILL.md", "references/commands.md", "references/fields.md")
    }
    assert planned == packaged
    assert all(isinstance(p.edit, Whole) for p in skill_files(tmp_path))
    assert (skill_root() / "SKILL.md").is_file()


def test_the_skill_can_be_planned_for_another_skills_directory(tmp_path: Path) -> None:
    planned = skill_files(tmp_path, ".claude/skills")

    assert (
        planned[0]
        .path.relative_to(tmp_path)
        .as_posix()
        .startswith(".claude/skills/django-octave/")
    )


def test_a_second_target_that_plans_the_same_skill_finds_it_unchanged(
    tmp_path: Path,
) -> None:
    first = apply_plan(skill_files(tmp_path), root=tmp_path)
    second = apply_plan(skill_files(tmp_path), root=tmp_path)

    assert len(first.created) == 3
    assert second.created == () and second.modified == ()
    assert len(second.unchanged) == 3


def test_the_instructions_are_short_neutral_and_point_at_the_skill() -> None:
    text = instructions(".agents/skills/django-octave/SKILL.md")

    assert text.startswith("## django-octave")
    assert "`.agents/skills/django-octave/SKILL.md`" in text
    assert "--dry-run" in text and "--force" in text
    assert len(text.splitlines()) < 15


def test_the_instructions_name_no_skill_file_when_none_is_installed() -> None:
    assert "SKILL.md" not in instructions()
    assert "full workflow" not in instructions()
