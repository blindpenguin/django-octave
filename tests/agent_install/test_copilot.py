"""The ``copilot`` target: workspace .mcp.json (never .vscode/mcp.json), .github/skills."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from django_octave.agent_install.base import InstallOptions, JsonKey
from django_octave.agent_install.edits import MARKERS
from django_octave.agent_install.targets import TARGETS, get_target
from django_octave.agent_install.targets.copilot import SETTING, SKILLS_DIR
from django_octave.cli import app

runner = CliRunner()
EXPECTED_ENTRY = {
    "type": "stdio",
    "command": "uvx",
    "args": ["--from", "django-octave[mcp]", "django-octave-mcp"],
}


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    root.mkdir()
    return root


def _install(project: Path, *args: str, expect: int = 0) -> str:
    result = runner.invoke(
        app, ["agent-install", "--target", "copilot", "--path", str(project), *args]
    )
    assert result.exit_code == expect, result.output
    return result.output


def _flat(text: str) -> str:
    return " ".join(text.split())


def _tree(directory: Path) -> dict[str, bytes]:
    return {
        p.relative_to(directory).as_posix(): p.read_bytes()
        for p in sorted(directory.rglob("*"))
        if p.is_file()
    }


def test_the_target_is_registered() -> None:
    assert "copilot" in TARGETS


def test_the_plan_covers_the_workspace_mcp_json_the_github_skill_and_the_instructions(
    project: Path,
) -> None:
    plan = get_target("copilot").plan(InstallOptions(target="copilot", root=project))

    paths = {p.path.relative_to(project).as_posix() for p in plan.files}
    assert paths == {
        ".mcp.json",
        ".github/copilot-instructions.md",
        f"{SKILLS_DIR}/django-octave/SKILL.md",
        f"{SKILLS_DIR}/django-octave/references/commands.md",
        f"{SKILLS_DIR}/django-octave/references/fields.md",
    }


def test_the_skill_goes_to_github_skills_not_the_shared_agents_directory(
    project: Path,
) -> None:
    _install(project)

    assert (project / ".github" / "skills" / "django-octave" / "SKILL.md").is_file()
    assert not (project / ".agents").exists()


def test_the_deprecated_vscode_mcp_json_is_never_planned_or_written(
    project: Path,
) -> None:
    plan = get_target("copilot").plan(InstallOptions(target="copilot", root=project))
    assert not any(".vscode" in p.path.parts for p in plan.files)

    _install(project)

    assert not (project / ".vscode").exists()


def test_the_entry_uses_mcp_servers_and_a_stdio_type_and_no_root(project: Path) -> None:
    _install(project)

    data = json.loads((project / ".mcp.json").read_text())
    assert list(data) == ["mcpServers"]  # not the deprecated top-level key "servers"
    assert data["mcpServers"]["django-octave"] == EXPECTED_ENTRY


def test_the_instructions_block_points_at_the_skill(project: Path) -> None:
    _install(project)

    text = (project / ".github" / "copilot-instructions.md").read_text()
    assert MARKERS["markdown"][0] in text
    assert f"{SKILLS_DIR}/django-octave/SKILL.md" in text


def test_the_note_names_the_experimental_setting_and_the_deprecated_file(
    project: Path,
) -> None:
    output = _flat(_install(project))

    assert SETTING in output
    assert "stays available when it is off" in output
    assert ".vscode/mcp.json" in output


def test_other_servers_and_the_users_instructions_are_kept(project: Path) -> None:
    (project / ".github").mkdir()
    mine = "# Copilot rules\n\nBe brief.\n"
    (project / ".github" / "copilot-instructions.md").write_text(mine, encoding="utf-8")
    (project / ".mcp.json").write_text(
        json.dumps({"mcpServers": {"db": {"command": "db"}}}), encoding="utf-8"
    )

    _install(project)

    assert (
        (project / ".github" / "copilot-instructions.md").read_text().startswith(mine)
    )
    servers = json.loads((project / ".mcp.json").read_text())["mcpServers"]
    assert servers["db"] == {"command": "db"} and "django-octave" in servers


def test_a_second_run_changes_nothing(project: Path) -> None:
    _install(project)
    before = _tree(project)
    mtimes = {p: p.stat().st_mtime_ns for p in project.rglob("*") if p.is_file()}

    output = _flat(_install(project))

    assert _tree(project) == before
    assert {
        p: p.stat().st_mtime_ns for p in project.rglob("*") if p.is_file()
    } == mtimes
    assert output.count("Already up to date:") == 5


def test_a_dry_run_writes_nothing(project: Path) -> None:
    _install(project, "--dry-run")

    assert _tree(project) == {}


def test_an_invalid_mcp_json_stops_everything(project: Path) -> None:
    (project / ".mcp.json").write_text("{ broken", encoding="utf-8")
    before = _tree(project)

    output = _flat(_install(project, expect=1))

    assert ".mcp.json is not valid JSON" in output
    assert _tree(project) == before


def test_the_user_level_file_is_written_only_when_asked_with_the_project_as_root(
    project: Path, tmp_path: Path
) -> None:
    user_file = tmp_path / "home" / ".copilot" / "mcp-config.json"
    _install(project)
    assert not user_file.exists()

    _install(project, "--user-config", str(user_file))

    entry = json.loads(user_file.read_text())["mcpServers"]["django-octave"]
    assert entry["args"][-2:] == ["--root", str(project.resolve())]
    plan = get_target("copilot").plan(
        InstallOptions(target="copilot", root=project, user_path=user_file)
    )
    user = [p for p in plan.files if p.user_level]
    assert len(user) == 1 and isinstance(user[0].edit, JsonKey)


def test_a_custom_server_command_reaches_the_workspace_file(project: Path) -> None:
    _install(project, "--server-command", "uv run django-octave-mcp")

    entry = json.loads((project / ".mcp.json").read_text())["mcpServers"][
        "django-octave"
    ]
    assert entry["command"] == "uv" and entry["args"] == ["run", "django-octave-mcp"]
