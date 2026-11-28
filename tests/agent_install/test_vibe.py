"""The ``vibe`` target: a [[mcp_servers]] entry in .vibe/config.toml, shared skill, AGENTS.md."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest
from typer.testing import CliRunner

from django_octave.agent_install.base import DEFAULT_SERVER_COMMAND, InstallOptions
from django_octave.agent_install.edits import MARKERS
from django_octave.agent_install.targets import TARGETS, get_target
from django_octave.agent_install.targets.vibe import SERVER_NAME, server_block
from django_octave.cli import app

runner = CliRunner()
SKILL_DIR = ".agents/skills/django-octave"
TOML_BEGIN, TOML_END = MARKERS["toml"]


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    root.mkdir()
    return root


def _install(project: Path, *args: str, expect: int = 0) -> str:
    result = runner.invoke(
        app, ["agent-install", "--target", "vibe", "--path", str(project), *args]
    )
    assert result.exit_code == expect, result.output
    return result.output


def _flat(text: str) -> str:
    return " ".join(text.split())


def _servers(path: Path) -> list[dict]:
    return tomllib.loads(path.read_text(encoding="utf-8")).get("mcp_servers", [])


def _tree(directory: Path) -> dict[str, bytes]:
    return {
        p.relative_to(directory).as_posix(): p.read_bytes()
        for p in sorted(directory.rglob("*"))
        if p.is_file()
    }


def test_the_entry_is_an_array_of_tables_with_name_transport_command_and_args() -> None:
    data = tomllib.loads(server_block(DEFAULT_SERVER_COMMAND))

    assert data == {
        "mcp_servers": [
            {
                "name": "django_octave",
                "transport": "stdio",
                "command": "uvx",
                "args": ["--from", "django-octave[mcp]", "django-octave-mcp"],
            }
        ]
    }


def test_a_root_is_added_only_for_the_user_file() -> None:
    assert "--root" not in server_block(DEFAULT_SERVER_COMMAND)
    assert tomllib.loads(server_block(DEFAULT_SERVER_COMMAND, root="/p"))[
        "mcp_servers"
    ][0]["args"][-2:] == ["--root", "/p"]


def test_the_target_is_registered() -> None:
    assert "vibe" in TARGETS


def test_the_plan_has_the_project_config_the_shared_skill_and_agents_md(
    project: Path,
) -> None:
    plan = get_target("vibe").plan(InstallOptions(target="vibe", root=project))

    paths = {p.path.relative_to(project).as_posix() for p in plan.files}
    assert paths == {
        ".vibe/config.toml",
        "AGENTS.md",
        f"{SKILL_DIR}/SKILL.md",
        f"{SKILL_DIR}/references/commands.md",
        f"{SKILL_DIR}/references/fields.md",
    }


def test_installing_writes_the_project_config_and_no_plugin(project: Path) -> None:
    _install(project)

    (entry,) = _servers(project / ".vibe" / "config.toml")
    assert entry["name"] == SERVER_NAME and entry["transport"] == "stdio"
    text = (project / ".vibe" / "config.toml").read_text()
    assert text.startswith(TOML_BEGIN) and text.rstrip().endswith(TOML_END)
    assert not (project / ".vibe" / "plugins").exists()  # the config route is enough


def test_the_notes_explain_trust_the_user_only_add_command_and_enable_mcp(
    project: Path,
) -> None:
    output = _flat(_install(project))

    assert "only from a trusted folder" in output
    assert "vibe --trust" in output
    assert "programmatic mode never prompts" in output
    assert "vibe mcp add" in output and "writes only your user config" in output
    assert "enable_mcp" in output


def test_the_users_own_servers_and_settings_are_kept_and_ours_is_added(
    project: Path,
) -> None:
    (project / ".vibe").mkdir()
    mine = 'active_model = "x"\n\n[[mcp_servers]]\nname = "fetch_server"\ntransport = "stdio"\ncommand = "uvx"\nargs = ["mcp-server-fetch"]\n'
    (project / ".vibe" / "config.toml").write_text(mine, encoding="utf-8")

    _install(project)

    text = (project / ".vibe" / "config.toml").read_text()
    assert text.startswith(mine)
    data = tomllib.loads(text)
    assert data["active_model"] == "x"
    assert [s["name"] for s in data["mcp_servers"]] == ["fetch_server", SERVER_NAME]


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


def test_changing_the_server_command_updates_our_entry_in_place(project: Path) -> None:
    _install(project)

    _install(project, "--server-command", "uv run django-octave-mcp")

    (entry,) = _servers(project / ".vibe" / "config.toml")
    assert entry["command"] == "uv" and entry["args"] == ["run", "django-octave-mcp"]


def test_an_entry_with_our_name_outside_our_block_is_refused_and_nothing_is_written(
    project: Path,
) -> None:
    (project / ".vibe").mkdir()
    mine = f'[[mcp_servers]]\nname = "{SERVER_NAME}"\ntransport = "stdio"\ncommand = "mine"\n'
    (project / ".vibe" / "config.toml").write_text(mine, encoding="utf-8")
    before = _tree(project)

    output = _flat(_install(project, expect=1))

    assert "outside the django-octave block" in output
    assert _tree(project) == before
    assert not (project / "AGENTS.md").exists()


def test_invalid_toml_is_refused(project: Path) -> None:
    (project / ".vibe").mkdir()
    (project / ".vibe" / "config.toml").write_text("= = nope", encoding="utf-8")

    assert "is not valid TOML" in _flat(_install(project, expect=1))


def test_the_skill_is_shared_with_the_agents_md_target(project: Path) -> None:
    runner.invoke(
        app, ["agent-install", "--target", "agents-md", "--path", str(project)]
    )

    output = _flat(_install(project))

    assert f"Already up to date: {SKILL_DIR}/SKILL.md" in output


def test_the_user_file_is_written_only_when_asked_with_the_project_as_root(
    project: Path, tmp_path: Path
) -> None:
    user_file = tmp_path / "home" / ".vibe" / "config.toml"
    user_file.parent.mkdir(parents=True)
    user_file.write_text('active_model = "mine"\n', encoding="utf-8")
    _install(project)
    assert user_file.read_text() == 'active_model = "mine"\n'

    _install(project, "--user-config", str(user_file))

    data = tomllib.loads(user_file.read_text())
    assert data["active_model"] == "mine"
    assert data["mcp_servers"][0]["args"][-2:] == ["--root", str(project.resolve())]


def test_a_dry_run_writes_nothing(project: Path, tmp_path: Path) -> None:
    user_file = tmp_path / "u.toml"

    _install(project, "--dry-run", "--user-config", str(user_file))

    assert _tree(project) == {} and not user_file.exists()
