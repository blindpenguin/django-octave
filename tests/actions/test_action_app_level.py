"""add_app, add_permission, add_action and add_task called directly (no CLI)."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from django_octave.actions import add_action, add_app, add_permission, add_task
from django_octave.actions.runner import run_action
from django_octave.cli import app
from django_octave.errors import MissingArgumentError, OctaveError
from django_octave.rollback import snapshot_tree

runner = CliRunner()


def _files(root: Path) -> dict[str, bytes]:
    return {
        p.relative_to(root).as_posix(): s.data for p, s in snapshot_tree(root).items()
    }


# --- add_app -----------------------------------------------------------------------


def _add_app(project: Path, **overrides: object):
    values: dict[str, object] = {"name": "shop", "path": project}
    values.update(overrides)
    return run_action(add_app.ACTION, add_app.AddAppArgs(**values))  # type: ignore[arg-type]


def test_add_app_creates_the_app_and_registers_it(project: Path) -> None:
    result = _add_app(project)

    assert (project / "apps" / "shop" / "models.py").is_file()
    settings = (project / "config" / "settings" / "base.py").read_text(encoding="utf-8")
    assert "apps.shop" in settings
    assert result.title == "Added `apps.shop`"
    assert result.notes[0] == "Model: `Shop`"
    assert result.notes[2] == "Registered in `INSTALLED_APPS`"
    assert result.next_steps == (
        f"cd {project.resolve()}",
        "uv run python manage.py makemigrations shop",
        "uv run python manage.py migrate",
    )


def test_add_app_starter_model_name_can_be_chosen(project: Path) -> None:
    result = _add_app(project, model="Thing")

    assert result.notes[0] == "Model: `Thing`"


def test_add_app_missing_name_changes_nothing(project: Path) -> None:
    before = _files(project)

    with pytest.raises(MissingArgumentError, match="required arguments: name$"):
        _add_app(project, name="")

    assert _files(project) == before


def test_add_app_existing_app_needs_force(project: Path) -> None:
    before = _files(project)

    with pytest.raises(FileExistsError):
        _add_app(project, name="blog")
    assert _files(project) == before

    _add_app(project, name="blog", force=True)


def test_add_app_failing_url_patch_leaves_no_half_added_app(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class PatchRefused(OctaveError, ValueError):
        pass

    def refuse(*_args: object, **_kwargs: object) -> None:
        raise PatchRefused("urls.py cannot be patched")

    monkeypatch.setattr("django_octave.actions.add_app.patch_urls", refuse)
    before = _files(project)

    with pytest.raises(PatchRefused):
        _add_app(project)

    assert _files(project) == before


def test_add_app_dry_run_changes_nothing_and_equals_a_real_run(
    make_project, project: Path
) -> None:
    twin = make_project()
    before = _files(project)

    dry = run_action(
        add_app.ACTION, add_app.AddAppArgs(name="shop", path=project), dry_run=True
    )
    real = run_action(add_app.ACTION, add_app.AddAppArgs(name="shop", path=twin))

    assert _files(project) == before
    assert (dry.created, dry.modified) == (real.created, real.modified)
    assert dry.diffs == real.diffs


# --- add_permission ----------------------------------------------------------------


def _add_permission(project: Path, **overrides: object):
    values: dict[str, object] = {"app": "blog", "class_name": "IsMine", "path": project}
    values.update(overrides)
    return run_action(
        add_permission.ACTION,
        add_permission.AddPermissionArgs(**values),  # type: ignore[arg-type]
    )


def test_add_permission_owner_preset_not_wired_explains_the_viewset_step(
    project: Path,
) -> None:
    result = _add_permission(project)

    assert result.title == "Permission `IsMine`"
    assert result.notes[0] == "Preset: `owner`"
    assert result.notes[1] == "Updated `apps/blog/permissions.py`"
    assert result.next_intro.startswith("This class only checks single objects.")
    assert result.next_steps == (
        "django-octave add-viewset blog YourModel --permission IsMine --force",
    )
    assert result.to_dict()["notes"][-1] == result.next_intro


def test_add_permission_wired_to_a_viewset_reports_it_and_skips_the_intro(
    project_with_post: Path,
) -> None:
    run_action(
        add_permission.ACTION,
        add_permission.AddPermissionArgs(
            app="blog",
            class_name="IsStaff",
            preset="staff_or_read",
            path=project_with_post,
        ),
    )

    result = _add_permission(
        project_with_post,
        class_name="IsStaff",
        preset="staff_or_read",
        viewset="Post",
        force=True,
    )

    assert "Wired to `PostViewSet` (`append=False`)" in result.notes
    assert result.next_intro == ""


@pytest.mark.parametrize(
    ("overrides", "missing"),
    [({"app": ""}, "app"), ({"class_name": ""}, "class_name")],
)
def test_add_permission_missing_argument_names_what_is_missing(
    project: Path, overrides: dict[str, object], missing: str
) -> None:
    with pytest.raises(MissingArgumentError, match=f"required arguments: {missing}$"):
        _add_permission(project, **overrides)


def test_add_permission_unknown_preset_and_app_are_refused_without_changes(
    project: Path,
) -> None:
    before = _files(project)

    with pytest.raises(OctaveError):
        _add_permission(project, preset="nope")
    with pytest.raises(FileNotFoundError) as info:
        _add_permission(project, app="nope")

    assert str(info.value) == "App apps.nope not found. Run: django-octave add nope"
    assert _files(project) == before


def test_add_permission_tenant_member_without_the_mixin_warns(tmp_path: Path) -> None:
    created = runner.invoke(
        app,
        ["new", "mt", "-d", "sqlite", "--no-docker", "--multitenancy",
         "--no-frontend", "--path", str(tmp_path)],
    )  # fmt: skip
    assert created.exit_code == 0, created.output
    root = tmp_path / "mt"
    assert runner.invoke(app, ["add", "shop", "--path", str(root)]).exit_code == 0
    views = root / "apps" / "shop" / "views.py"
    views.write_text(
        views.read_text(encoding="utf-8")
        + "\n\nclass PlainViewSet(viewsets.ModelViewSet):\n    pass\n",
        encoding="utf-8",
    )

    result = _add_permission(
        root, app="shop", class_name="IsMember", preset="tenant_member", viewset="Plain"
    )

    (warning,) = result.warnings
    assert warning.startswith("PlainViewSet has no TenantScopedMixin")
    assert result.to_dict()["notes"][0] == warning


# --- add_action --------------------------------------------------------------------


def _add_action(project: Path, **overrides: object):
    values: dict[str, object] = {
        "app": "blog",
        "viewset": "Post",
        "action_name": "publish",
        "path": project,
    }
    values.update(overrides)
    return run_action(
        add_action.ACTION,
        add_action.AddActionArgs(**values),  # type: ignore[arg-type]
    )


def test_add_action_detail_action_reports_kind_methods_and_route(
    project_with_post: Path,
) -> None:
    result = _add_action(project_with_post)

    assert result.title == "Action `publish` on `PostViewSet`"
    assert result.notes[0] == "Updated `apps/blog/views.py`"
    assert result.notes[1] == "Kind: `detail` · methods: `post`"
    assert result.notes[2].startswith("Route shape: `")
    assert result.sections == (
        "Router registration is unchanged; `@action` is auto-discovered.",
    )
    assert result.next_steps == ()
    assert "def publish" in (project_with_post / "apps/blog/views.py").read_text(
        encoding="utf-8"
    )


def test_add_action_list_action_with_methods_is_normalised(
    project_with_post: Path,
) -> None:
    result = _add_action(
        project_with_post,
        action_name="recent",
        detail=False,
        methods=["GET", " post "],
        url_path="recent-posts",
    )

    assert result.notes[1] == "Kind: `list` · methods: `get, post`"
    assert "recent-posts" in result.notes[2]


def test_add_action_default_methods_follow_the_kind(project_with_post: Path) -> None:
    detail = _add_action(project_with_post, action_name="one")
    listing = _add_action(project_with_post, action_name="many", detail=False)

    assert detail.notes[1].endswith("methods: `post`")
    assert listing.notes[1].endswith("methods: `get`")


@pytest.mark.parametrize(
    "overrides",
    [{"tag": "bad tag!"}, {"url_path": "bad path"}, {"methods": ["yeet"]}],
)
def test_add_action_invalid_options_are_refused_without_changes(
    project_with_post: Path, overrides: dict[str, object]
) -> None:
    before = _files(project_with_post)

    with pytest.raises(OctaveError):
        _add_action(project_with_post, **overrides)

    assert _files(project_with_post) == before


def test_add_action_existing_action_needs_force(project_with_post: Path) -> None:
    _add_action(project_with_post)
    before = _files(project_with_post)

    with pytest.raises(FileExistsError):
        _add_action(project_with_post)
    assert _files(project_with_post) == before

    _add_action(project_with_post, force=True)


@pytest.mark.parametrize("missing", ["app", "viewset", "action_name"])
def test_add_action_missing_argument_names_what_is_missing(
    project_with_post: Path, missing: str
) -> None:
    with pytest.raises(MissingArgumentError, match=f"required arguments: {missing}$"):
        _add_action(project_with_post, **{missing: ""})


def test_add_action_dry_run_changes_nothing_and_equals_a_real_run(
    make_project, project_with_post: Path
) -> None:
    twin = make_project()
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
    before = _files(project_with_post)
    args = dict(app="blog", viewset="Post", action_name="publish")

    dry = run_action(
        add_action.ACTION,
        add_action.AddActionArgs(path=project_with_post, **args),
        dry_run=True,
    )
    real = run_action(add_action.ACTION, add_action.AddActionArgs(path=twin, **args))

    assert _files(project_with_post) == before
    assert dry.diffs == real.diffs
    assert dry.modified == real.modified


# --- add_task ----------------------------------------------------------------------


@pytest.fixture
def celery_project(project: Path) -> Path:
    assert runner.invoke(app, ["add-celery", "--path", str(project)]).exit_code == 0
    return project


def _add_task(project: Path, **overrides: object):
    values: dict[str, object] = {
        "app": "blog",
        "task_name": "send_digest",
        "path": project,
    }
    values.update(overrides)
    return run_action(
        add_task.ACTION,
        add_task.AddTaskArgs(**values),  # type: ignore[arg-type]
    )


def test_add_task_writes_the_task_and_lists_the_worker_commands(
    celery_project: Path,
) -> None:
    result = _add_task(celery_project)

    assert result.title == "Task `send_digest`"
    assert result.notes == ("Updated `apps/blog/tasks.py`",)
    assert result.next_steps == (
        "uv run celery -A config worker -l INFO",
        "uv run celery -A config beat -l INFO",
    )
    assert "def send_digest" in (celery_project / "apps/blog/tasks.py").read_text(
        encoding="utf-8"
    )


@pytest.mark.parametrize(
    "schedule", [{"every": 30.0}, {"crontab": "0 8 * * *"}], ids=["every", "crontab"]
)
def test_add_task_with_a_schedule_names_the_beat_key(
    celery_project: Path, schedule: dict[str, object]
) -> None:
    result = _add_task(celery_project, bind=True, **schedule)

    assert (
        result.notes[1] == "Beat schedule key `blog.send_digest` in `config/celery.py`"
    )


def test_add_task_invalid_crontab_changes_nothing(celery_project: Path) -> None:
    before = _files(celery_project)

    with pytest.raises(OctaveError):
        _add_task(celery_project, crontab="not a cron")

    assert _files(celery_project) == before


def test_add_task_existing_task_needs_force(celery_project: Path) -> None:
    _add_task(celery_project)
    before = _files(celery_project)

    with pytest.raises(FileExistsError):
        _add_task(celery_project)
    assert _files(celery_project) == before

    _add_task(celery_project, force=True)


@pytest.mark.parametrize("missing", ["app", "task_name"])
def test_add_task_missing_argument_names_what_is_missing(
    celery_project: Path, missing: str
) -> None:
    with pytest.raises(MissingArgumentError, match=f"required arguments: {missing}$"):
        _add_task(celery_project, **{missing: ""})


def test_add_task_dry_run_changes_nothing_and_equals_a_real_run(
    make_project, celery_project: Path
) -> None:
    twin = make_project()
    assert runner.invoke(app, ["add-celery", "--path", str(twin)]).exit_code == 0
    before = _files(celery_project)

    dry = run_action(
        add_task.ACTION,
        add_task.AddTaskArgs(
            app="blog", task_name="ping", every=5.0, path=celery_project
        ),
        dry_run=True,
    )
    real = run_action(
        add_task.ACTION,
        add_task.AddTaskArgs(app="blog", task_name="ping", every=5.0, path=twin),
    )

    assert _files(celery_project) == before
    assert (dry.created, dry.modified) == (real.created, real.modified)
    assert dry.diffs == real.diffs
