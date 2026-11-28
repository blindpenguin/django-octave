"""The ``devin`` target and its ``windsurf`` alias."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from django_octave.agent_install.base import InstallOptions
from django_octave.agent_install.targets import TARGETS, get_target
from django_octave.cli import app

runner = CliRunner()
SKILL_DIR = ".agents/skills/django-octave"
EXPECTED_ENTRY = {
    "command": "uvx",
    "args": ["--from", "django-octave[mcp]", "django-octave-mcp"],
}


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    root.mkdir()
    return root


def _install(project: Path, *args: str, target: str = "devin", expect: int = 0) -> str:
    result = runner.invoke(
        app, ["agent-install", "--target", target, "--path", str(project), *args]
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


def test_the_target_is_registered_under_devin_and_resolves_the_old_name() -> None:
    assert (
        "devin" in TARGETS and "windsurf" not in TARGETS
    )  # listed once, by its own name
    assert get_target("windsurf") is get_target("devin")
    assert get_target("WindSurf").name == "devin"


def test_the_entry_is_in_devin_mcp_config_json_without_a_type_or_a_root(
    project: Path,
) -> None:
    _install(project)

    data = json.loads((project / ".devin" / "mcp_config.json").read_text())
    assert data == {
        "mcpServers": {"django-octave": EXPECTED_ENTRY}
    }  # `type` is undocumented


def test_the_shared_skill_and_agents_md_are_installed(project: Path) -> None:
    _install(project)

    assert (project / SKILL_DIR / "SKILL.md").is_file()
    assert "django-octave" in (project / "AGENTS.md").read_text()
    assert not (project / ".windsurf").exists()  # the legacy folder is not written


def test_the_notes_say_what_the_docs_leave_open(project: Path) -> None:
    output = _flat(_install(project))

    assert "do not say which directory a stdio MCP server starts in" in output
    assert "prompting for approval" in output


def test_the_old_name_works_and_says_it_is_the_old_name(project: Path) -> None:
    output = _flat(_install(project, target="windsurf"))

    # Rich renders inline code without its backticks.
    assert "windsurf is the former name of devin" in output
    assert "docs.devin.ai" in output
    assert "Set up devin" in output
    assert (project / ".devin" / "mcp_config.json").is_file()


def test_no_alias_note_is_printed_when_the_real_name_is_used(project: Path) -> None:
    assert "former name" not in _flat(_install(project))


def test_the_alias_is_case_insensitive_and_still_notes_it(project: Path) -> None:
    assert "former name" in _flat(_install(project, target="WINDSURF"))


def test_a_second_run_changes_nothing_and_both_names_give_the_same_files(
    project: Path,
) -> None:
    _install(project)
    before = _tree(project)

    output = _flat(_install(project, target="windsurf"))

    assert _tree(project) == before
    assert output.count("Already up to date:") == 5


def test_other_servers_in_an_existing_config_are_kept(project: Path) -> None:
    (project / ".devin").mkdir()
    mine = {"mcpServers": {"my-tools": {"command": "python", "args": ["./s.py"]}}}
    (project / ".devin" / "mcp_config.json").write_text(
        json.dumps(mine), encoding="utf-8"
    )

    _install(project)

    servers = json.loads((project / ".devin" / "mcp_config.json").read_text())[
        "mcpServers"
    ]
    assert servers["my-tools"] == mine["mcpServers"]["my-tools"]
    assert servers["django-octave"] == EXPECTED_ENTRY


def test_an_invalid_config_stops_everything(project: Path) -> None:
    (project / ".devin").mkdir()
    (project / ".devin" / "mcp_config.json").write_text("nope{", encoding="utf-8")
    before = _tree(project)

    assert "is not valid JSON" in _flat(_install(project, expect=1))
    assert _tree(project) == before


def test_a_dry_run_writes_nothing(project: Path) -> None:
    _install(project, "--dry-run")

    assert _tree(project) == {}


def test_the_user_file_is_written_only_when_asked_and_has_the_project_as_root(
    project: Path, tmp_path: Path
) -> None:
    user_file = tmp_path / "home" / ".config" / "devin" / "mcp_config.json"
    _install(project)
    assert not user_file.exists()

    _install(project, "--user-config", str(user_file))

    entry = json.loads(user_file.read_text())["mcpServers"]["django-octave"]
    assert entry["args"][-2:] == ["--root", str(project.resolve())]
    assert "type" not in entry


def test_the_plan_files_are_inside_the_project(project: Path) -> None:
    plan = get_target("devin").plan(InstallOptions(target="devin", root=project))

    assert all(p.path.is_relative_to(project) and not p.user_level for p in plan.files)
