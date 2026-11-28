"""The ``claude`` target: the skill in .claude/skills and the server in the project .mcp.json."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from django_octave.agent_install.apply import apply_plan
from django_octave.agent_install.base import (
    DEFAULT_SERVER_COMMAND,
    InstallOptions,
    JsonKey,
)
from django_octave.agent_install.edits import InstallError
from django_octave.agent_install.targets import TARGETS, get_target
from django_octave.agent_install.targets.claude import PROJECT_ROOT, server_entry
from django_octave.cli import app

runner = CliRunner()
SKILL_DIR = ".claude/skills/django-octave"
EXPECTED_ENTRY = {
    "type": "stdio",
    "command": "uvx",
    "args": [
        "--from",
        "django-octave[mcp]",
        "django-octave-mcp",
        "--root",
        "${CLAUDE_PROJECT_DIR:-.}",
    ],
}


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    root.mkdir()
    return root


def _install(project: Path, *args: str, expect: int = 0) -> str:
    result = runner.invoke(
        app, ["agent-install", "--target", "claude", "--path", str(project), *args]
    )
    assert result.exit_code == expect, result.output
    return result.output


def _tree(directory: Path) -> dict[str, bytes]:
    return {
        p.relative_to(directory).as_posix(): p.read_bytes()
        for p in sorted(directory.rglob("*"))
        if p.is_file()
    }


# --- the plan ----------------------------------------------------------------------


def test_the_target_is_registered_under_its_name() -> None:
    assert "claude" in TARGETS
    assert get_target("claude").name == "claude"


def test_the_plan_has_the_skill_under_dot_claude_and_a_project_mcp_entry(
    project: Path,
) -> None:
    plan = get_target("claude").plan(InstallOptions(target="claude", root=project))

    paths = {p.path.relative_to(project).as_posix() for p in plan.files}
    assert paths == {
        f"{SKILL_DIR}/SKILL.md",
        f"{SKILL_DIR}/references/commands.md",
        f"{SKILL_DIR}/references/fields.md",
        ".mcp.json",
    }
    (mcp,) = [p for p in plan.files if p.path.name == ".mcp.json"]
    assert isinstance(mcp.edit, JsonKey)
    assert mcp.edit.key_path == ("mcpServers", "django-octave")
    assert dict(mcp.edit.value) == EXPECTED_ENTRY


def test_the_server_is_told_to_work_in_the_project_directory() -> None:
    assert (
        PROJECT_ROOT == "${CLAUDE_PROJECT_DIR:-.}"
    )  # the documented form with a default
    assert server_entry(DEFAULT_SERVER_COMMAND) == EXPECTED_ENTRY


def test_a_custom_start_command_is_split_and_still_gets_the_root() -> None:
    entry = server_entry(("uv", "run", "django-octave-mcp"))

    assert entry["command"] == "uv"
    assert entry["args"] == [
        "run",
        "django-octave-mcp",
        "--root",
        "${CLAUDE_PROJECT_DIR:-.}",
    ]


def test_a_start_command_that_names_its_own_root_is_left_alone() -> None:
    entry = server_entry(("django-octave-mcp", "--root", "/srv/project"))

    assert entry["args"] == ["--root", "/srv/project"]


def test_the_plan_tells_the_user_about_the_approval_prompt(project: Path) -> None:
    plan = get_target("claude").plan(InstallOptions(target="claude", root=project))

    assert any("approve" in note and "claude" in note for note in plan.notes)


def test_a_user_config_path_is_not_used_and_the_plan_says_so(
    project: Path, tmp_path: Path
) -> None:
    options = InstallOptions(
        target="claude", root=project, user_path=tmp_path / "x.json"
    )

    plan = get_target("claude").plan(options)

    assert all(p.user_level is False for p in plan.files)
    assert any("--user-config is not used" in note for note in plan.notes)


# --- applying it -------------------------------------------------------------------


def test_installing_writes_the_skill_and_the_mcp_entry(project: Path) -> None:
    output = _install(project)

    assert (
        json.loads((project / ".mcp.json").read_text())["mcpServers"]["django-octave"]
        == EXPECTED_ENTRY
    )
    assert (
        (project / SKILL_DIR / "SKILL.md")
        .read_text()
        .startswith("---\nname: django-octave\n")
    )
    assert "Set up claude" in output
    assert "approve" in output


def test_other_servers_in_an_existing_mcp_json_are_kept(project: Path) -> None:
    mine = {
        "mcpServers": {
            "spec-workflow": {"type": "stdio", "command": "npx", "args": ["-y", "x"]}
        }
    }
    (project / ".mcp.json").write_text(
        json.dumps(mine, indent=2) + "\n", encoding="utf-8"
    )

    _install(project)

    servers = json.loads((project / ".mcp.json").read_text())["mcpServers"]
    assert servers["spec-workflow"] == mine["mcpServers"]["spec-workflow"]
    assert servers["django-octave"] == EXPECTED_ENTRY
    assert list(servers) == ["spec-workflow", "django-octave"]


def test_a_second_run_changes_nothing(project: Path) -> None:
    _install(project)
    before = _tree(project)
    mtimes = {p: p.stat().st_mtime_ns for p in project.rglob("*") if p.is_file()}

    output = " ".join(_install(project).split())

    assert _tree(project) == before
    assert {
        p: p.stat().st_mtime_ns for p in project.rglob("*") if p.is_file()
    } == mtimes
    assert output.count("Already up to date:") == 4


def test_a_dry_run_writes_nothing(project: Path) -> None:
    output = _install(project, "--dry-run")

    assert _tree(project) == {}
    assert "Nothing was written." in " ".join(output.split())


def test_an_invalid_mcp_json_stops_everything_before_a_file_is_written(
    project: Path,
) -> None:
    (project / ".mcp.json").write_text("{ not json", encoding="utf-8")
    before = _tree(project)

    output = " ".join(_install(project, expect=1).split())

    assert ".mcp.json is not valid JSON" in output
    assert _tree(project) == before
    assert not (project / ".claude").exists()


def test_a_custom_server_command_reaches_the_file(project: Path) -> None:
    _install(project, "--server-command", "uv run django-octave-mcp")

    entry = json.loads((project / ".mcp.json").read_text())["mcpServers"][
        "django-octave"
    ]
    assert entry["command"] == "uv"
    assert entry["args"][:2] == ["run", "django-octave-mcp"]


def test_changing_the_server_command_updates_only_our_entry(project: Path) -> None:
    _install(project)
    _install(project, "--server-command", "uv run django-octave-mcp")

    servers = json.loads((project / ".mcp.json").read_text())["mcpServers"]
    assert list(servers) == ["django-octave"]
    assert servers["django-octave"]["command"] == "uv"


# --- what must NOT be written ------------------------------------------------------


def test_no_claude_md_is_created_because_that_would_hide_an_existing_agents_md(
    project: Path,
) -> None:
    (project / "AGENTS.md").write_text("# My agent rules\n", encoding="utf-8")

    _install(project)

    assert not (project / "CLAUDE.md").exists()
    assert not (project / ".claude" / "CLAUDE.md").exists()
    assert (project / "AGENTS.md").read_text() == "# My agent rules\n"


def test_nothing_outside_the_project_is_written(project: Path, tmp_path: Path) -> None:
    _install(project)

    assert [p.name for p in tmp_path.iterdir()] == ["proj"]


def test_an_existing_claude_directory_is_kept_beside_the_skill(project: Path) -> None:
    (project / ".claude").mkdir()
    (project / ".claude" / "settings.json").write_text(
        '{"model": "x"}\n', encoding="utf-8"
    )

    _install(project)

    assert (project / ".claude" / "settings.json").read_text() == '{"model": "x"}\n'


def test_apply_plan_with_the_real_plan_is_idempotent_at_the_api_level(
    project: Path,
) -> None:
    plan = get_target("claude").plan(InstallOptions(target="claude", root=project))
    apply_plan(plan.files, root=project)

    second = apply_plan(plan.files, root=project)

    assert second.created == () and second.modified == ()


def test_an_edited_skill_file_is_refused(project: Path) -> None:
    _install(project)
    skill = project / SKILL_DIR / "SKILL.md"
    skill.write_text(skill.read_text() + "my note\n", encoding="utf-8")

    with pytest.raises(InstallError, match="was edited since django-octave wrote it"):
        plan = get_target("claude").plan(InstallOptions(target="claude", root=project))
        apply_plan(plan.files, root=project)
