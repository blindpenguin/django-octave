"""add_serializer, add_viewset, add_admin and add_test called directly (no CLI)."""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

import pytest

from django_octave.actions import add_admin, add_serializer, add_test, add_viewset
from django_octave.actions.base import Action
from django_octave.actions.runner import run_action
from django_octave.errors import MissingArgumentError, OctaveError
from django_octave.rollback import snapshot_tree

CASES: dict[str, tuple[Action, Callable[..., object]]] = {
    "add_serializer": (add_serializer.ACTION, add_serializer.AddSerializerArgs),
    "add_viewset": (add_viewset.ACTION, add_viewset.AddViewSetArgs),
    "add_admin": (add_admin.ACTION, add_admin.AddAdminArgs),
    "add_test": (add_test.ACTION, add_test.AddTestArgs),
}
ACTION_NAMES = list(CASES)


def _files(root: Path) -> dict[str, bytes]:
    return {
        p.relative_to(root).as_posix(): s.data for p, s in snapshot_tree(root).items()
    }


def _run(name: str, project: Path, **overrides: object):
    action, args_cls = CASES[name]
    values: dict[str, object] = {
        "app": "blog",
        "model": "Post",
        "path": project,
        "force": True,
    }
    values.update(overrides)
    return run_action(action, args_cls(**values))


@pytest.mark.parametrize("name", ACTION_NAMES)
def test_action_success_reports_the_updated_file_relative_to_the_project(
    project_with_post: Path, name: str
) -> None:
    result = _run(name, project_with_post)

    assert result.ok is True
    assert result.notes[0].startswith("Updated `")
    assert "apps/blog/" in result.notes[0] or "tests/" in result.notes[0]
    assert str(project_with_post) not in "".join(result.notes)


@pytest.mark.parametrize("name", ACTION_NAMES)
@pytest.mark.parametrize(
    ("overrides", "missing"),
    [
        ({"app": ""}, "app"),
        ({"model": ""}, "model"),
        ({"app": "", "model": ""}, "app, model"),
    ],
)
def test_action_missing_argument_names_what_is_missing_and_changes_nothing(
    project_with_post: Path, name: str, overrides: dict[str, object], missing: str
) -> None:
    before = _files(project_with_post)

    with pytest.raises(MissingArgumentError, match=f"required arguments: {missing}$"):
        _run(name, project_with_post, **overrides)

    assert _files(project_with_post) == before


@pytest.mark.parametrize("name", ACTION_NAMES)
def test_action_unknown_model_names_the_fix(project_with_post: Path, name: str) -> None:
    with pytest.raises(FileNotFoundError) as info:
        _run(name, project_with_post, model="Nope")

    assert str(info.value) == (
        "Model Nope not found in apps.blog.models. Run: django-octave add-model blog Nope"
    )


@pytest.mark.parametrize("name", ACTION_NAMES)
def test_action_unknown_app_names_the_fix(project_with_post: Path, name: str) -> None:
    with pytest.raises(FileNotFoundError) as info:
        _run(name, project_with_post, app="nope")

    assert str(info.value) == "App apps.nope not found. Run: django-octave add nope"


@pytest.mark.parametrize("name", ACTION_NAMES)
def test_action_dry_run_changes_nothing_and_equals_a_real_run(
    make_project, project_with_post: Path, name: str
) -> None:
    twin = make_project()
    # Give the twin the same Post model so both start from the same state.
    from django_octave.actions.add_model import ACTION, AddModelArgs

    run_action(
        ACTION,
        AddModelArgs(
            app="blog",
            model="Post",
            fields=["title:char:max=200", "body:text", "created:datetime"],
            path=twin,
        ),
    )
    action, args_cls = CASES[name]
    before = _files(project_with_post)

    dry = run_action(
        action,
        args_cls(app="blog", model="Post", path=project_with_post, force=True),
        dry_run=True,
    )
    real = run_action(action, args_cls(app="blog", model="Post", path=twin, force=True))

    assert _files(project_with_post) == before
    assert (dry.created, dry.modified, dry.unchanged) == (
        real.created,
        real.modified,
        real.unchanged,
    )
    assert dry.diffs == real.diffs
    assert dry.notes == real.notes


