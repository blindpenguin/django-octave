"""Applying a plan: all-or-nothing, dry runs, rollback, and where files may be written."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from django_octave.agent_install import apply as apply_module
from django_octave.agent_install.apply import apply_plan
from django_octave.agent_install.base import Block, JsonKey, PlannedFile, Whole
from django_octave.agent_install.edits import MARKERS, InstallError
from django_octave.errors import PathOutsideRootError

ENTRY = {"command": "uvx", "args": ["django-octave-mcp"]}
MD_BEGIN, MD_END = MARKERS["markdown"]


@pytest.fixture
def root(tmp_path: Path) -> Path:
    project = tmp_path / "proj"
    project.mkdir()
    return project


def _plan(root: Path) -> list[PlannedFile]:
    return [
        PlannedFile(
            root / ".cursor" / "mcp.json",
            JsonKey(("mcpServers", "django-octave"), ENTRY),
        ),
        PlannedFile(root / "AGENTS.md", Block("Use django-octave.", "markdown")),
        PlannedFile(
            root / ".agents" / "skills" / "django-octave" / "SKILL.md",
            Whole("# Skill\n"),
        ),
    ]


def _tree(directory: Path) -> dict[str, bytes]:
    return {
        p.relative_to(directory).as_posix(): p.read_bytes()
        for p in sorted(directory.rglob("*"))
        if p.is_file()
    }


# --- results -----------------------------------------------------------------------


def test_a_plan_creates_every_file_and_reports_them_relative_to_the_project(
    root: Path,
) -> None:
    result = apply_plan(_plan(root), root=root)

    assert result.ok is True
    assert result.dry_run is False
    assert result.created == (
        ".agents/skills/django-octave/SKILL.md",
        ".cursor/mcp.json",
        "AGENTS.md",
    )
    assert result.modified == () and result.unchanged == ()
    assert (
        json.loads((root / ".cursor" / "mcp.json").read_text())["mcpServers"][
            "django-octave"
        ]
        == ENTRY
    )
    assert MD_BEGIN in (root / "AGENTS.md").read_text()


def test_every_changed_file_gets_a_unified_diff(root: Path) -> None:
    result = apply_plan(_plan(root), root=root)

    assert set(result.diffs) == set(result.created)
    assert result.diffs["AGENTS.md"].startswith("--- /dev/null\n+++ b/AGENTS.md")


def test_existing_files_are_reported_as_modified_with_a_diff_of_only_our_change(
    root: Path,
) -> None:
    (root / "AGENTS.md").write_text("# Mine\n", encoding="utf-8")

    result = apply_plan(
        [PlannedFile(root / "AGENTS.md", Block("Use it.", "markdown"))], root=root
    )

    assert result.modified == ("AGENTS.md",)
    diff = result.diffs["AGENTS.md"].splitlines()
    assert "+Use it." in diff
    assert not any(line.startswith("-") and not line.startswith("---") for line in diff)


def test_a_second_run_changes_nothing_and_rewrites_no_file(root: Path) -> None:
    apply_plan(_plan(root), root=root)
    before = _tree(root)
    mtimes = {p: p.stat().st_mtime_ns for p in root.rglob("*") if p.is_file()}

    result = apply_plan(_plan(root), root=root)

    assert result.created == () and result.modified == ()
    assert len(result.unchanged) == 3
    assert result.diffs == {}
    assert _tree(root) == before
    assert {p: p.stat().st_mtime_ns for p in root.rglob("*") if p.is_file()} == mtimes


# --- dry run -----------------------------------------------------------------------


def test_a_dry_run_reports_the_same_result_and_writes_nothing(root: Path) -> None:
    dry = apply_plan(_plan(root), root=root, dry_run=True)
    assert _tree(root) == {} and not (root / ".cursor").exists()

    real = apply_plan(_plan(root), root=root)

    assert dry.dry_run is True
    assert (dry.created, dry.modified, dry.unchanged) == (
        real.created,
        real.modified,
        real.unchanged,
    )
    assert dry.diffs == real.diffs


# --- all or nothing ----------------------------------------------------------------


def test_one_refused_file_stops_the_whole_plan_before_anything_is_written(
    root: Path,
) -> None:
    (root / ".cursor").mkdir()
    (root / ".cursor" / "mcp.json").write_text("{not json", encoding="utf-8")
    before = _tree(root)

    with pytest.raises(InstallError, match="mcp.json is not valid JSON"):
        apply_plan(_plan(root), root=root)

    assert _tree(root) == before
    assert not (root / "AGENTS.md").exists()
    assert not (root / ".agents").exists()


def test_a_failing_write_restores_files_already_written_and_removes_new_directories(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (root / "AGENTS.md").write_text("# Mine\n", encoding="utf-8")
    before = _tree(root)
    real_write = apply_module._write
    calls: list[Path] = []

    def flaky(path: Path, text: str) -> None:
        calls.append(path)
        if len(calls) == 3:
            raise OSError("disk full")
        real_write(path, text)

    monkeypatch.setattr(apply_module, "_write", flaky)

    with pytest.raises(OSError, match="disk full"):
        apply_plan(_plan(root), root=root)

    monkeypatch.setattr(apply_module, "_write", real_write)
    assert _tree(root) == before
    assert not (root / ".cursor").exists()
    assert not (root / ".agents").exists()


def test_no_temporary_file_is_left_behind(root: Path) -> None:
    apply_plan(_plan(root), root=root)

    assert not [p for p in root.rglob("*") if p.name.endswith(".django-octave-tmp")]


def test_two_edits_to_one_file_are_applied_in_order(root: Path) -> None:
    plan = [
        PlannedFile(root / "AGENTS.md", Block("first", "markdown")),
        PlannedFile(root / "AGENTS.md", Block("second", "markdown")),
    ]

    result = apply_plan(plan, root=root)

    text = (root / "AGENTS.md").read_text()
    assert result.created == ("AGENTS.md",)
    assert "second" in text and "first" not in text
    assert text.count(MD_BEGIN) == 1


def test_the_same_owned_file_planned_twice_is_written_once(root: Path) -> None:
    path = root / ".agents" / "skills" / "django-octave" / "SKILL.md"

    result = apply_plan(
        [PlannedFile(path, Whole("# s\n")), PlannedFile(path, Whole("# s\n"))],
        root=root,
    )

    assert result.created == (".agents/skills/django-octave/SKILL.md",)


# --- force and ownership -----------------------------------------------------------


def test_a_file_the_user_wrote_is_not_replaced_without_force(root: Path) -> None:
    rule = root / ".cursor" / "rules" / "django-octave.mdc"
    rule.parent.mkdir(parents=True)
    rule.write_text("my own rule\n", encoding="utf-8")

    with pytest.raises(InstallError, match="use --force"):
        apply_plan([PlannedFile(rule, Whole("# ours\n"))], root=root)
    assert rule.read_text() == "my own rule\n"

    apply_plan([PlannedFile(rule, Whole("# ours\n"))], root=root, force=True)
    assert rule.read_text().startswith("# ours\n")


# --- where files may go ------------------------------------------------------------


def test_a_project_file_that_resolves_outside_the_project_is_refused(
    root: Path, tmp_path: Path
) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / ".cursor").symlink_to(outside, target_is_directory=True)

    with pytest.raises(PathOutsideRootError):
        apply_plan(
            [PlannedFile(root / ".cursor" / "mcp.json", JsonKey(("a",), {}))], root=root
        )

    assert list(outside.iterdir()) == []


def test_a_user_level_file_outside_the_project_is_allowed_when_flagged(
    root: Path, tmp_path: Path
) -> None:
    home_file = tmp_path / "home" / ".vibe" / "config.toml"

    result = apply_plan(
        [PlannedFile(home_file, Block("[x]\na = 1", "toml"), user_level=True)],
        root=root,
    )

    assert home_file.is_file()
    assert result.created == (
        str(home_file),
    )  # shown in full: it is not under the project


def test_a_path_that_is_a_directory_is_refused(root: Path) -> None:
    (root / "AGENTS.md").mkdir()

    with pytest.raises(InstallError, match="is a directory"):
        apply_plan([PlannedFile(root / "AGENTS.md", Block("x", "markdown"))], root=root)


def test_a_file_that_is_not_utf8_is_left_alone(root: Path) -> None:
    (root / "AGENTS.md").write_bytes(b"\xff\xfe binary \x00")
    before = _tree(root)

    with pytest.raises(InstallError, match="not UTF-8"):
        apply_plan([PlannedFile(root / "AGENTS.md", Block("x", "markdown"))], root=root)

    assert _tree(root) == before


def test_file_permissions_survive_a_rewrite(root: Path) -> None:
    config = root / "mcp.json"
    config.write_text("{}\n", encoding="utf-8")
    config.chmod(0o600)

    apply_plan(
        [PlannedFile(config, JsonKey(("mcpServers", "django-octave"), ENTRY))],
        root=root,
    )

    assert config.stat().st_mode & 0o777 == 0o600


def test_crlf_text_is_written_back_without_newline_translation(root: Path) -> None:
    (root / "AGENTS.md").write_bytes(b"# Mine\r\n")

    apply_plan([PlannedFile(root / "AGENTS.md", Block("a\nb", "markdown"))], root=root)

    data = (root / "AGENTS.md").read_bytes()
    assert data.startswith(b"# Mine\r\n")
    assert b"\r\n" in data
    assert data.replace(b"\r\n", b"").count(b"\n") == 0


def test_the_plan_is_validated_even_for_a_dry_run(root: Path) -> None:
    (root / "AGENTS.md").write_text(f"{MD_BEGIN}\nonly begin\n", encoding="utf-8")

    with pytest.raises(InstallError):
        apply_plan(_plan(root), root=root, dry_run=True)
