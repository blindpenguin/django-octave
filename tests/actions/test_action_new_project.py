"""The new_project action called directly (no CLI)."""

from __future__ import annotations

from pathlib import Path

import pytest

from django_octave.actions.new_project import ACTION, NewProjectArgs
from django_octave.actions.runner import run_action
from django_octave.errors import MissingArgumentError, PathOutsideRootError
from django_octave.options import DatabaseChoice
from django_octave.rollback import snapshot_tree
from django_octave.safe_names import InvalidProjectNameError


def _new(parent: Path, **overrides: object):
    values: dict[str, object] = {"name": "demo", "path": parent}
    values.update(overrides)
    dry_run = bool(values.pop("dry_run", False))
    return run_action(ACTION, NewProjectArgs(**values), dry_run=dry_run)  # type: ignore[arg-type]


def _files(root: Path) -> dict[str, bytes]:
    return {
        p.relative_to(root).as_posix(): s.data for p, s in snapshot_tree(root).items()
    }


def test_new_project_creates_the_project_and_reports_paths_relative_to_it(
    tmp_path: Path,
) -> None:
    result = _new(tmp_path)

    assert result.ok is True
    assert result.title == "Created `demo`"
    assert "manage.py" in result.created
    assert ".octave.toml" in result.created
    assert (tmp_path / "demo" / "manage.py").is_file()
    assert str(tmp_path) not in "".join(result.created)


def test_new_project_summary_names_the_real_location(tmp_path: Path) -> None:
    result = _new(tmp_path)

    (section,) = result.sections
    real = (tmp_path / "demo").resolve()
    assert section.startswith(f"Location: `{real}`")
    assert f"cd {real}\nuv sync" in section
    assert "Run the API:" in section
    assert "{project_root}" not in section


def test_new_project_docker_summary_lists_the_compose_commands(tmp_path: Path) -> None:
    result = _new(tmp_path, docker=True, database=DatabaseChoice.POSTGRES)

    (section,) = result.sections
    assert "### Docker (dev)" in section
    assert "docker compose up --build" in section
    assert "Run the API:" not in section
    assert "docker-compose.yml" in result.created


def test_new_project_name_is_normalised_to_a_slug(tmp_path: Path) -> None:
    result = _new(tmp_path, name="My Cool App")

    assert result.title == "Created `my_cool_app`"
    assert (tmp_path / "my_cool_app" / "manage.py").is_file()


@pytest.mark.parametrize(
    ("overrides", "error"),
    [
        ({"name": ""}, MissingArgumentError),
        ({"name": "bad/name"}, InvalidProjectNameError),
        ({"name": "../escape"}, InvalidProjectNameError),
    ],
)
def test_new_project_bad_names_are_refused_and_create_nothing(
    tmp_path: Path, overrides: dict[str, object], error: type[Exception]
) -> None:
    with pytest.raises(error):
        _new(tmp_path, **overrides)

    assert list(tmp_path.iterdir()) == []


def test_new_project_existing_directory_needs_force_and_keeps_foreign_files(
    tmp_path: Path,
) -> None:
    _new(tmp_path)
    (tmp_path / "demo" / "notes.txt").write_text("mine\n", encoding="utf-8")
    before = _files(tmp_path / "demo")

    with pytest.raises(FileExistsError):
        _new(tmp_path)
    assert _files(tmp_path / "demo") == before

    result = _new(tmp_path, force=True)

    assert result.warnings
    assert result.warnings[0].startswith("Overwrote ")
    assert result.warnings[0].endswith("files outside the generated tree were kept.")
    assert (tmp_path / "demo" / "notes.txt").read_text(encoding="utf-8") == "mine\n"


def test_new_project_dry_run_creates_nothing_and_equals_a_real_run(
    tmp_path: Path,
) -> None:
    real_parent = tmp_path / "real"
    dry_parent = tmp_path / "dry"
    real_parent.mkdir()
    dry_parent.mkdir()

    dry = _new(dry_parent, dry_run=True)
    real = _new(real_parent)

    assert list(dry_parent.iterdir()) == []
    assert dry.dry_run is True
    assert dry.created == real.created
    assert dry.diffs == real.diffs
    assert dry.sections[0].startswith(f"Location: `{(dry_parent / 'demo').resolve()}`")


def test_new_project_dry_run_with_force_leaves_the_existing_directory_alone(
    tmp_path: Path,
) -> None:
    _new(tmp_path)
    (tmp_path / "demo" / "notes.txt").write_text("mine\n", encoding="utf-8")
    before = _files(tmp_path / "demo")

    result = _new(tmp_path, force=True, dry_run=True)

    assert _files(tmp_path / "demo") == before
    assert result.warnings


def test_new_project_failing_frontend_step_keeps_the_project_and_skips_later_steps(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    def failing_frontend(*_args: object, **_kwargs: object) -> None:
        raise ValueError("no node")

    def celery(*_args: object, **_kwargs: object) -> list[Path]:
        calls.append("celery")
        return []

    monkeypatch.setattr(
        "django_octave.actions.new_project.setup_frontend", failing_frontend
    )
    monkeypatch.setattr("django_octave.actions.new_project.setup_celery", celery)

    result = _new(tmp_path, frontend=True, celery=True)

    assert result.ok is False
    assert result.failure == "Frontend setup failed: no node"
    assert (tmp_path / "demo" / "manage.py").is_file()
    assert calls == []


def test_new_project_failing_crud_and_celery_steps_name_their_step(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(message: str):
        def _raise(*_args: object, **_kwargs: object) -> None:
            raise ValueError(message)

        return _raise

    monkeypatch.setattr(
        "django_octave.actions.new_project.setup_frontend", lambda *a, **k: []
    )
    monkeypatch.setattr(
        "django_octave.actions.new_project.generate_crud_all", fail("no viewsets")
    )
    crud = _new(tmp_path, name="one", frontend=True, crud=True)

    monkeypatch.setattr(
        "django_octave.actions.new_project.setup_celery", fail("no redis")
    )
    celery = _new(tmp_path, name="two", celery=True)

    assert crud.failure == "CRUD generation failed: no viewsets"
    assert celery.failure == "Celery setup failed: no redis"
    assert (tmp_path / "one" / "manage.py").is_file()
    assert (tmp_path / "two" / "manage.py").is_file()


def test_new_project_unexpected_error_undoes_everything_including_the_new_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("a bug, not a user error")

    monkeypatch.setattr("django_octave.actions.new_project.setup_frontend", broken)

    with pytest.raises(RuntimeError, match="a bug"):
        _new(tmp_path, frontend=True)

    assert list(tmp_path.iterdir()) == []


def test_new_project_parent_outside_the_allowed_root_is_refused(tmp_path: Path) -> None:
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()

    with pytest.raises(PathOutsideRootError):
        run_action(ACTION, NewProjectArgs(name="demo", path=elsewhere), root=allowed)

    assert list(elsewhere.iterdir()) == []


def test_new_project_inside_the_allowed_root_works_with_a_relative_parent(
    tmp_path: Path,
) -> None:
    allowed = tmp_path / "allowed"
    allowed.mkdir()

    result = run_action(
        ACTION,
        NewProjectArgs(name="demo", path=allowed / "sub"),
        root=allowed,
        project_root_label="demo",
    )

    assert (allowed / "sub" / "demo" / "manage.py").is_file()
    assert result.sections[0].startswith("Location: `demo`")


def test_new_project_action_is_registered_data() -> None:
    assert ACTION.name == "new_project"
    assert ACTION.cli_name == "new"
    assert ACTION.force_field == "force"
    assert ACTION.target is not None
