"""``new --agent``: set up AI coding agents in the same run that creates the project."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest
from typer.testing import CliRunner

from django_octave.actions.inspect_project import InspectProjectArgs
from django_octave.actions.inspect_project import run as inspect_run
from django_octave.agent_install.targets import TARGETS
from django_octave.cli import app

runner = CliRunner()
BASE = ["-d", "sqlite", "--no-docker", "--no-multitenancy", "--no-frontend"]


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path_factory: pytest.TempPathFactory, monkeypatch) -> Path:
    """No test may read or write the real home directory."""
    home = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("HOME", str(home))
    return home


def _new(parent: Path, *extra: str, name: str = "demo", ok: bool = True):
    result = runner.invoke(app, ["new", name, *BASE, "--path", str(parent), *extra])
    if ok:
        assert result.exit_code == 0, result.output
    return result


def _files(root: Path) -> dict[str, bytes]:
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file() and "__pycache__" not in p.parts
    }


def _agents(root: Path) -> list[str]:
    data = tomllib.loads((root / ".octave.toml").read_text(encoding="utf-8"))
    return data.get("agents", {}).get("targets", [])


def test_new_without_agent_sets_up_no_agent_and_records_none(tmp_path: Path) -> None:
    result = _new(tmp_path)

    files = _files(tmp_path / "demo")
    assert ".mcp.json" not in files
    assert "AGENTS.md" not in files
    assert not any(name.startswith((".claude/", ".agents/")) for name in files)
    assert "agents" not in (tmp_path / "demo" / ".octave.toml").read_text("utf-8")
    assert "MCP server" not in result.output


def test_new_with_an_agent_equals_new_followed_by_agent_install(tmp_path: Path) -> None:
    together = tmp_path / "together"
    apart = tmp_path / "apart"
    _new(together, "--agent", "claude")
    _new(apart)
    done = runner.invoke(
        app, ["agent-install", "--target", "claude", "--path", str(apart / "demo")]
    )
    assert done.exit_code == 0, done.output

    assert _files(together / "demo") == _files(apart / "demo")
    assert _agents(together / "demo") == ["claude"]


@pytest.mark.parametrize("target", sorted(TARGETS))
def test_every_target_writes_only_inside_the_project(
    tmp_path: Path, _isolated_home: Path, target: str
) -> None:
    _new(tmp_path / "parent", "--agent", target)

    assert sorted(p.name for p in (tmp_path / "parent").iterdir()) == ["demo"]
    assert list(_isolated_home.iterdir()) == []  # no user-level file
    assert _agents(tmp_path / "parent" / "demo") == [target]


def test_duplicates_and_aliases_are_set_up_and_recorded_once(tmp_path: Path) -> None:
    _new(
        tmp_path,
        "--agent",
        "windsurf",
        "--agent",
        "devin",
        "--agent",
        "claude",
        "--agent",
        "claude",
    )

    assert _agents(tmp_path / "demo") == ["claude", "devin"]


def test_an_unknown_agent_is_refused_before_anything_is_written(tmp_path: Path) -> None:
    result = _new(tmp_path, "--agent", "claude", "--agent", "emacs", ok=False)

    assert result.exit_code != 0
    assert "emacs" in result.output
    assert not (tmp_path / "demo").exists()


def test_an_empty_server_command_is_refused_before_anything_is_written(
    tmp_path: Path,
) -> None:
    result = _new(
        tmp_path, "--agent", "claude", "--agent-server-command", " ", ok=False
    )

    assert result.exit_code != 0
    assert not (tmp_path / "demo").exists()


def test_the_server_command_is_used_and_the_default_warning_is_not_shown(
    tmp_path: Path,
) -> None:
    result = _new(
        tmp_path,
        "--agent",
        "claude",
        "--agent-server-command",
        "uvx --from ./local django-octave-mcp",
    )

    mcp = (tmp_path / "demo" / ".mcp.json").read_text(encoding="utf-8")
    assert "./local" in mcp
    assert "may not be published" not in " ".join(result.output.split())


def test_the_default_server_command_comes_with_a_pypi_warning(tmp_path: Path) -> None:
    result = _new(tmp_path, "--agent", "claude")

    text = " ".join(result.output.split())
    assert "django-octave[mcp]" in text  # square brackets are shown, not read as markup
    assert "may not be published" in text
    assert "--agent-server-command" in text


def test_a_server_command_without_agents_is_ignored(tmp_path: Path) -> None:
    result = _new(tmp_path, "--agent-server-command", "")

    assert result.exit_code == 0
    assert not (tmp_path / "demo" / ".mcp.json").exists()


def test_a_failing_agent_step_keeps_the_project_and_reports_it(tmp_path: Path) -> None:
    skill = tmp_path / "demo" / ".claude" / "skills" / "django-octave" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("my own file, not written by django-octave\n", encoding="utf-8")

    result = _new(tmp_path, "--agent", "claude", "--force", ok=False)

    assert result.exit_code != 0
    assert "Agent setup failed" in result.output
    assert (tmp_path / "demo" / "manage.py").is_file()
    assert skill.read_text(encoding="utf-8").startswith(
        "my own file"
    )  # --force is not passed on


def test_dry_run_lists_the_agent_files_and_writes_nothing(tmp_path: Path) -> None:
    result = _new(tmp_path, "--agent", "claude", "--dry-run")

    assert ".mcp.json" in result.output
    assert not (tmp_path / "demo").exists()


def test_inspect_project_reports_the_recorded_agents(tmp_path: Path) -> None:
    _new(tmp_path, "--agent", "vibe", "--agent", "claude")

    info = inspect_run(InspectProjectArgs(path=tmp_path / "demo"))

    assert info["marker"]["agents"] == ("claude", "vibe")  # type: ignore[index]
