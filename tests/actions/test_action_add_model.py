"""The add_model action called directly (no CLI)."""

from __future__ import annotations

from pathlib import Path

import pytest

from django_octave.actions.add_model import ACTION, AddModelArgs
from django_octave.actions.runner import run_action
from django_octave.errors import MissingArgumentError, OctaveError
from django_octave.rollback import snapshot_tree


def _files(root: Path) -> dict[str, bytes]:
    return {
        p.relative_to(root).as_posix(): s.data for p, s in snapshot_tree(root).items()
    }


def _args(project: Path, **overrides: object) -> AddModelArgs:
    values: dict[str, object] = {
        "app": "blog",
        "model": "Post",
        "fields": ["title:char:max=200", "published:bool"],
        "path": project,
    }
    values.update(overrides)
    return AddModelArgs(**values)  # type: ignore[arg-type]


def test_add_model_action_writes_the_model_and_syncs_the_stubs(project: Path) -> None:
    result = run_action(ACTION, _args(project))

    assert "apps/blog/models.py" in result.modified
    models = (project / "apps" / "blog" / "models.py").read_text(encoding="utf-8")
    assert "title = models.CharField" in models
    assert "published = models.BooleanField" in models
    assert result.title == "Added model `Post` to `apps.blog`"
    assert result.notes == (
        "Fields: title, published",
        "Serializer / admin / viewset / router updated",
    )
    assert result.next_steps == (
        f"cd {project.resolve()}",
        "uv run python manage.py makemigrations blog",
        "uv run python manage.py migrate",
    )


def test_add_model_action_without_fields_uses_the_default_field(project: Path) -> None:
    run_action(ACTION, _args(project, fields=[]))

    models = (project / "apps" / "blog" / "models.py").read_text(encoding="utf-8")
    assert "name = models.CharField" in models


@pytest.mark.parametrize(
    ("overrides", "missing"),
    [
        ({"app": ""}, "app"),
        ({"model": ""}, "model"),
        ({"app": "", "model": ""}, "app, model"),
    ],
)
def test_add_model_action_missing_argument_names_what_is_missing(
    project: Path, overrides: dict[str, object], missing: str
) -> None:
    before = _files(project)

    with pytest.raises(MissingArgumentError, match=f"required arguments: {missing}$"):
        run_action(ACTION, _args(project, **overrides))

    assert _files(project) == before


def test_add_model_action_existing_model_needs_force(project: Path) -> None:
    run_action(ACTION, _args(project))
    before = _files(project)

    with pytest.raises(FileExistsError, match="Use --force to replace it"):
        run_action(ACTION, _args(project))
    assert _files(project) == before

    run_action(ACTION, _args(project, fields=["title:char"], force=True))
    models = (project / "apps" / "blog" / "models.py").read_text(encoding="utf-8")
    assert "published" not in models


def test_add_model_action_unknown_app_names_the_fix(project: Path) -> None:
    with pytest.raises(FileNotFoundError) as info:
        run_action(ACTION, _args(project, app="nope"))

    assert str(info.value) == "App apps.nope not found. Run: django-octave add nope"


def test_add_model_action_invalid_field_type_is_an_octave_error(project: Path) -> None:
    before = _files(project)

    with pytest.raises(OctaveError, match="Unknown field type 'wat'"):
        run_action(ACTION, _args(project, fields=["x:wat"]))

    assert _files(project) == before


def test_add_model_action_reports_generated_related_names_as_a_section(
    project: Path,
) -> None:
    result = run_action(
        ACTION,
        _args(
            project,
            model="Comment",
            fields=["a:fk:to=users.User", "b:fk:to=users.User"],
        ),
    )

    (section,) = result.sections
    assert section.startswith("## related_name\n")
    assert "- `a` → `comment_a`" in section
    assert "- `b` → `comment_b`" in section
    assert result.to_dict()["notes"][-1] == section


def test_add_model_action_failure_after_the_model_was_written_rolls_everything_back(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class StubBoom(OctaveError, ValueError):
        pass

    def boom(*_args: object, **_kwargs: object) -> None:
        raise StubBoom("stub sync failed")

    monkeypatch.setattr("django_octave.actions.add_model.sync_api_stubs", boom)
    before = _files(project)

    with pytest.raises(StubBoom):
        run_action(ACTION, _args(project))

    assert _files(project) == before


def test_add_model_action_dry_run_changes_nothing_and_matches_a_real_run(
    make_project, project: Path
) -> None:
    twin = make_project()
    before = _files(project)

    dry = run_action(ACTION, _args(project), dry_run=True)
    real = run_action(ACTION, _args(twin))

    assert _files(project) == before
    assert dry.dry_run is True
    assert (dry.created, dry.modified, dry.deleted) == (
        real.created,
        real.modified,
        real.deleted,
    )
    assert dry.diffs == real.diffs
    assert dry.next_steps[0] == f"cd {project.resolve()}"
    assert real.next_steps[0] == f"cd {twin.resolve()}"


def test_add_model_action_is_registered_data(project: Path) -> None:
    assert ACTION.name == "add_model"
    assert ACTION.cli_name == "add-model"
    assert ACTION.force_field == "force"
    assert ACTION.writes is True
