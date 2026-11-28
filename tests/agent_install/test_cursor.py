"""The ``cursor`` target: .cursor/mcp.json, an .mdc rule and an AGENTS.md block, no skill."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from django_octave.actions.registry import TOOLS
from django_octave.agent_install.base import InstallOptions, JsonKey, Whole
from django_octave.agent_install.edits import MARKERS, is_untouched
from django_octave.agent_install.targets import TARGETS, get_target
from django_octave.agent_install.targets.cursor import (
    PROJECT_ROOT,
    RULE_PATH,
    rule_text,
)
from django_octave.cli import app
from django_octave.fields.catalog import FIELD_TYPES

runner = CliRunner()
EXPECTED_ENTRY = {
    "type": "stdio",
    "command": "uvx",
    "args": [
        "--from",
        "django-octave[mcp]",
        "django-octave-mcp",
        "--root",
        "${workspaceFolder}",
    ],
}


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    root.mkdir()
    return root


def _install(project: Path, *args: str, expect: int = 0) -> str:
    result = runner.invoke(
        app, ["agent-install", "--target", "cursor", "--path", str(project), *args]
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


def _frontmatter(text: str) -> tuple[str, str]:
    match = re.match(r"---\n(.*?)\n---\n(.*)", text, re.DOTALL)
    assert match, "the rule must start with a frontmatter block"
    return match.group(1), match.group(2)


# --- the rule text -----------------------------------------------------------------


def test_the_frontmatter_is_valid_yaml_with_the_three_cursor_keys() -> None:
    yaml = pytest.importorskip("yaml")

    meta = yaml.safe_load(_frontmatter(rule_text())[0])

    assert set(meta) == {"description", "globs", "alwaysApply"}
    assert meta["alwaysApply"] is False
    assert (
        isinstance(meta["description"], str) and ".octave.toml" in meta["description"]
    )
    assert meta["globs"] == "apps/**/*.py,config/**/*.py"


def test_the_description_says_what_the_rule_is_for_and_when_to_use_it() -> None:
    description = rule_text().split("\n")[1].lower()

    assert "generate" in description and "use it when" in description


def test_the_rule_lists_every_tool_and_every_field_type_from_the_registry() -> None:
    body = _frontmatter(rule_text())[1]

    for name in TOOLS:
        assert f"| `{name}` |" in body
    for info in FIELD_TYPES:
        assert f"`{info.name}`" in body


def test_the_rule_does_not_point_at_itself() -> None:
    assert RULE_PATH not in rule_text()


def test_the_rule_names_no_other_vendor_and_stays_short() -> None:
    body = rule_text().lower()

    for vendor in (
        "claude",
        "codex",
        "copilot",
        "gemini",
        "windsurf",
        "devin",
        "mistral",
    ):
        assert vendor not in body
    assert len(rule_text().splitlines()) < 60


# --- the plan ----------------------------------------------------------------------


def test_the_target_is_registered() -> None:
    assert "cursor" in TARGETS


def test_the_plan_has_mcp_json_a_rule_and_agents_md_but_no_skill(project: Path) -> None:
    plan = get_target("cursor").plan(InstallOptions(target="cursor", root=project))

    paths = {p.path.relative_to(project).as_posix() for p in plan.files}
    assert paths == {".cursor/mcp.json", RULE_PATH, "AGENTS.md"}
    assert not any("SKILL.md" in p or "skills" in p for p in paths)


def test_the_rule_is_an_owned_mdc_file_and_the_entry_a_json_key(project: Path) -> None:
    plan = get_target("cursor").plan(InstallOptions(target="cursor", root=project))

    by_name = {p.path.name: p for p in plan.files}
    assert by_name["django-octave.mdc"].path.suffix == ".mdc"  # a plain .md is ignored
    assert isinstance(by_name["django-octave.mdc"].edit, Whole)
    key = by_name["mcp.json"].edit
    assert isinstance(key, JsonKey)
    assert key.key_path == ("mcpServers", "django-octave")
    assert dict(key.value) == EXPECTED_ENTRY


def test_the_server_is_told_to_work_in_the_workspace_folder() -> None:
    assert PROJECT_ROOT == "${workspaceFolder}"


def test_the_plan_says_why_there_is_no_skill(project: Path) -> None:
    plan = get_target("cursor").plan(InstallOptions(target="cursor", root=project))

    assert any("No skill is installed for Cursor" in note for note in plan.notes)


# --- applying it -------------------------------------------------------------------


def test_installing_writes_the_three_files(project: Path) -> None:
    output = _flat(_install(project))

    entry = json.loads((project / ".cursor" / "mcp.json").read_text())["mcpServers"][
        "django-octave"
    ]
    assert entry == EXPECTED_ENTRY
    rule = (project / RULE_PATH).read_text()
    assert rule.startswith("---\ndescription: ")
    assert is_untouched(rule)
    agents = (project / "AGENTS.md").read_text()
    assert MARKERS["markdown"][0] in agents and RULE_PATH in agents
    assert "Set up cursor" in output and "No skill is installed for Cursor" in output


def test_no_skill_folder_is_created(project: Path) -> None:
    _install(project)

    assert not (project / ".agents").exists()
    assert not (project / ".cursor" / "skills").exists()
    assert not list(project.rglob("SKILL.md"))


def test_other_servers_in_an_existing_mcp_json_are_kept(project: Path) -> None:
    (project / ".cursor").mkdir()
    mine = {"mcpServers": {"db": {"command": "db-server", "args": ["--ro"]}}}
    (project / ".cursor" / "mcp.json").write_text(
        json.dumps(mine, indent=2), encoding="utf-8"
    )

    _install(project)

    servers = json.loads((project / ".cursor" / "mcp.json").read_text())["mcpServers"]
    assert servers["db"] == mine["mcpServers"]["db"]
    assert servers["django-octave"] == EXPECTED_ENTRY


def test_a_second_run_changes_nothing(project: Path) -> None:
    _install(project)
    before = _tree(project)
    mtimes = {p: p.stat().st_mtime_ns for p in project.rglob("*") if p.is_file()}

    output = _flat(_install(project))

    assert _tree(project) == before
    assert {
        p: p.stat().st_mtime_ns for p in project.rglob("*") if p.is_file()
    } == mtimes
    assert output.count("Already up to date:") == 3


def test_the_users_agents_md_text_is_kept(project: Path) -> None:
    mine = "# Project rules\n\nAlways write tests.\n"
    (project / "AGENTS.md").write_text(mine, encoding="utf-8")

    _install(project)

    assert (project / "AGENTS.md").read_text().startswith(mine)


def test_a_rule_the_user_edited_is_refused_unless_forced(project: Path) -> None:
    _install(project)
    rule = project / RULE_PATH
    rule.write_text(rule.read_text() + "\nMy own rule line.\n", encoding="utf-8")
    before = _tree(project)

    output = _flat(_install(project, expect=1))

    assert "was edited since django-octave wrote it" in output
    assert _tree(project) == before

    _install(project, "--force")
    assert "My own rule line." not in rule.read_text()


def test_a_rule_file_we_did_not_write_is_refused(project: Path) -> None:
    (project / ".cursor" / "rules").mkdir(parents=True)
    (project / RULE_PATH).write_text(
        "---\ndescription: mine\n---\nmy rule\n", encoding="utf-8"
    )

    output = _flat(_install(project, expect=1))

    assert "was not written by django-octave" in output
    assert not (project / "AGENTS.md").exists()


def test_an_invalid_mcp_json_stops_the_install(project: Path) -> None:
    (project / ".cursor").mkdir()
    (project / ".cursor" / "mcp.json").write_text("{ no", encoding="utf-8")

    output = _flat(_install(project, expect=1))

    assert "mcp.json is not valid JSON" in output
    assert not (project / RULE_PATH).exists()


def test_a_dry_run_writes_nothing(project: Path) -> None:
    _install(project, "--dry-run")

    assert _tree(project) == {}


def test_a_custom_server_command_keeps_the_workspace_root(project: Path) -> None:
    _install(project, "--server-command", "uv run django-octave-mcp")

    entry = json.loads((project / ".cursor" / "mcp.json").read_text())["mcpServers"][
        "django-octave"
    ]
    assert entry["command"] == "uv"
    assert entry["args"] == ["run", "django-octave-mcp", "--root", "${workspaceFolder}"]


# --- user-level file ---------------------------------------------------------------


def test_the_global_mcp_json_is_written_only_when_asked_and_keeps_its_servers(
    project: Path, tmp_path: Path
) -> None:
    global_file = tmp_path / "home" / ".cursor" / "mcp.json"
    global_file.parent.mkdir(parents=True)
    global_file.write_text(
        '{"mcpServers": {"other": {"command": "o"}}}\n', encoding="utf-8"
    )

    _install(project)
    assert json.loads(global_file.read_text()) == {
        "mcpServers": {"other": {"command": "o"}}
    }

    _install(project, "--user-config", str(global_file))
    servers = json.loads(global_file.read_text())["mcpServers"]
    assert servers["other"] == {"command": "o"}
    assert (
        servers["django-octave"] == EXPECTED_ENTRY
    )  # ${workspaceFolder} works per workspace
