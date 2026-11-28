"""``django-octave agent-install`` with the ``agents-md`` target (and the shared skill)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from django_octave.agent_assets import skill_root
from django_octave.agent_install.edits import MARKERS, is_untouched
from django_octave.cli import app

runner = CliRunner()
SKILL_DIR = ".agents/skills/django-octave"
MD_BEGIN, MD_END = MARKERS["markdown"]


def _flat(text: str) -> str:
    return " ".join(text.split())


def _install(project: Path, *args: str, expect: int = 0) -> str:
    result = runner.invoke(app, ["agent-install", "--path", str(project), *args])
    assert result.exit_code == expect, result.output
    return result.output


def _tree(directory: Path) -> dict[str, bytes]:
    return {
        p.relative_to(directory).as_posix(): p.read_bytes()
        for p in sorted(directory.rglob("*"))
        if p.is_file()
    }


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    root.mkdir()
    return root


# --- what gets written -------------------------------------------------------------


def test_the_agents_md_target_writes_the_skill_and_an_agents_md_block(
    project: Path,
) -> None:
    output = _install(project, "--target", "agents-md")

    skill = project / SKILL_DIR
    assert (skill / "SKILL.md").is_file()
    assert (skill / "references" / "commands.md").is_file()
    assert (skill / "references" / "fields.md").is_file()
    agents = (project / "AGENTS.md").read_text(encoding="utf-8")
    assert MD_BEGIN in agents and MD_END in agents
    assert f"{SKILL_DIR}/SKILL.md" in agents
    assert "Set up agents-md" in output  # Rich shows inline code without backticks
    assert f"Created {SKILL_DIR}/SKILL.md" in _flat(output)


def test_the_installed_skill_is_the_packaged_one_plus_a_hash_line(
    project: Path,
) -> None:
    _install(project, "--target", "agents-md")

    for name in ("SKILL.md", "references/commands.md", "references/fields.md"):
        installed = (project / SKILL_DIR / name).read_text(encoding="utf-8")
        packaged = (skill_root() / name).read_text(encoding="utf-8")
        assert installed.startswith(packaged)
        assert re.search(r"<!-- django-octave:sha256=[0-9a-f]{64} -->\n\Z", installed)
        assert is_untouched(installed)
    assert (
        (project / SKILL_DIR / "SKILL.md")
        .read_text()
        .startswith("---\nname: django-octave\n")
    )


def test_nothing_is_written_outside_the_project(project: Path, tmp_path: Path) -> None:
    _install(project, "--target", "agents-md")

    assert [p.name for p in tmp_path.iterdir()] == ["proj"]


# --- dry run -----------------------------------------------------------------------


def test_a_dry_run_prints_the_plan_and_writes_nothing(project: Path) -> None:
    output = _install(project, "--target", "agents-md", "--dry-run")

    assert _tree(project) == {}
    flat = _flat(output)
    assert "Dry run" in flat and "Nothing was written." in flat
    assert "Would create (4)" in flat
    assert "• AGENTS.md" in flat


def test_the_plan_of_a_dry_run_lists_what_a_real_run_creates(
    project: Path, tmp_path: Path
) -> None:
    twin = tmp_path / "twin"
    twin.mkdir()

    plan = _install(project, "--target", "agents-md", "--dry-run")
    _install(twin, "--target", "agents-md")

    planned = sorted(re.findall(r"^\s*•\s+(\S+)", plan, flags=re.M))
    assert planned == sorted(_tree(twin))


# --- idempotent, and the users text ------------------------------------------------


def test_a_second_run_changes_nothing_and_says_so(project: Path) -> None:
    _install(project, "--target", "agents-md")
    before = _tree(project)
    mtimes = {p: p.stat().st_mtime_ns for p in project.rglob("*") if p.is_file()}

    output = _install(project, "--target", "agents-md")

    assert _tree(project) == before
    assert {
        p: p.stat().st_mtime_ns for p in project.rglob("*") if p.is_file()
    } == mtimes
    assert _flat(output).count("Already up to date:") == 4
    assert "Created" not in output


def test_the_users_own_agents_md_text_is_preserved_across_runs(project: Path) -> None:
    mine = "# Project rules\n\nAlways write tests.\n"
    (project / "AGENTS.md").write_text(mine, encoding="utf-8")

    _install(project, "--target", "agents-md")
    first = (project / "AGENTS.md").read_text(encoding="utf-8")
    _install(project, "--target", "agents-md")

    assert first.startswith(mine)
    assert (project / "AGENTS.md").read_text(encoding="utf-8") == first
    assert first.count(MD_BEGIN) == 1


def test_a_hand_edited_block_is_restored_without_touching_the_text_around_it(
    project: Path,
) -> None:
    _install(project, "--target", "agents-md")
    agents = project / "AGENTS.md"
    good = agents.read_text(encoding="utf-8")
    agents.write_text(
        f"before\n\n{good}\nafter\n".replace("generators", "TAMPERED"), encoding="utf-8"
    )

    _install(project, "--target", "agents-md")

    text = agents.read_text(encoding="utf-8")
    assert text.startswith("before\n\n")
    assert text.endswith("\nafter\n")
    assert "TAMPERED" not in text


# --- refusing --------------------------------------------------------------------


def test_an_edited_skill_file_is_refused_and_nothing_else_is_written(
    project: Path,
) -> None:
    _install(project, "--target", "agents-md")
    skill = project / SKILL_DIR / "SKILL.md"
    skill.write_text(
        skill.read_text(encoding="utf-8") + "my own note\n", encoding="utf-8"
    )
    (project / "AGENTS.md").unlink()
    before = _tree(project)

    output = _install(project, "--target", "agents-md", expect=1)

    assert "was edited since django-octave wrote it" in _flat(output)
    assert "--force" in output
    assert _tree(project) == before
    assert not (project / "AGENTS.md").exists()


def test_force_replaces_an_edited_skill_file(project: Path) -> None:
    _install(project, "--target", "agents-md")
    skill = project / SKILL_DIR / "SKILL.md"
    skill.write_text("my own skill\n", encoding="utf-8")

    _install(project, "--target", "agents-md", "--force")

    assert skill.read_text(encoding="utf-8").startswith("---\nname: django-octave\n")


def test_unbalanced_markers_in_agents_md_are_refused_and_the_skill_is_not_written(
    project: Path,
) -> None:
    (project / "AGENTS.md").write_text(f"{MD_BEGIN}\nunfinished\n", encoding="utf-8")
    before = _tree(project)

    output = _install(project, "--target", "agents-md", expect=1)

    assert "unbalanced or repeated" in _flat(output)
    assert _tree(project) == before


# --- options -------------------------------------------------------------------------


def test_a_missing_target_is_a_usage_error_naming_the_choices() -> None:
    result = runner.invoke(app, ["agent-install"])

    assert result.exit_code == 2
    assert "agents-md" in _flat(result.output)


def test_an_unknown_target_is_an_error_naming_the_valid_ones(project: Path) -> None:
    output = _install(project, "--target", "nope", expect=1)

    assert "Unknown target 'nope'" in _flat(output)
    assert "agents-md" in _flat(output)


def test_the_target_name_is_not_case_sensitive(project: Path) -> None:
    _install(project, "--target", "AGENTS-MD")

    assert (project / "AGENTS.md").is_file()


def test_a_project_directory_that_does_not_exist_is_an_error(tmp_path: Path) -> None:
    output = _install(tmp_path / "missing", "--target", "agents-md", expect=1)

    assert "does not exist" in _flat(output)


def test_the_project_defaults_to_the_current_directory(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["agent-install", "--target", "agents-md"])

    assert result.exit_code == 0, result.output
    assert (project / "AGENTS.md").is_file()


@pytest.mark.parametrize("value", ["", "   "])
def test_an_empty_server_command_is_refused(project: Path, value: str) -> None:
    output = _install(
        project, "--target", "agents-md", "--server-command", value, expect=1
    )

    assert "--server-command is empty" in _flat(output)
    assert _tree(project) == {}


def test_a_quoted_server_command_is_accepted(project: Path) -> None:
    _install(
        project,
        "--target",
        "agents-md",
        "--server-command",
        "uv run 'django-octave-mcp'",
    )

    assert (project / "AGENTS.md").is_file()


def test_the_command_does_not_need_a_django_octave_project(project: Path) -> None:
    assert not (project / ".octave.toml").exists()

    _install(project, "--target", "agents-md")

    assert (project / "AGENTS.md").is_file()
