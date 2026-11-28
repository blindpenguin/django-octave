"""Copying a project and diffing two snapshots of it."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from django_octave.actions.base import FileChange
from django_octave.actions.tree import BINARY_DIFF, copy_project, diff_trees
from django_octave.rollback import snapshot_tree


def _write(path: Path, text: str | bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(text, bytes):
        path.write_bytes(text)
    else:
        path.write_text(text, encoding="utf-8")


def _kinds(root: Path, before, after) -> dict[str, FileChange]:
    return {d.path: d.change for d in diff_trees(before, after, root)}


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    _write(root / "apps" / "blog" / "models.py", "class Post:\n    pass\n")
    _write(root / "config" / "urls.py", "urlpatterns = []\n")
    return root


def test_diff_trees_unchanged_tree_has_no_deltas(project: Path) -> None:
    before = snapshot_tree(project)
    after = snapshot_tree(project)

    assert diff_trees(before, after, project) == []


def test_diff_trees_reports_created_modified_and_deleted(project: Path) -> None:
    before = snapshot_tree(project)

    _write(project / "apps" / "blog" / "serializers.py", "x = 1\n")
    _write(project / "apps" / "blog" / "models.py", "class Post:\n    title = ''\n")
    (project / "config" / "urls.py").unlink()
    after = snapshot_tree(project)

    assert _kinds(project, before, after) == {
        "apps/blog/models.py": FileChange.MODIFIED,
        "apps/blog/serializers.py": FileChange.CREATED,
        "config/urls.py": FileChange.DELETED,
    }


def test_diff_trees_deltas_are_sorted_with_forward_slash_paths(project: Path) -> None:
    before = snapshot_tree(project)
    _write(project / "b" / "z.txt", "z")
    _write(project / "a.txt", "a")

    paths = [d.path for d in diff_trees(before, snapshot_tree(project), project)]

    assert paths == ["a.txt", "b/z.txt"]


def test_diff_trees_modified_file_gets_a_unified_diff(project: Path) -> None:
    before = snapshot_tree(project)
    _write(project / "config" / "urls.py", "urlpatterns = [1]\n")

    (delta,) = diff_trees(before, snapshot_tree(project), project)

    assert delta.diff is not None
    lines = delta.diff.splitlines()
    assert lines[0] == "--- a/config/urls.py"
    assert lines[1] == "+++ b/config/urls.py"
    assert "-urlpatterns = []" in lines
    assert "+urlpatterns = [1]" in lines


def test_diff_trees_created_and_deleted_files_diff_against_dev_null(
    project: Path,
) -> None:
    before = snapshot_tree(project)
    _write(project / "new.txt", "hello\n")
    (project / "config" / "urls.py").unlink()

    deltas = {d.path: d for d in diff_trees(before, snapshot_tree(project), project)}

    assert deltas["new.txt"].diff is not None
    assert deltas["new.txt"].diff.splitlines()[:2] == ["--- /dev/null", "+++ b/new.txt"]
    assert "+hello" in deltas["new.txt"].diff.splitlines()
    assert deltas["config/urls.py"].diff is not None
    assert deltas["config/urls.py"].diff.splitlines()[:2] == [
        "--- a/config/urls.py",
        "+++ /dev/null",
    ]


def test_diff_trees_binary_file_gets_a_marker_instead_of_a_diff(project: Path) -> None:
    _write(project / "logo.png", b"\x89PNG\x00\xff")
    before = snapshot_tree(project)
    _write(project / "logo.png", b"\x89PNG\x00\xfe")
    _write(project / "new.bin", b"\xff\xfe\x00")

    deltas = {d.path: d for d in diff_trees(before, snapshot_tree(project), project)}

    assert deltas["logo.png"].change is FileChange.MODIFIED
    assert deltas["logo.png"].diff == BINARY_DIFF
    assert deltas["new.bin"].change is FileChange.CREATED
    assert deltas["new.bin"].diff == BINARY_DIFF


def test_diff_trees_identical_rewrite_is_reported_as_rewritten_same(
    project: Path,
) -> None:
    target = project / "config" / "urls.py"
    before = snapshot_tree(project)

    stat = target.stat()
    target.write_text("urlpatterns = []\n", encoding="utf-8")
    # Guarantee a different mtime even on file systems with coarse timestamps.
    os.utime(target, ns=(stat.st_atime_ns, stat.st_mtime_ns + 5_000_000_000))

    (delta,) = diff_trees(before, snapshot_tree(project), project)

    assert delta.path == "config/urls.py"
    assert delta.change is FileChange.REWRITTEN_SAME
    assert delta.diff is None


def test_diff_trees_untouched_file_is_not_rewritten_same(project: Path) -> None:
    before = snapshot_tree(project)
    _write(project / "extra.txt", "x")

    kinds = _kinds(project, before, snapshot_tree(project))

    assert kinds == {"extra.txt": FileChange.CREATED}


def test_copy_project_copies_files_and_keeps_mtimes(
    project: Path, tmp_path: Path
) -> None:
    dest = tmp_path / "scratch"

    copy_project(project, dest)

    for path in project.rglob("*"):
        if path.is_file():
            copied = dest / path.relative_to(project)
            assert copied.read_bytes() == path.read_bytes()
            assert copied.stat().st_mtime_ns == path.stat().st_mtime_ns


def test_copy_project_snapshot_of_copy_equals_snapshot_of_original(
    project: Path, tmp_path: Path
) -> None:
    dest = tmp_path / "scratch"

    copy_project(project, dest)

    original = {p.relative_to(project): s for p, s in snapshot_tree(project).items()}
    copied = {p.relative_to(dest): s for p, s in snapshot_tree(dest).items()}
    assert copied == original


@pytest.mark.parametrize("ignored", [".git", ".venv", "node_modules", "__pycache__"])
def test_copy_project_skips_ignored_directories(
    project: Path, tmp_path: Path, ignored: str
) -> None:
    _write(project / ignored / "big.bin", b"x" * 10)
    _write(project / "apps" / ignored / "inner.txt", "x")
    dest = tmp_path / "scratch"

    copy_project(project, dest)

    assert not (dest / ignored).exists()
    assert not (dest / "apps" / ignored).exists()
    assert (dest / "apps" / "blog" / "models.py").is_file()


def test_copy_project_does_not_follow_symlinks(project: Path, tmp_path: Path) -> None:
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    (project / "link.txt").symlink_to(outside)
    (project / "linked_dir").symlink_to(tmp_path)
    dest = tmp_path / "scratch"

    copy_project(project, dest)

    assert not (dest / "link.txt").exists()
    assert not (dest / "linked_dir").exists()


def test_copy_project_creates_the_destination_when_missing(
    project: Path, tmp_path: Path
) -> None:
    dest = tmp_path / "deep" / "er" / "scratch"

    copy_project(project, dest)

    assert (dest / "config" / "urls.py").is_file()
