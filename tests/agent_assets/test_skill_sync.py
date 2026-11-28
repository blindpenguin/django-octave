"""The agent skill: valid against the Agent Skills spec, in sync with the code, neutral."""

from __future__ import annotations

import importlib.util
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from django_octave.actions.base import Action
from django_octave.actions.registry import TOOLS, input_schema
from django_octave.fields.catalog import FIELD_TYPES

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "sync_agent_assets.py"
SKILL_DIR = REPO / "src" / "django_octave" / "agent_assets" / "skills" / "django-octave"
SKILL = SKILL_DIR / "SKILL.md"
COMMANDS = SKILL_DIR / "references" / "commands.md"
FIELDS = SKILL_DIR / "references" / "fields.md"

# Limits of the Agent Skills specification (agentskills.io/specification).
NAME_RE = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
MAX_NAME, MAX_DESCRIPTION, MAX_BODY_LINES = 64, 1024, 500
ALLOWED_KEYS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}
# ~5000 tokens is the spec's recommendation for the body; four characters per token.
MAX_BODY_CHARS = 5000 * 4
VENDOR_NAMES = (
    "claude", "anthropic", "openai", "codex", "chatgpt", "gemini", "google", "cursor",
    "copilot", "github", "windsurf", "devin", "mistral", "vibe", "lm studio", "lmstudio",
    "ollama", "vscode", "vs code",
)  # fmt: skip


def _load_script():
    spec = importlib.util.spec_from_file_location("sync_agent_assets", SCRIPT)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


def _split(text: str) -> tuple[dict[str, str], str]:
    """The frontmatter (simple one-line ``key: value`` pairs) and the body."""
    match = re.match(r"---\n(.*?)\n---\n(.*)", text, re.DOTALL)
    assert match, "SKILL.md must start with a YAML frontmatter block"
    meta: dict[str, str] = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(": ")
        assert key and value, (
            f"frontmatter line is not a one-line 'key: value': {line!r}"
        )
        meta[key] = value
    return meta, match.group(2)


def _run_script(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], capture_output=True, text=True, cwd=REPO
    )


@pytest.fixture
def assets_copy(tmp_path: Path) -> Path:
    target = tmp_path / "django-octave"
    shutil.copytree(SKILL_DIR, target)
    return target


# --- in sync with the code ---------------------------------------------------------


def test_the_committed_skill_files_are_in_sync_with_the_code() -> None:
    result = _run_script("--check")

    assert result.returncode == 0, result.stderr
    assert result.stderr == ""


def test_check_fails_and_names_the_file_when_the_command_table_is_stale(
    assets_copy: Path,
) -> None:
    skill = assets_copy / "SKILL.md"
    skill.write_text(
        skill.read_text(encoding="utf-8").replace("| `add_model` |", "| `add_modell` |")
    )

    result = _run_script("--check", "--assets", str(assets_copy))

    assert result.returncode == 1
    assert "stale: SKILL.md" in result.stderr
    assert "uv run python scripts/sync_agent_assets.py" in result.stderr


@pytest.mark.parametrize("name", ["commands.md", "fields.md"])
def test_check_fails_when_a_reference_file_is_edited_or_missing(
    assets_copy: Path, name: str
) -> None:
    reference = assets_copy / "references" / name
    reference.write_text(reference.read_text(encoding="utf-8") + "\nhand edit\n")
    assert _run_script("--check", "--assets", str(assets_copy)).returncode == 1

    reference.unlink()
    result = _run_script("--check", "--assets", str(assets_copy))
    assert result.returncode == 1
    assert f"stale: references/{name}" in result.stderr


def test_writing_repairs_stale_files_and_a_second_run_changes_nothing(
    assets_copy: Path,
) -> None:
    (assets_copy / "references" / "commands.md").unlink()
    skill = assets_copy / "SKILL.md"
    skill.write_text(
        # Only the generated table is damaged: the script never touches the prose.
        skill.read_text(encoding="utf-8").replace("| `add_model` |", "| `add_x` |")
    )

    first = _run_script("--assets", str(assets_copy))
    second = _run_script("--assets", str(assets_copy))

    assert "updated: SKILL.md" in first.stdout
    assert "updated: references/commands.md" in first.stdout
    assert second.stdout == ""
    assert _run_script("--check", "--assets", str(assets_copy)).returncode == 0
    assert (assets_copy / "SKILL.md").read_text(encoding="utf-8") == SKILL.read_text(
        encoding="utf-8"
    )


def test_a_skill_without_its_marker_is_refused_with_a_message(
    assets_copy: Path,
) -> None:
    skill = assets_copy / "SKILL.md"
    skill.write_text(
        skill.read_text(encoding="utf-8").replace("<!-- generated:commands -->", "")
    )

    result = _run_script("--check", "--assets", str(assets_copy))

    assert result.returncode != 0
    assert "generated:commands" in result.stderr


