"""The Claude Code plugin the repository serves, checked against the documented rules.

Rules from code.claude.com/docs (plugins, plugin manifest and marketplaces; read
2026-11-27): the manifest is ``.claude-plugin/plugin.json`` and only ``name`` is required;
everything else sits at the plugin root; ``name`` is kebab-case without the reserved
prefixes; a marketplace is ``.claude-plugin/marketplace.json`` with ``name``, ``owner`` and
``plugins[]`` entries that have a ``name`` and a ``source``.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from django_octave.agent_assets import skill_root
from django_octave.agent_install.base import DEFAULT_SERVER_COMMAND
from django_octave.agent_install.targets.claude import server_entry

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "sync_agent_assets.py"
PLUGIN = REPO / "plugins" / "django-octave"
MARKETPLACE = REPO / ".claude-plugin" / "marketplace.json"
MANIFEST = PLUGIN / ".claude-plugin" / "plugin.json"
SKILL_DIR = REPO / "src" / "django_octave" / "agent_assets" / "skills" / "django-octave"

RESERVED_NAMES = {"claude", "anthropic", "claude-code", "claude-mods"}
RESERVED_PREFIXES = ("claude-", "anthropic-", "anthropics-", "cc-plugin-")
KEBAB = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
MANIFEST_KEYS = {
    "name", "version", "description", "author", "homepage", "repository", "license",
    "keywords", "displayName", "defaultEnabled", "dependencies", "engines", "metadata",
    "skills", "commands", "agents", "outputStyles", "hooks", "mcpServers",
}  # fmt: skip


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], capture_output=True, text=True, cwd=REPO
    )


# --- the manifest ------------------------------------------------------------------


def test_the_manifest_is_in_dot_claude_plugin_and_nothing_else_is() -> None:
    inside = sorted(p.name for p in (PLUGIN / ".claude-plugin").iterdir())

    assert inside == ["plugin.json"]


def test_the_manifest_has_a_valid_kebab_case_name_that_is_not_reserved() -> None:
    name = _json(MANIFEST)["name"]

    assert KEBAB.fullmatch(name)
    assert name not in RESERVED_NAMES
    assert not name.startswith(RESERVED_PREFIXES)
    assert not any(ch in name for ch in " @:/\\")


def test_the_manifest_uses_only_documented_keys_and_describes_the_plugin() -> None:
    manifest = _json(MANIFEST)

    assert set(manifest) <= MANIFEST_KEYS
    assert manifest["description"].strip()
    assert manifest["author"]["name"]
    assert manifest["homepage"].startswith("https://")
    assert manifest["license"] == "GPL-3.0-only"


def test_the_manifest_version_is_the_package_version() -> None:
    import tomllib

    pyproject = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))

    # Pinned on purpose: users update on a release, not on every commit. Releasing
    # therefore needs `uv run python scripts/sync_agent_assets.py`, which this test and
    # the sync check enforce.
    assert _json(MANIFEST)["version"] == pyproject["project"]["version"]


def test_the_license_in_the_manifest_matches_the_package() -> None:
    pyproject = (REPO / "pyproject.toml").read_text(encoding="utf-8")

    assert f'license = "{_json(MANIFEST)["license"]}"' in pyproject


# --- the components ----------------------------------------------------------------


def test_the_skill_is_at_the_plugin_root_under_skills_and_equals_the_packaged_one() -> (
    None
):
    plugin_skill = PLUGIN / "skills" / "django-octave"

    for relative in ("SKILL.md", "references/commands.md", "references/fields.md"):
        assert (plugin_skill / relative).read_text(encoding="utf-8") == (
            SKILL_DIR / relative
        ).read_text(encoding="utf-8")
    assert (skill_root() / "SKILL.md").is_file()


def test_the_plugin_server_entry_is_the_one_the_claude_target_writes() -> None:
    servers = _json(PLUGIN / ".mcp.json")["mcpServers"]

    assert list(servers) == ["django-octave"]
    assert servers["django-octave"] == server_entry(DEFAULT_SERVER_COMMAND)


def test_the_plugin_has_no_other_components_than_the_skill_and_the_server() -> None:
    top = sorted(p.name for p in PLUGIN.iterdir())

    assert top == [".claude-plugin", ".mcp.json", "skills"]


# --- the marketplace ---------------------------------------------------------------


def test_the_marketplace_lists_the_plugin_by_a_relative_source_that_exists() -> None:
    marketplace = _json(MARKETPLACE)

    assert marketplace["name"] and marketplace["owner"]["name"]
    (entry,) = marketplace["plugins"]
    assert entry["name"] == _json(MANIFEST)["name"]
    assert entry["source"].startswith("./")
    assert (REPO / entry["source"] / ".claude-plugin" / "plugin.json").is_file()


def test_the_marketplace_has_a_description() -> None:
    assert _json(MARKETPLACE)["description"].strip()


def test_the_marketplace_name_is_not_reserved() -> None:
    name = _json(MARKETPLACE)["name"]

    assert KEBAB.fullmatch(name)
    assert not name.startswith(RESERVED_PREFIXES)


# --- kept in sync ------------------------------------------------------------------


def test_the_committed_plugin_files_are_in_sync_with_the_code() -> None:
    result = _run("--check")

    assert result.returncode == 0, result.stderr


@pytest.fixture
def repo_copy(tmp_path: Path) -> Path:
    target = tmp_path / "repo"
    shutil.copytree(PLUGIN, target / "plugins" / "django-octave")
    (target / ".claude-plugin").mkdir()
    shutil.copy(MARKETPLACE, target / ".claude-plugin" / "marketplace.json")
    return target


def _check_copy(repo: Path) -> subprocess.CompletedProcess[str]:
    return _run("--check", "--assets", str(SKILL_DIR), "--repo", str(repo))


def test_a_copy_of_the_plugin_passes_the_check(repo_copy: Path) -> None:
    assert _check_copy(repo_copy).returncode == 0


@pytest.mark.parametrize(
    "relative",
    [
        "plugins/django-octave/.mcp.json",
        "plugins/django-octave/.claude-plugin/plugin.json",
        "plugins/django-octave/skills/django-octave/SKILL.md",
        ".claude-plugin/marketplace.json",
    ],
)
def test_a_changed_or_missing_plugin_file_is_reported_as_stale(
    repo_copy: Path, relative: str
) -> None:
    path = repo_copy / relative
    path.write_text(
        path.read_text(encoding="utf-8") + "\nhand edit\n", encoding="utf-8"
    )
    assert f"stale: {relative}" in _check_copy(repo_copy).stderr

    path.unlink()
    result = _check_copy(repo_copy)
    assert result.returncode == 1
    assert f"stale: {relative}" in result.stderr


def test_writing_restores_the_plugin_files_and_a_second_run_is_silent(
    repo_copy: Path,
) -> None:
    (repo_copy / "plugins/django-octave/.mcp.json").write_text("{}\n", encoding="utf-8")
    shutil.rmtree(repo_copy / ".claude-plugin")

    first = _run("--assets", str(SKILL_DIR), "--repo", str(repo_copy))
    second = _run("--assets", str(SKILL_DIR), "--repo", str(repo_copy))

    assert "updated: plugins/django-octave/.mcp.json" in first.stdout
    assert "updated: .claude-plugin/marketplace.json" in first.stdout
    assert second.stdout == ""
    assert _check_copy(repo_copy).returncode == 0


def test_a_custom_assets_directory_alone_never_touches_this_repositorys_plugin(
    tmp_path: Path,
) -> None:
    assets = tmp_path / "django-octave"
    shutil.copytree(SKILL_DIR, assets)
    before = {p: p.read_bytes() for p in PLUGIN.rglob("*") if p.is_file()}

    _run("--assets", str(assets))

    assert {p: p.read_bytes() for p in PLUGIN.rglob("*") if p.is_file()} == before


# --- the official validator ---------------------------------------------------------


@pytest.mark.skipif(
    shutil.which("claude") is None, reason="the claude CLI is not installed"
)
@pytest.mark.parametrize(
    "target", ["plugins/django-octave", "."], ids=["plugin", "marketplace"]
)
def test_the_claude_validator_accepts_the_plugin_and_the_marketplace(
    target: str,
) -> None:
    result = subprocess.run(
        ["claude", "plugin", "validate", target],
        capture_output=True,
        text=True,
        cwd=REPO,
        timeout=120,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert "Validation passed" in result.stdout
    assert "failed" not in result.stdout.lower()
