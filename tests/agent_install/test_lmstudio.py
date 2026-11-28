"""The ``lmstudio`` target: a snippet and a deeplink; a file only with --user-config."""

from __future__ import annotations

import base64
import json
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import pytest
from typer.testing import CliRunner

from django_octave.agent_install.base import InstallOptions
from django_octave.agent_install.targets import TARGETS, get_target
from django_octave.agent_install.targets.lmstudio import NOTES, deeplink, snippet
from django_octave.cli import app

runner = CliRunner()


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    root.mkdir()
    return root


def _entry(project: Path) -> dict:
    return {
        "command": "uvx",
        "args": [
            "--from",
            "django-octave[mcp]",
            "django-octave-mcp",
            "--root",
            str(project.resolve()),
        ],
    }


def _install(project: Path, *args: str, expect: int = 0) -> str:
    result = runner.invoke(
        app, ["agent-install", "--target", "lmstudio", "--path", str(project), *args]
    )
    assert result.exit_code == expect, result.output
    return result.output


def _flat(text: str) -> str:
    return " ".join(text.split())


def _squash(text: str) -> str:
    return "".join(text.split())


def _tree(directory: Path) -> dict[str, bytes]:
    return {
        p.relative_to(directory).as_posix(): p.read_bytes()
        for p in sorted(directory.rglob("*"))
        if p.is_file()
    }


# --- the pieces --------------------------------------------------------------------


def test_the_snippet_is_the_entry_only_without_the_mcp_servers_wrapper() -> None:
    text = snippet({"command": "x", "args": ["a"]})

    assert "mcpServers" not in text
    assert json.loads("{" + text + "}") == {
        "django-octave": {"command": "x", "args": ["a"]}
    }


def test_the_deeplink_round_trips_to_a_bare_server_object() -> None:
    entry = {"command": "uvx", "args": ["--from", "django-octave[mcp]", "a+b/c=d"]}

    link = urlparse(deeplink(entry))
    query = parse_qs(link.query)

    assert (link.scheme, link.netloc) == (
        "lmstudio",
        "add_mcp",
    )  # underscore, as documented
    assert query["name"] == ["django-octave"]
    assert json.loads(base64.b64decode(query["config"][0])) == entry
    assert "mcpServers" not in unquote(link.query)  # a bare object, not a wrapped one


def test_the_deeplink_percent_encodes_base64_padding_and_symbols() -> None:
    entry = {"command": "uvx", "args": ["???>>>"]}

    config = deeplink(entry).split("config=")[1]

    assert not set(config) & {"=", "+", "/"}
    assert json.loads(base64.b64decode(unquote(config))) == entry


# --- the plan ----------------------------------------------------------------------


def test_the_target_is_registered() -> None:
    assert "lmstudio" in TARGETS


def test_without_user_config_no_file_is_planned(project: Path) -> None:
    plan = get_target("lmstudio").plan(InstallOptions(target="lmstudio", root=project))

    assert plan.files == ()
    assert plan.notes == NOTES
    assert len(plan.sections) == 1


def test_the_entry_has_no_type_and_names_the_project_as_root(project: Path) -> None:
    plan = get_target("lmstudio").plan(InstallOptions(target="lmstudio", root=project))

    section = plan.sections[0]
    assert "```json" in section and "## Paste into mcp.json" in section
    block = section.split("```json\n")[1].split("\n```")[0]
    entry = json.loads("{" + block + "}")["django-octave"]
    assert entry == {
        **_entry(project),
        "args": [*_entry(project)["args"][:-1], str(project)],
    }
    assert "type" not in entry


def test_a_user_config_adds_the_mcp_json_as_the_only_file(
    project: Path, tmp_path: Path
) -> None:
    target_file = tmp_path / ".lmstudio" / "mcp.json"

    plan = get_target("lmstudio").plan(
        InstallOptions(target="lmstudio", root=project, user_path=target_file)
    )

    assert [(p.path, p.user_level) for p in plan.files] == [(target_file, True)]


# --- the command -------------------------------------------------------------------


def test_the_command_prints_the_snippet_the_deeplink_and_the_notes_and_writes_nothing(
    project: Path, tmp_path: Path
) -> None:
    output = _install(project)

    squashed = _squash(output)
    assert "lmstudio://add_mcp?name=django-octave&config=" in squashed
    assert _squash('"django-octave": {') in squashed
    assert _squash(str(project.resolve())) in squashed
    assert _tree(project) == {}
    assert [p.name for p in tmp_path.iterdir()] == ["proj"]


def test_the_output_flags_the_unconfirmed_local_entry_and_gives_the_facts(
    project: Path,
) -> None:
    output = _flat(_install(project))

    assert "UNCONFIRMED" in output
    assert "never a local command/args entry" in output  # Rich drops the backticks
    assert "Program tab" in output and "Edit mcp.json" in output
    assert "0.3.17" in output and "0.4.0" in output
    assert "Allow calling servers from mcp.json" in output
    assert "~/.lmstudio/mcp.json" in output
    assert "smaller models" in output


def test_a_dry_run_prints_the_same_help_and_writes_nothing(project: Path) -> None:
    output = _install(project, "--dry-run")

    assert "lmstudio://add_mcp" in _squash(output)
    assert "UNCONFIRMED" in _flat(output)
    assert _tree(project) == {}


def test_the_mcp_json_is_written_only_when_asked_and_keeps_the_users_servers(
    project: Path, tmp_path: Path
) -> None:
    mcp_json = tmp_path / ".lmstudio" / "mcp.json"
    mcp_json.parent.mkdir()
    mcp_json.write_text(
        json.dumps({"mcpServers": {"hf": {"url": "https://huggingface.co/mcp"}}}),
        encoding="utf-8",
    )

    _install(project)
    assert json.loads(mcp_json.read_text()) == {
        "mcpServers": {"hf": {"url": "https://huggingface.co/mcp"}}
    }

    _install(project, "--user-config", str(mcp_json))
    servers = json.loads(mcp_json.read_text())["mcpServers"]
    assert servers["hf"] == {"url": "https://huggingface.co/mcp"}
    assert servers["django-octave"]["args"][-2:] == ["--root", str(project.resolve())]


def test_a_second_run_with_the_file_changes_nothing(
    project: Path, tmp_path: Path
) -> None:
    mcp_json = tmp_path / "mcp.json"
    _install(project, "--user-config", str(mcp_json))
    before = mcp_json.read_bytes()
    mtime = mcp_json.stat().st_mtime_ns

    output = _flat(_install(project, "--user-config", str(mcp_json)))

    assert mcp_json.read_bytes() == before and mcp_json.stat().st_mtime_ns == mtime
    assert "Already up to date:" in output


def test_an_invalid_mcp_json_is_refused_and_left_alone(
    project: Path, tmp_path: Path
) -> None:
    mcp_json = tmp_path / "mcp.json"
    mcp_json.write_text("{ nope", encoding="utf-8")

    output = _flat(_install(project, "--user-config", str(mcp_json), expect=1))

    assert "is not valid JSON" in output
    assert mcp_json.read_text() == "{ nope"


def test_a_custom_server_command_reaches_the_snippet(project: Path) -> None:
    output = _squash(_install(project, "--server-command", "uv run django-octave-mcp"))

    assert _squash('"command": "uv"') in output
    assert _squash('"run"') in output