def test_replace_block_changes_only_what_is_between_the_markers() -> None:
    script = _load_script()
    text = "before\n<!-- generated:x -->\nold\n<!-- /generated:x -->\nafter\n"

    once = script.replace_block(text, "x", "new")

    assert once == "before\n<!-- generated:x -->\nnew\n<!-- /generated:x -->\nafter\n"
    assert script.replace_block(once, "x", "new") == once


def test_replace_block_can_fill_an_inline_marker_pair() -> None:
    script = _load_script()
    text = "types: <!-- generated:t -->old<!-- /generated:t --> end"

    assert script.replace_block(text, "t", "`a`, `b`", inline=True) == (
        "types: <!-- generated:t -->`a`, `b`<!-- /generated:t --> end"
    )


# --- the Agent Skills spec ---------------------------------------------------------


def test_the_frontmatter_follows_the_agent_skills_spec() -> None:
    meta, _ = _split(SKILL.read_text(encoding="utf-8"))

    assert set(meta) <= ALLOWED_KEYS
    assert {"name", "description"} <= set(meta)
    assert NAME_RE.fullmatch(meta["name"])
    assert len(meta["name"]) <= MAX_NAME
    assert meta["name"] == SKILL_DIR.name  # the spec: the name matches the directory
    assert 1 <= len(meta["description"]) <= MAX_DESCRIPTION


def test_the_description_says_what_the_skill_does_and_when_to_use_it() -> None:
    description = _split(SKILL.read_text(encoding="utf-8"))[0]["description"].lower()

    assert "generate" in description
    assert "use it to" in description or "use when" in description
    assert (
        ".octave.toml" in description
    )  # a keyword that tells an agent when it applies


def test_the_body_stays_within_the_spec_recommendations() -> None:
    _, body = _split(SKILL.read_text(encoding="utf-8"))

    assert len(body.splitlines()) < MAX_BODY_LINES
    assert len(body) < MAX_BODY_CHARS


def test_relative_links_exist_and_are_one_level_deep() -> None:
    body = _split(SKILL.read_text(encoding="utf-8"))[1]
    links = re.findall(r"\]\(([^)#]+)\)", body)

    assert links
    for link in links:
        assert not link.startswith(("http", "/", "..")), link
        assert link.count("/") <= 1, f"{link} is nested more than one level deep"
        assert (SKILL_DIR / link).is_file(), link


# --- content -----------------------------------------------------------------------


def test_the_body_names_no_vendor_or_product() -> None:
    body = _split(SKILL.read_text(encoding="utf-8"))[1].lower()

    found = [
        name for name in VENDOR_NAMES if re.search(rf"\b{re.escape(name)}\b", body)
    ]
    assert found == []


def test_the_skill_prefers_tools_and_gives_the_command_fallback() -> None:
    body = _split(SKILL.read_text(encoding="utf-8"))[1]

    assert "(preferred)" in body
    assert "uvx django-octave" in body
    assert "--dry-run" in body
    assert "dry_run=false" in body


def test_the_small_model_advice_is_marked_as_a_recommendation_not_a_result() -> None:
    body = _split(SKILL.read_text(encoding="utf-8"))[1]

    assert "recommendation, not a measured result" in body


@pytest.mark.parametrize("name", sorted(TOOLS))
def test_every_tool_appears_in_the_skill_table_and_the_reference(name: str) -> None:
    assert f"| `{name}` |" in SKILL.read_text(encoding="utf-8")
    assert f"## `{name}`" in COMMANDS.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "name", sorted(n for n, t in TOOLS.items() if isinstance(t, Action))
)
def test_every_cli_command_appears_in_the_skill_and_the_reference(name: str) -> None:
    cli = TOOLS[name].cli_name  # type: ignore[union-attr]

    assert f"`django-octave {cli}`" in SKILL.read_text(encoding="utf-8")
    assert f"CLI: `django-octave {cli} [OPTIONS]" in COMMANDS.read_text(
        encoding="utf-8"
    )


@pytest.mark.parametrize("name", sorted(TOOLS))
def test_the_reference_lists_every_argument_of_the_tool(name: str) -> None:
    text = COMMANDS.read_text(encoding="utf-8")
    section = text.split(f"## `{name}`", 1)[1].split("\n## `", 1)[0]

    for argument in input_schema(TOOLS[name])["properties"]:
        assert f"| `{argument}` |" in section, (name, argument)


@pytest.mark.parametrize("info", FIELD_TYPES, ids=lambda i: i.name)
def test_every_field_type_appears_in_the_skill_and_the_field_reference(info) -> None:
    assert f"`{info.name}`" in SKILL.read_text(encoding="utf-8")
    fields = FIELDS.read_text(encoding="utf-8")
    assert f"| `{info.name}` |" in fields
    assert info.example in fields


@pytest.mark.parametrize("path", [COMMANDS, FIELDS], ids=["commands", "fields"])
def test_generated_files_say_so_and_are_not_to_be_edited(path: Path) -> None:
    assert path.read_text(encoding="utf-8").startswith(
        "<!-- Generated by scripts/sync_agent_assets.py"
    )
