"""add_celery, add_frontend and add_frontend_crud called directly (no CLI)."""

from __future__ import annotations

from pathlib import Path

import pytest

from django_octave.actions import add_celery, add_frontend, add_frontend_crud
from django_octave.actions.add_model import ACTION as ADD_MODEL
from django_octave.actions.add_model import AddModelArgs
from django_octave.actions.runner import run_action
from django_octave.errors import MissingArgumentError, OctaveError
from django_octave.rollback import snapshot_tree


def _files(root: Path) -> dict[str, bytes]:
    return {
        p.relative_to(root).as_posix(): s.data for p, s in snapshot_tree(root).items()
    }


def _celery(project: Path, **overrides: object):
    return run_action(
        add_celery.ACTION,
        add_celery.AddCeleryArgs(path=project, **overrides),  # type: ignore[arg-type]
    )


def _frontend(project: Path, **overrides: object):
    values: dict[str, object] = {"register": True}
    values.update(overrides)
    return run_action(
        add_frontend.ACTION,
        add_frontend.AddFrontendArgs(path=project, **values),  # type: ignore[arg-type]
    )


def _crud(project: Path, **overrides: object):
    values: dict[str, object] = {"app": "blog", "model": "Post"}
    values.update(overrides)
    return run_action(
        add_frontend_crud.ACTION,
        add_frontend_crud.AddFrontendCrudArgs(path=project, **values),  # type: ignore[arg-type]
    )


def _add_post(project: Path) -> None:
    run_action(
        ADD_MODEL,
        AddModelArgs(
            app="blog",
            model="Post",
            fields=["title:char:max=200", "body:text"],
            path=project,
        ),
    )


# --- add_celery --------------------------------------------------------------------


def test_add_celery_reports_updated_files_commands_and_the_beat_warning(
    project: Path,
) -> None:
    result = _celery(project)

    assert result.title == "Celery configured"
    assert result.notes
    assert all(note.startswith("Updated `") for note in result.notes)
    assert "Updated `config/celery.py`" in result.notes
    assert result.next_steps[0] == "uv sync"
    assert (
        result.next_steps[-1] == "django-octave add-task blog send_digest --every 3600"
    )
    assert result.next_outro.startswith("Do not use `worker --beat` in production")
    assert result.to_dict()["notes"][-1] == result.next_outro


def test_add_celery_twice_needs_force_and_changes_nothing_without_it(
    project: Path,
) -> None:
    _celery(project)
    before = _files(project)

    with pytest.raises(FileExistsError):
        _celery(project)
    assert _files(project) == before

    _celery(project, force=True)


def test_add_celery_dry_run_changes_nothing_and_equals_a_real_run(
    make_project, project: Path
) -> None:
    twin = make_project()
    before = _files(project)

    dry = run_action(
        add_celery.ACTION, add_celery.AddCeleryArgs(path=project), dry_run=True
    )
    real = _celery(twin)

    assert _files(project) == before
    assert (dry.created, dry.modified) == (real.created, real.modified)
    assert dry.diffs == real.diffs


# --- add_frontend ------------------------------------------------------------------


def test_add_frontend_writes_the_spa_and_lists_the_run_commands(project: Path) -> None:
    result = _frontend(project)

    assert result.ok is True
    assert result.failure == ""
    assert result.title == "Frontend configured"
    # setup_frontend reports the frontend directory as one entry, not each file in it.
    assert "Updated `frontend`" in result.notes
    assert any(path.startswith("frontend/") for path in result.created)
    assert result.next_steps == ("cd frontend", "pnpm install", "pnpm dev")
    assert result.next_outro.startswith("API: ensure Django is running")
    assert "With Docker:" not in result.next_outro
    assert (project / "frontend").is_dir()


def test_add_frontend_adds_the_docker_hint_only_when_there_is_a_compose_file(
    project: Path,
) -> None:
    (project / "docker-compose.yml").write_text("services: {}\n", encoding="utf-8")

    result = _frontend(project)

    assert result.next_outro.endswith(
        "With Docker:\n\n```bash\ndocker compose up web frontend\n```"
    )


def test_add_frontend_twice_needs_force(project: Path) -> None:
    _frontend(project)
    before = _files(project)

    with pytest.raises(FileExistsError):
        _frontend(project)
    assert _files(project) == before


def test_add_frontend_with_crud_generates_pages_for_the_viewsets(project: Path) -> None:
    from django_octave.actions.add_viewset import ACTION as ADD_VIEWSET
    from django_octave.actions.add_viewset import AddViewSetArgs

    _add_post(project)
    run_action(
        ADD_VIEWSET, AddViewSetArgs(app="blog", model="Post", path=project, force=True)
    )

    result = _frontend(project, crud=True)

    assert result.ok is True
    assert any("pages" in note and "ListView.vue" in note for note in result.notes)


