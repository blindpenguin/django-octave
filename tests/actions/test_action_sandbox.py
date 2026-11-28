"""The path sandbox: traversal, symlink escapes, and projects that reach outside."""

from __future__ import annotations

from pathlib import Path

import pytest

from django_octave.actions.sandbox import check_no_escaping_symlinks, resolve_inside
from django_octave.errors import PathOutsideRootError


@pytest.fixture
def root(tmp_path: Path) -> Path:
    allowed = tmp_path / "allowed"
    (allowed / "proj" / "apps").mkdir(parents=True)
    return allowed


@pytest.fixture
def outside(tmp_path: Path) -> Path:
    place = tmp_path / "outside"
    place.mkdir()
    (place / "secret.txt").write_text("secret", encoding="utf-8")
    return place


def test_resolve_inside_relative_path_is_taken_relative_to_the_root(root: Path) -> None:
    assert resolve_inside(root, "proj") == (root / "proj").resolve()


def test_resolve_inside_absolute_path_inside_the_root_is_accepted(root: Path) -> None:
    assert (
        resolve_inside(root, root / "proj" / "apps")
        == (root / "proj" / "apps").resolve()
    )


def test_resolve_inside_the_root_itself_is_accepted(root: Path) -> None:
    assert resolve_inside(root, root) == root.resolve()
    assert resolve_inside(root, ".") == root.resolve()


def test_resolve_inside_missing_target_under_the_root_is_accepted(root: Path) -> None:
    assert (
        resolve_inside(root, "not-created-yet") == (root / "not-created-yet").resolve()
    )


@pytest.mark.parametrize("candidate", ["..", "../outside", "proj/../../outside"])
def test_resolve_inside_dotdot_traversal_is_refused(root: Path, candidate: str) -> None:
    with pytest.raises(PathOutsideRootError):
        resolve_inside(root, candidate)


def test_resolve_inside_absolute_path_outside_is_refused(
    root: Path, outside: Path
) -> None:
    with pytest.raises(PathOutsideRootError):
        resolve_inside(root, outside)


def test_resolve_inside_sibling_with_the_same_prefix_is_refused(
    root: Path, tmp_path: Path
) -> None:
    sibling = tmp_path / "allowed-evil"
    sibling.mkdir()

    with pytest.raises(PathOutsideRootError):
        resolve_inside(root, sibling)


def test_resolve_inside_symlinked_directory_leaving_the_root_is_refused(
    root: Path, outside: Path
) -> None:
    (root / "link").symlink_to(outside, target_is_directory=True)

    with pytest.raises(PathOutsideRootError):
        resolve_inside(root, "link")
    with pytest.raises(PathOutsideRootError):
        resolve_inside(root, "link/secret.txt")


def test_resolve_inside_symlink_staying_inside_the_root_is_accepted(root: Path) -> None:
    (root / "alias").symlink_to(root / "proj", target_is_directory=True)

    assert resolve_inside(root, "alias") == (root / "proj").resolve()


def test_resolve_inside_error_names_the_candidate_but_not_the_root(
    root: Path, outside: Path
) -> None:
    with pytest.raises(PathOutsideRootError) as info:
        resolve_inside(root, outside)

    assert str(outside) in str(info.value)
    assert str(root) not in str(info.value)
    assert info.value.code == "PathOutsideRootError"


def test_check_no_escaping_symlinks_clean_project_passes(root: Path) -> None:
    project = root / "proj"
    (project / "apps" / "core").mkdir()
    (project / "apps" / "core" / "models.py").write_text("x = 1\n", encoding="utf-8")

    check_no_escaping_symlinks(project)


def test_check_no_escaping_symlinks_symlink_inside_the_project_passes(
    root: Path,
) -> None:
    project = root / "proj"
    (project / "apps" / "real").mkdir()
    (project / "apps" / "alias").symlink_to(
        project / "apps" / "real", target_is_directory=True
    )

    check_no_escaping_symlinks(project)


def test_check_no_escaping_symlinks_directory_link_out_is_refused(
    root: Path, outside: Path
) -> None:
    project = root / "proj"
    (project / "apps" / "escape").symlink_to(outside, target_is_directory=True)

    with pytest.raises(PathOutsideRootError, match="apps/escape"):
        check_no_escaping_symlinks(project)


def test_check_no_escaping_symlinks_file_link_out_is_refused(
    root: Path, outside: Path
) -> None:
    project = root / "proj"
    (project / "settings.py").symlink_to(outside / "secret.txt")

    with pytest.raises(PathOutsideRootError, match="settings.py"):
        check_no_escaping_symlinks(project)


def test_check_no_escaping_symlinks_dangling_link_out_is_refused(
    root: Path, outside: Path
) -> None:
    project = root / "proj"
    (project / "dangling").symlink_to(outside / "missing.txt")

    with pytest.raises(PathOutsideRootError):
        check_no_escaping_symlinks(project)


def test_check_no_escaping_symlinks_ignores_links_in_ignored_directories(
    root: Path, outside: Path
) -> None:
    project = root / "proj"
    (project / ".venv").mkdir()
    (project / ".venv" / "lib").symlink_to(outside, target_is_directory=True)

    check_no_escaping_symlinks(project)


def test_check_no_escaping_symlinks_error_shows_the_path_relative_to_the_project(
    root: Path, outside: Path
) -> None:
    project = root / "proj"
    (project / "apps" / "escape").symlink_to(outside, target_is_directory=True)

    with pytest.raises(PathOutsideRootError) as info:
        check_no_escaping_symlinks(project)

    assert str(root) not in str(info.value)
    assert str(outside) not in str(info.value)
