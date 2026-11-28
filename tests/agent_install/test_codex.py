"""The ``codex`` target: .codex/config.toml block, the shared skill, and AGENTS.md."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest
from typer.testing import CliRunner

from django_octave.agent_install.base import (
    DEFAULT_SERVER_COMMAND,
    Block,
    InstallOptions,
)
from django_octave.agent_install.edits import MARKERS
from django_octave.agent_install.targets import TARGETS, get_target
from django_octave.agent_install.targets.codex import (
    SERVER_TABLE,
    TRUST_NOTE,
    server_block,
)
from django_octave.agent_install.targets.server_entry import toml_array, toml_string
from django_octave.cli import app

runner = CliRunner()
TOML_BEGIN, TOML_END = MARKERS["toml"]
SKILL_DIR = ".agents/skills/django-octave"


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    root.mkdir()
    return root


def _install(project: Path, *args: str, expect: int = 0) -> str:
    result = runner.invoke(
        app, ["agent-install", "--target", "codex", "--path", str(project), *args]
    )
    assert result.exit_code == expect, result.output
    return result.output


def _flat(text: str) -> str:
    return " ".join(text.split())


def _config(project: Path) -> dict:
    return tomllib.loads(
        (project / ".codex" / "config.toml").read_text(encoding="utf-8")
    )


def _tree(directory: Path) -> dict[str, bytes]:
    return {
        p.relative_to(directory).as_posix(): p.read_bytes()
        for p in sorted(directory.rglob("*"))
        if p.is_file()
    }


# --- TOML helpers ------------------------------------------------------------------


@pytest.mark.parametrize(
    "value", ["plain", 'a"quote', "back\\slash", "new\nline", "é — 日本", "tab\t"]
)
def test_toml_strings_round_trip_through_a_real_toml_parser(value: str) -> None:
    assert tomllib.loads(f"k = {toml_string(value)}")["k"] == value


def test_a_toml_array_of_awkward_strings_round_trips() -> None:
    values = ["--from", "django-octave[mcp]", 'say "hi"', "C:\\path"]

    assert tomllib.loads(f"k = {toml_array(values)}")["k"] == values


# --- the table ---------------------------------------------------------------------


def test_the_table_is_valid_toml_with_command_and_args() -> None:
    data = tomllib.loads(server_block(DEFAULT_SERVER_COMMAND))

    assert data == {
        "mcp_servers": {
            SERVER_TABLE: {
                "command": "uvx",
                "args": ["--from", "django-octave[mcp]", "django-octave-mcp"],
            }
        }
    }


def test_the_table_name_uses_an_underscore_because_only_those_appear_in_the_docs() -> (
    None
):
    assert SERVER_TABLE == "django_octave"
    assert f"[mcp_servers.{SERVER_TABLE}]" in server_block(DEFAULT_SERVER_COMMAND)


def test_a_root_is_added_only_when_asked_and_not_when_the_command_has_one() -> None:
    assert "--root" not in server_block(DEFAULT_SERVER_COMMAND)
    assert tomllib.loads(server_block(DEFAULT_SERVER_COMMAND, root="/p"))[
        "mcp_servers"
    ][SERVER_TABLE]["args"][-2:] == ["--root", "/p"]
    own = server_block(("django-octave-mcp", "--root", "/mine"), root="/p")
    assert tomllib.loads(own)["mcp_servers"][SERVER_TABLE]["args"] == [
        "--root",
        "/mine",
    ]


# --- the plan ----------------------------------------------------------------------


def test_the_target_is_registered_with_a_summary() -> None:
    assert "codex" in TARGETS
    assert ".codex/config.toml" in get_target("codex").summary


def test_the_plan_covers_the_config_the_shared_skill_and_agents_md(
    project: Path,
) -> None:
    plan = get_target("codex").plan(InstallOptions(target="codex", root=project))

    paths = {p.path.relative_to(project).as_posix() for p in plan.files}
    assert paths == {
        ".codex/config.toml",
        "AGENTS.md",
        f"{SKILL_DIR}/SKILL.md",
        f"{SKILL_DIR}/references/commands.md",
        f"{SKILL_DIR}/references/fields.md",
    }
    config = next(p for p in plan.files if p.path.name == "config.toml")
    assert isinstance(config.edit, Block) and config.edit.style == "toml"


def test_the_plan_carries_the_trust_notice(project: Path) -> None:
    plan = get_target("codex").plan(InstallOptions(target="codex", root=project))

    assert plan.notes == (TRUST_NOTE,)
    assert "only when the project is trusted" in TRUST_NOTE
    assert "trust_level" in TRUST_NOTE
    assert "do not say how a project first becomes trusted" in TRUST_NOTE


def test_a_user_config_adds_a_user_level_file_with_the_project_as_root(
    project: Path, tmp_path: Path
) -> None:
    user_file = tmp_path / "home" / "config.toml"
    options = InstallOptions(target="codex", root=project, user_path=user_file)

    plan = get_target("codex").plan(options)

    user = [p for p in plan.files if p.user_level]
    assert [p.path for p in user] == [user_file]
    args = tomllib.loads(user[0].edit.body)["mcp_servers"][SERVER_TABLE]["args"]  # type: ignore[union-attr]
    assert args[-2:] == ["--root", str(project)]
    assert all(not p.user_level for p in plan.files if p.path != user_file)


# --- applying it -------------------------------------------------------------------


def test_installing_writes_the_config_the_skill_and_agents_md(project: Path) -> None:
    output = _install(project)

    assert _config(project)["mcp_servers"][SERVER_TABLE]["command"] == "uvx"
    assert (project / SKILL_DIR / "SKILL.md").is_file()
    assert MARKERS["markdown"][0] in (project / "AGENTS.md").read_text()
    text = (project / ".codex" / "config.toml").read_text()
    assert text.startswith(TOML_BEGIN) and text.rstrip().endswith(TOML_END)
    assert "Set up codex" in output


def test_the_trust_notice_is_printed_after_a_real_run_and_after_a_dry_run(
    project: Path,
) -> None:
    real = _flat(_install(project))
    dry = _flat(_install(project, "--dry-run"))

    for output in (real, dry):
        assert "only when the project is trusted" in output
        assert "trust_level" in output


def test_the_users_own_codex_settings_are_kept_byte_for_byte(project: Path) -> None:
    mine = 'model = "o-mine"\n\n[profiles.fast]\nspeed = 1\n\n[mcp_servers.other]\ncommand = "x"\n'
    (project / ".codex").mkdir()
    (project / ".codex" / "config.toml").write_text(mine, encoding="utf-8")

    _install(project)

    text = (project / ".codex" / "config.toml").read_text()
    data = tomllib.loads(text)
    assert text.startswith(mine)
    assert data["model"] == "o-mine"
    assert data["mcp_servers"]["other"] == {"command": "x"}
    assert data["mcp_servers"][SERVER_TABLE]["command"] == "uvx"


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


def test_changing_the_server_command_updates_the_block_in_place(project: Path) -> None:
    (project / ".codex").mkdir()
    (project / ".codex" / "config.toml").write_text("a = 1\n", encoding="utf-8")
    _install(project)

    _install(project, "--server-command", "uv run django-octave-mcp")

    text = (project / ".codex" / "config.toml").read_text()
    table = tomllib.loads(text)["mcp_servers"][SERVER_TABLE]
    assert table == {"command": "uv", "args": ["run", "django-octave-mcp"]}
    assert text.count(TOML_BEGIN) == 1
    assert tomllib.loads(text)["a"] == 1


def test_the_same_table_outside_our_block_is_refused_and_nothing_is_written(
    project: Path,
) -> None:
    (project / ".codex").mkdir()
    mine = f'[mcp_servers.{SERVER_TABLE}]\ncommand = "mine"\n'
    (project / ".codex" / "config.toml").write_text(mine, encoding="utf-8")
    before = _tree(project)

    output = _flat(_install(project, expect=1))

    assert "outside the django-octave block" in output
    assert _tree(project) == before
    assert not (project / "AGENTS.md").exists()


def test_a_config_that_is_not_valid_toml_is_refused(project: Path) -> None:
    (project / ".codex").mkdir()
    (project / ".codex" / "config.toml").write_text("this = = broken", encoding="utf-8")
    before = _tree(project)

    output = _flat(_install(project, expect=1))

    assert "is not valid TOML" in output
    assert _tree(project) == before


def test_a_server_command_with_quotes_still_gives_valid_toml(project: Path) -> None:
    _install(project, "--server-command", """uv run --with 'a "b"' django-octave-mcp""")

    args = _config(project)["mcp_servers"][SERVER_TABLE]["args"]
    assert 'a "b"' in args


# --- user-level file ---------------------------------------------------------------


def test_nothing_outside_the_project_is_written_without_user_config(
    project: Path, tmp_path: Path
) -> None:
    _install(project)

    assert [p.name for p in tmp_path.iterdir()] == ["proj"]


def test_the_user_level_file_is_written_when_asked_and_keeps_the_users_settings(
    project: Path, tmp_path: Path
) -> None:
    home = tmp_path / "home" / ".codex"
    home.mkdir(parents=True)
    user_file = home / "config.toml"
    user_file.write_text('model = "mine"\n', encoding="utf-8")

    output = _install(project, "--user-config", str(user_file))

    data = tomllib.loads(user_file.read_text())
    assert data["model"] == "mine"
    args = data["mcp_servers"][SERVER_TABLE]["args"]
    assert args[-2:] == ["--root", str(project.resolve())]
    # Shown in full because it is outside the project; Rich may wrap a long path mid-word.
    assert "".join(str(user_file.resolve()).split()) in "".join(output.split())


def test_a_dry_run_with_a_user_config_writes_neither_file(
    project: Path, tmp_path: Path
) -> None:
    user_file = tmp_path / "home" / "config.toml"

    _install(project, "--user-config", str(user_file), "--dry-run")

    assert not user_file.exists()
    assert not (project / ".codex").exists()


def test_a_broken_user_file_stops_the_whole_install(
    project: Path, tmp_path: Path
) -> None:
    user_file = tmp_path / "config.toml"
    user_file.write_text("= = nope", encoding="utf-8")

    output = _flat(_install(project, "--user-config", str(user_file), expect=1))

    assert "is not valid TOML" in output
    assert not (project / ".codex").exists()
    assert not (project / "AGENTS.md").exists()


# --- sharing the skill -------------------------------------------------------------


def test_the_skill_is_shared_with_the_agents_md_target_and_found_unchanged(
    project: Path,
) -> None:
    runner.invoke(
        app, ["agent-install", "--target", "agents-md", "--path", str(project)]
    )
    before = {
        p: p.stat().st_mtime_ns for p in (project / SKILL_DIR).rglob("*") if p.is_file()
    }

    output = _flat(_install(project))

    assert f"Already up to date: {SKILL_DIR}/SKILL.md" in output
    assert {
        p: p.stat().st_mtime_ns for p in (project / SKILL_DIR).rglob("*") if p.is_file()
    } == before
    assert (project / "AGENTS.md").read_text().count(MARKERS["markdown"][0]) == 1