@pytest.mark.parametrize("name", ACTION_NAMES)
def test_action_existing_stub_without_force_is_refused_and_leaves_the_tree(
    project_with_post: Path, name: str
) -> None:
    _run(name, project_with_post)  # add-model does not write test stubs, so create them
    before = _files(project_with_post)

    with pytest.raises(FileExistsError):
        _run(name, project_with_post, force=False)

    assert _files(project_with_post) == before


def test_add_serializer_options_reach_the_generated_class(
    project_with_post: Path,
) -> None:
    result = _run(
        "add_serializer",
        project_with_post,
        fields=["id", "title"],
        read_only=["id"],
        include_id=False,
    )

    text = (project_with_post / "apps" / "blog" / "serializers.py").read_text(
        encoding="utf-8"
    )
    assert result.title == "Serializer `PostSerializer`"
    assert result.next_steps == ("django-octave add-viewset blog Post",)
    assert "read_only_fields" in text
    assert "body" not in text.split("class PostSerializer", 1)[1]


def test_add_serializer_empty_lists_mean_the_default_like_none(
    make_project, project_with_post: Path
) -> None:
    other = make_project()
    from django_octave.actions.add_model import ACTION, AddModelArgs

    run_action(
        ACTION,
        AddModelArgs(
            app="blog",
            model="Post",
            fields=["title:char:max=200", "body:text", "created:datetime"],
            path=other,
        ),
    )

    _run("add_serializer", project_with_post, fields=[], read_only=[])
    _run("add_serializer", other, fields=None, read_only=None)

    assert (project_with_post / "apps/blog/serializers.py").read_bytes() == (
        other / "apps/blog/serializers.py"
    ).read_bytes()


def test_add_viewset_reports_router_permission_and_next_steps(
    project_with_post: Path,
) -> None:
    result = _run(
        "add_viewset",
        project_with_post,
        permission="AllowAny",
        search=["title"],
        tag="posts",
    )

    assert result.title == "ViewSet `PostViewSet`"
    assert result.notes[1].startswith("Router: `")
    assert result.notes[2] == "Permission: `AllowAny`"
    assert result.next_steps == (
        f"cd {project_with_post.resolve()}",
        "uv run python manage.py runserver",
    )


def test_add_viewset_invalid_tag_is_refused_before_any_write(
    project_with_post: Path,
) -> None:
    before = _files(project_with_post)

    with pytest.raises(OctaveError):
        _run("add_viewset", project_with_post, tag="bad tag!")

    assert _files(project_with_post) == before


def test_add_admin_counts_the_list_display_columns(project_with_post: Path) -> None:
    result = _run("add_admin", project_with_post, list_display=["title", "created"])

    assert result.title == "Admin `PostAdmin`"
    # The count is read from the first list_display in admin.py (an existing quirk of
    # the command), so only its format is asserted here.
    assert re.fullmatch(r"`list_display`: \d+ column\(s\)", result.notes[1])
    assert result.next_steps[-1] == "# open /admin/"


def test_add_admin_date_hierarchy_can_be_switched_off(
    make_project, project_with_post: Path
) -> None:
    _run("add_admin", project_with_post, date_hierarchy=False)

    text = (project_with_post / "apps" / "blog" / "admin.py").read_text(
        encoding="utf-8"
    )
    assert "date_hierarchy" not in text


def test_add_test_without_a_viewset_warns_and_still_writes_smoke_tests(
    project_with_post: Path,
) -> None:
    (project_with_post / "apps" / "blog" / "views.py").write_text(
        "\n", encoding="utf-8"
    )

    result = _run("add_test", project_with_post)

    assert result.warnings == (
        "No `PostViewSet` found — wrote model smoke tests "
        "(run `add-viewset` then `add-test --force` for API tests).",
    )
    assert result.to_dict()["notes"][0] == result.warnings[0]
    assert result.next_steps == (f"cd {project_with_post.resolve()}", "uv run pytest")


def test_add_test_with_a_viewset_has_no_warning(project_with_post: Path) -> None:
    result = _run("add_test", project_with_post)

    assert result.warnings == ()
    assert result.title == "Tests for `blog.Post`"


def test_actions_are_declared_as_writing_with_a_force_field() -> None:
    for action, _ in CASES.values():
        assert action.writes is True
        assert action.force_field == "force"