def test_add_frontend_failing_crud_step_keeps_the_frontend_and_reports_the_failure(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing(*_args: object, **_kwargs: object) -> None:
        raise ValueError("no viewsets")

    monkeypatch.setattr("django_octave.actions.add_frontend.generate_crud_all", failing)

    result = _frontend(project, crud=True)

    assert result.ok is False
    assert result.failure == "CRUD generation failed: no viewsets"
    assert result.to_dict()["failure"] == "CRUD generation failed: no viewsets"
    assert (project / "frontend").is_dir()
    assert any(path.startswith("frontend/") for path in result.created)


def test_add_frontend_failing_crud_step_is_also_reported_by_a_dry_run(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing(*_args: object, **_kwargs: object) -> None:
        raise ValueError("no viewsets")

    monkeypatch.setattr("django_octave.actions.add_frontend.generate_crud_all", failing)
    before = _files(project)

    result = run_action(
        add_frontend.ACTION,
        add_frontend.AddFrontendArgs(path=project, register=True, crud=True),
        dry_run=True,
    )

    assert result.failure == "CRUD generation failed: no viewsets"
    assert _files(project) == before


def test_add_frontend_unexpected_crud_error_is_not_swallowed_and_undoes_everything(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("a bug, not a user error")

    monkeypatch.setattr("django_octave.actions.add_frontend.generate_crud_all", broken)
    before = _files(project)

    with pytest.raises(RuntimeError, match="a bug"):
        _frontend(project, crud=True)

    assert _files(project) == before


def test_add_frontend_without_a_flag_defaults_to_no_register_and_no_crud(
    make_project,
) -> None:
    project = make_project()

    result = run_action(add_frontend.ACTION, add_frontend.AddFrontendArgs(path=project))

    assert result.ok is True
    assert not (project / "frontend" / "src" / "pages" / "SignupView.vue").exists()


# --- add_frontend_crud -------------------------------------------------------------


@pytest.fixture
def frontend_project(project: Path) -> Path:
    _add_post(project)
    _frontend(project)
    return project


def test_add_frontend_crud_without_a_frontend_names_the_fix(project: Path) -> None:
    _add_post(project)
    before = _files(project)

    with pytest.raises(OctaveError) as info:
        _crud(project)

    assert str(info.value) == "No frontend/ found. Run: django-octave add-frontend"
    assert _files(project) == before


def test_add_frontend_crud_writes_the_pages_and_names_the_routes(
    frontend_project: Path,
) -> None:
    result = _crud(frontend_project)

    assert result.title == "Frontend CRUD for `blog.Post`"
    assert any(note.endswith("ListView.vue`") for note in result.notes)
    (section,) = [s for s in result.sections if s.startswith("## Next steps")]
    assert "- List: `/posts`" in section
    assert "- Edit: `/posts/:id/edit`" in section
    assert result.next_steps == ()


def test_add_frontend_crud_fk_label_override_is_accepted_and_a_bad_one_refused(
    frontend_project: Path,
) -> None:
    _crud(frontend_project, force=True, fk_labels=["owner=email"])

    with pytest.raises(ValueError):
        _crud(frontend_project, force=True, fk_labels=["nonsense"])


@pytest.mark.parametrize("missing", ["app", "model"])
def test_add_frontend_crud_missing_argument_names_what_is_missing(
    frontend_project: Path, missing: str
) -> None:
    with pytest.raises(MissingArgumentError, match=f"required arguments: {missing}$"):
        _crud(frontend_project, **{missing: ""})


def test_add_frontend_crud_unknown_model_changes_nothing(
    frontend_project: Path,
) -> None:
    before = _files(frontend_project)

    # A plain ValueError (not an OctaveError): EXPECTED_ERRORS covers it for the CLI.
    with pytest.raises(ValueError) as info:
        _crud(frontend_project, model="Ghost")

    assert str(info.value) == (
        "No ModelViewSet found for blog.Ghost. Run: django-octave add-viewset blog Ghost"
    )
    assert _files(frontend_project) == before


def test_add_frontend_crud_dry_run_changes_nothing_and_equals_a_real_run(
    make_project, frontend_project: Path
) -> None:
    twin = make_project()
    _add_post(twin)
    _frontend(twin)
    before = _files(frontend_project)

    dry = run_action(
        add_frontend_crud.ACTION,
        add_frontend_crud.AddFrontendCrudArgs(
            app="blog", model="Post", path=frontend_project
        ),
        dry_run=True,
    )
    real = _crud(twin)

    assert _files(frontend_project) == before
    assert (dry.created, dry.modified) == (real.created, real.modified)
    assert dry.diffs == real.diffs
