"""The service behind ``agent-install`` and ``new --agent``."""

from __future__ import annotations

from pathlib import Path

import pytest

from django_octave.agent_install.base import DEFAULT_SERVER_COMMAND
from django_octave.agent_install.edits import InstallError
from django_octave.agent_install.service import (
    install_target,
    parse_server_command,
    resolve_agents,
)
from django_octave.agent_install.targets import UnknownTargetError
from django_octave.project.marker import new_marker, read_marker, write_marker


def _project_with_marker(root: Path) -> Path:
    write_marker(root, new_marker(database="sqlite", docker=False, multitenancy=False))
    return root


def test_resolve_agents_sorts_and_drops_duplicates() -> None:
    assert resolve_agents(["vibe", "claude", "vibe"]) == ("claude", "vibe")


def test_resolve_agents_maps_an_alias_to_its_target() -> None:
    assert resolve_agents(["windsurf", "devin"]) == ("devin",)


def test_resolve_agents_of_nothing_is_empty() -> None:
    assert resolve_agents([]) == ()


def test_resolve_agents_refuses_an_unknown_target_naming_the_known_ones() -> None:
    with pytest.raises(UnknownTargetError, match="claude"):
        resolve_agents(["claude", "emacs"])


def test_parse_server_command_defaults_and_splits_like_a_shell() -> None:
    assert parse_server_command(None) == DEFAULT_SERVER_COMMAND
    assert parse_server_command("uvx --from 'x y' tool") == (
        "uvx",
        "--from",
        "x y",
        "tool",
    )


@pytest.mark.parametrize("raw", ["", "   "])
def test_parse_server_command_refuses_an_empty_command(raw: str) -> None:
    with pytest.raises(InstallError, match="empty"):
        parse_server_command(raw)


def test_install_target_writes_inside_the_project_and_records_the_agent(
    tmp_path: Path,
) -> None:
    root = _project_with_marker(tmp_path)

    report = install_target(root, "claude")

    assert report.target == "claude"
    assert (root / ".mcp.json").is_file()
    marker = read_marker(root)
    assert marker is not None
    assert marker.agents == ("claude",)


def test_install_target_dry_run_writes_and_records_nothing(tmp_path: Path) -> None:
    root = _project_with_marker(tmp_path)
    before = (root / ".octave.toml").read_bytes()

    report = install_target(root, "claude", dry_run=True)

    assert report.result.created
    assert not (root / ".mcp.json").exists()
    assert (root / ".octave.toml").read_bytes() == before


def test_install_target_without_a_marker_creates_none(tmp_path: Path) -> None:
    install_target(tmp_path, "claude")

    assert (tmp_path / ".mcp.json").is_file()
    assert not (tmp_path / ".octave.toml").exists()


def test_install_target_says_so_when_the_marker_cannot_be_read(tmp_path: Path) -> None:
    (tmp_path / ".octave.toml").write_text("not = [valid", encoding="utf-8")

    report = install_target(tmp_path, "claude")

    assert (tmp_path / ".mcp.json").is_file()
    assert any("Could not record the agent" in note for note in report.notes)


def test_install_target_names_the_alias_note_when_an_alias_was_typed(
    tmp_path: Path,
) -> None:
    report = install_target(tmp_path, "windsurf")

    assert report.target == "devin"
    assert any("windsurf" in note.lower() for note in report.notes)


def test_install_target_twice_changes_nothing_the_second_time(tmp_path: Path) -> None:
    root = _project_with_marker(tmp_path)
    install_target(root, "codex")

    second = install_target(root, "codex")

    assert not second.result.created
    assert not second.result.modified
