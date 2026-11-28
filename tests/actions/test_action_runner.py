"""run_action: real runs, dry runs, failures, and the sandbox, with toy actions."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import pytest

from django_octave.actions.base import Action, ActionOutcome
from django_octave.actions.runner import PROJECT_ROOT_TOKEN, run_action
from django_octave.errors import OctaveError, PathOutsideRootError
from django_octave.rollback import GeneratedCodeError, snapshot_tree


class ToyError(OctaveError, ValueError):
    """Raised by the toy action to model an expected failure."""


@dataclass(frozen=True, slots=True)
class ToyArgs:
    path: Path
    name: str = "blog"
    fail_after_write: bool = False
    fail_with_path: bool = False
    write_bad_python: bool = False
    rewrite_same: bool = False
    print_root: bool = False


SEEN_PATHS: list[Path] = []


def _toy_run(args: ToyArgs) -> ActionOutcome:
    SEEN_PATHS.append(args.path)
    (args.path / "apps").mkdir(parents=True, exist_ok=True)
    (args.path / "apps" / f"{args.name}.py").write_text("x = 1\n", encoding="utf-8")
    config = args.path / "config.txt"
    config.write_text(config.read_text(encoding="utf-8") + "line\n", encoding="utf-8")
    if args.rewrite_same:
        stat = (args.path / "same.txt").stat()
        (args.path / "same.txt").write_text("same\n", encoding="utf-8")
        os.utime(
            args.path / "same.txt",
            ns=(stat.st_atime_ns, stat.st_mtime_ns + 5_000_000_000),
        )
    if args.write_bad_python:
        (args.path / "apps" / "broken.py").write_text("def (:\n", encoding="utf-8")
    if args.fail_with_path:
        raise ToyError(f"cannot write {args.path / 'config.txt'}")
    if args.fail_after_write:
        raise ToyError("toy failure")
    steps = (f"cd {PROJECT_ROOT_TOKEN}", f"cd {args.path}") if args.print_root else ()
    return ActionOutcome(notes=("added",), next_steps=steps)


TOY = Action(name="toy", summary="Toy.", args=ToyArgs, run=_toy_run, force_field=None)


@dataclass(frozen=True, slots=True)
class NewArgs:
    path: Path
    name: str


def _new_run(args: NewArgs) -> ActionOutcome:
    target = args.path / args.name
    target.mkdir(parents=True)
    (target / "manage.py").write_text("print('hi')\n", encoding="utf-8")
    if args.name == "explode":
        raise ToyError("cannot create")
    return ActionOutcome(next_steps=(f"cd {PROJECT_ROOT_TOKEN}",))


NEW = Action(
    name="new_project",
    summary="New.",
    args=NewArgs,
    run=_new_run,
    command="new",
    target=lambda args: args.path / args.name,
)


@pytest.fixture(autouse=True)
def _reset_seen_paths() -> None:
    SEEN_PATHS.clear()


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    root.mkdir()
    (root / "config.txt").write_text("base\n", encoding="utf-8")
    (root / "same.txt").write_text("same\n", encoding="utf-8")
    return root


def _files(root: Path) -> dict[str, bytes]:
    return {
        p.relative_to(root).as_posix(): s.data for p, s in snapshot_tree(root).items()
    }


def test_run_action_real_run_reports_created_and_modified_files(project: Path) -> None:
    result = run_action(TOY, ToyArgs(path=project))

    assert result.ok is True
    assert result.dry_run is False
    assert result.created == ("apps/blog.py",)
    assert result.modified == ("config.txt",)
    assert result.notes == ("added",)
    assert (project / "apps" / "blog.py").read_text(encoding="utf-8") == "x = 1\n"
    assert "+x = 1" in result.diffs["apps/blog.py"].splitlines()


def test_run_action_rewritten_identical_file_is_listed_as_unchanged(
    project: Path,
) -> None:
    result = run_action(TOY, ToyArgs(path=project, rewrite_same=True))

    assert result.unchanged == ("same.txt",)


def test_run_action_dry_run_leaves_the_tree_byte_identical(project: Path) -> None:
    before = _files(project)

    result = run_action(TOY, ToyArgs(path=project), dry_run=True)

    assert _files(project) == before
    assert result.dry_run is True


def test_run_action_dry_run_returns_the_same_result_as_a_real_run(
    project: Path, tmp_path: Path
) -> None:
    twin = tmp_path / "twin"
    twin.mkdir()
    for name, data in _files(project).items():
        (twin / name).write_bytes(data)

    dry = run_action(TOY, ToyArgs(path=project), dry_run=True)
    real = run_action(TOY, ToyArgs(path=twin))

    assert dry.created == real.created
    assert dry.modified == real.modified
    assert dry.diffs == real.diffs
    assert dry.notes == real.notes


def test_run_action_dry_run_runs_the_action_on_a_scratch_copy(project: Path) -> None:
    run_action(TOY, ToyArgs(path=project), dry_run=True)

    (seen,) = SEEN_PATHS
    assert seen != project.resolve()
    assert not seen.exists()  # scratch directory removed afterwards


def test_run_action_failing_action_leaves_the_tree_unchanged(project: Path) -> None:
    before = _files(project)

    with pytest.raises(ToyError, match="toy failure"):
        run_action(TOY, ToyArgs(path=project, fail_after_write=True))

    assert _files(project) == before


def test_run_action_failing_dry_run_raises_the_same_error_and_removes_the_scratch(
    project: Path,
) -> None:
    before = _files(project)

    with pytest.raises(ToyError, match="toy failure"):
        run_action(TOY, ToyArgs(path=project, fail_after_write=True), dry_run=True)

    assert _files(project) == before
    assert not SEEN_PATHS[0].exists()


def test_run_action_unparsable_generated_python_fails_for_real_and_dry_runs(
    project: Path,
) -> None:
    before = _files(project)

    with pytest.raises(GeneratedCodeError):
        run_action(TOY, ToyArgs(path=project, write_bad_python=True))
    with pytest.raises(GeneratedCodeError):
        run_action(TOY, ToyArgs(path=project, write_bad_python=True), dry_run=True)

    assert _files(project) == before


def test_run_action_replaces_the_project_root_token_with_the_real_path(
    project: Path,
) -> None:
    real = run_action(TOY, ToyArgs(path=project, print_root=True))
    dry = run_action(TOY, ToyArgs(path=project, print_root=True), dry_run=True)

    expected_cd = f"cd {project.resolve()}"
    assert real.next_steps[0] == expected_cd
    assert dry.next_steps[0] == expected_cd


def test_run_action_dry_run_never_shows_the_scratch_path_in_text(project: Path) -> None:
    dry = run_action(TOY, ToyArgs(path=project, print_root=True), dry_run=True)

    scratch = str(SEEN_PATHS[0])
    assert all(scratch not in step for step in dry.next_steps)
    assert dry.next_steps[1] == f"cd {project.resolve()}"


def test_run_action_project_root_label_replaces_the_token(project: Path) -> None:
    result = run_action(
        TOY, ToyArgs(path=project, print_root=True), project_root_label="."
    )

    assert result.next_steps[0] == "cd ."


def test_run_action_rejects_args_of_the_wrong_type(project: Path) -> None:
    with pytest.raises(TypeError, match="ToyArgs"):
        run_action(TOY, NewArgs(path=project, name="x"))


def test_run_action_path_outside_the_root_is_refused_before_anything_runs(
    tmp_path: Path, project: Path
) -> None:
    allowed = tmp_path / "allowed"
    allowed.mkdir()

    with pytest.raises(PathOutsideRootError):
        run_action(TOY, ToyArgs(path=project), root=allowed)

    assert SEEN_PATHS == []


def test_run_action_project_inside_the_root_runs(tmp_path: Path) -> None:
    allowed = tmp_path / "allowed"
    inner = allowed / "proj"
    inner.mkdir(parents=True)
    (inner / "config.txt").write_text("base\n", encoding="utf-8")

    result = run_action(TOY, ToyArgs(path=inner), root=allowed)

    assert result.created == ("apps/blog.py",)


def test_run_action_project_with_escaping_symlink_is_refused(tmp_path: Path) -> None:
    allowed = tmp_path / "allowed"
    inner = allowed / "proj"
    inner.mkdir(parents=True)
    (inner / "config.txt").write_text("base\n", encoding="utf-8")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (inner / "apps").symlink_to(elsewhere, target_is_directory=True)

    with pytest.raises(PathOutsideRootError, match="apps"):
        run_action(TOY, ToyArgs(path=inner), root=allowed)

    assert list(elsewhere.iterdir()) == []


def test_run_action_new_creates_the_target_and_reports_paths_relative_to_it(
    tmp_path: Path,
) -> None:
    result = run_action(NEW, NewArgs(path=tmp_path, name="demo"))

    assert result.created == ("manage.py",)
    assert result.next_steps == (f"cd {(tmp_path / 'demo').resolve()}",)
    assert (tmp_path / "demo" / "manage.py").is_file()


def test_run_action_new_dry_run_leaves_the_parent_directory_empty(
    tmp_path: Path,
) -> None:
    result = run_action(NEW, NewArgs(path=tmp_path, name="demo"), dry_run=True)

    assert list(tmp_path.iterdir()) == []
    assert result.created == ("manage.py",)
    assert result.next_steps == (f"cd {(tmp_path / 'demo').resolve()}",)


def test_run_action_new_failure_does_not_leave_an_empty_target_behind(
    tmp_path: Path,
) -> None:
    with pytest.raises(ToyError):
        run_action(NEW, NewArgs(path=tmp_path, name="explode"))

    assert list(tmp_path.iterdir()) == []


def test_run_action_new_target_escaping_the_root_is_refused(tmp_path: Path) -> None:
    allowed = tmp_path / "allowed"
    allowed.mkdir()

    with pytest.raises(PathOutsideRootError):
        run_action(NEW, NewArgs(path=allowed, name="../escaped"), root=allowed)

    assert not (tmp_path / "escaped").exists()


def test_run_action_new_failure_also_removes_ignored_directories_it_created(
    tmp_path: Path,
) -> None:
    def run(args: NewArgs) -> ActionOutcome:
        target = args.path / args.name
        (target / "staticfiles").mkdir(parents=True)
        (target / "staticfiles" / ".gitkeep").write_text("", encoding="utf-8")
        (target / "node_modules").mkdir()
        raise ToyError("cannot create")

    action = Action(
        name="new_project",
        summary="New.",
        args=NewArgs,
        run=run,
        target=lambda args: args.path / args.name,
    )

    with pytest.raises(ToyError):
        run_action(action, NewArgs(path=tmp_path, name="demo"))

    assert list(tmp_path.iterdir()) == []


def test_run_action_failing_dry_run_names_the_real_path_in_its_error(
    project: Path,
) -> None:
    args = ToyArgs(path=project, fail_with_path=True)

    with pytest.raises(ToyError) as real:
        run_action(TOY, args)
    with pytest.raises(ToyError) as dry:
        run_action(TOY, args, dry_run=True)

    assert str(dry.value) == str(real.value)
    assert str(SEEN_PATHS[-1]) not in str(dry.value)


def test_run_action_failing_dry_run_rewrites_paths_in_chained_causes_too(
    project: Path,
) -> None:
    def run(args: ToyArgs) -> ActionOutcome:
        try:
            raise OSError(f"disk full at {args.path}")
        except OSError as cause:
            raise ToyError("could not write") from cause

    action = Action(name="toy", summary="Toy.", args=ToyArgs, run=run)

    with pytest.raises(ToyError) as info:
        run_action(action, ToyArgs(path=project), dry_run=True)

    cause = info.value.__cause__
    assert cause is not None
    assert str(project.resolve()) in str(cause)
