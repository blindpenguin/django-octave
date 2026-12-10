"""A dry run is the real run on a copy: prove it for every action (Requirement 2.4).

Each action runs dry on one copy of a fully-featured project and for real on another.
The two must report the same files and diffs, the dry copy must be untouched, and no
scratch path may appear in anything a run reports.
"""

from __future__ import annotations

import json
import os
import shutil
import time
from collections.abc import Callable
from pathlib import Path

import pytest
from typer.testing import CliRunner

from django_octave.actions.add_app import ACTION as ADD_APP
from django_octave.actions.add_app import AddAppArgs
from django_octave.actions.add_model import ACTION as ADD_MODEL
from django_octave.actions.add_model import AddModelArgs
from django_octave.actions.base import ActionResult
from django_octave.actions.registry import ACTIONS as REGISTERED_ACTIONS
from django_octave.actions.runner import run_action
from django_octave.cli import app
from django_octave.rollback import snapshot_tree

SCRATCH_MARKER = "django-octave-dry-"

# Keyword arguments (besides ``path``) that make each action do real work on the
# fully-featured project below. ``force`` is set where the thing already exists.
CASES: dict[str, dict[str, object]] = {
    "add_app": {"name": "shop"},
    "add_model": {"app": "blog", "model": "Comment", "fields": ["text:text"]},
    "add_serializer": {
        "app": "blog",
        "model": "Post",
        "fields": ["title"],
        "include_id": False,
        "force": True,
    },
    "add_viewset": {"app": "blog", "model": "Post", "force": True},
    "add_permission": {"app": "blog", "class_name": "IsMine"},
    "add_action": {"app": "blog", "viewset": "Post", "action_name": "publish"},
    "add_admin": {"app": "blog", "model": "Post", "force": True},
    "add_test": {"app": "blog", "model": "Post"},
    "add_celery": {"force": True},
    "add_task": {"app": "blog", "task_name": "send_digest", "every": 60.0},
    "add_frontend": {"register": True, "crud": True, "force": True},
    "add_frontend_crud": {"app": "blog", "model": "Post", "force": True},
    "new_project": {"name": "demo", "docker": True, "celery": True},
}


ACTIONS = REGISTERED_ACTIONS


def _files(root: Path) -> dict[str, bytes]:
    return {
        p.relative_to(root).as_posix(): s.data for p, s in snapshot_tree(root).items()
    }


def _normalised(result: ActionResult, root: Path) -> str:
    """The result as JSON with the project's own path replaced, for comparing copies.

    ``dry_run`` is left out: it is the one field that is meant to differ.
    """
    data = {key: value for key, value in result.to_dict().items() if key != "dry_run"}
    return json.dumps(data, sort_keys=True).replace(str(root.resolve()), "<ROOT>")


@pytest.fixture(scope="module")
def rich_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A project that has an app, a model with its stubs, Celery and a frontend."""
    runner = CliRunner()
    parent = tmp_path_factory.mktemp("equivalence-template")
    root = parent / "proj"

    def run(*args: str) -> None:
        result = runner.invoke(app, list(args))
        assert result.exit_code == 0, result.output

    run("new", "proj", "-d", "sqlite", "--no-docker", "--no-multitenancy",
        "--no-frontend", "--path", str(parent))  # fmt: skip
    run("add", "blog", "--path", str(root))
    run(
        "add-model",
        "blog",
        "Post",
        "--fields",
        "title:char:max=200,body:text",
        "--path",
        str(root),
    )
    run("add-celery", "--path", str(root))
    run("add-frontend", "--register", "--no-crud", "--path", str(root))
    return root


@pytest.fixture
def make_copy(rich_template: Path, tmp_path: Path) -> Callable[[], Path]:
    count = 0

    def _make() -> Path:
        nonlocal count
        count += 1
        target = tmp_path / f"copy{count}" / "proj"
        shutil.copytree(rich_template, target)
        return target

    return _make


def test_every_action_has_an_equivalence_case() -> None:
    assert set(ACTIONS) == set(CASES), (
        "Add a case for each new action (and drop cases of removed ones): "
        f"actions without a case: {sorted(set(ACTIONS) - set(CASES))}, "
        f"cases without an action: {sorted(set(CASES) - set(ACTIONS))}"
    )
    assert len(ACTIONS) == 13


@pytest.mark.parametrize("name", sorted(CASES))
def test_dry_run_equals_a_real_run_for_every_action(
    name: str, make_copy: Callable[[], Path], tmp_path: Path
) -> None:
    action = ACTIONS[name]
    if name == "new_project":
        dry_root, real_root = tmp_path / "dry-parent", tmp_path / "real-parent"
        dry_root.mkdir()
        real_root.mkdir()
        project_of = lambda parent: parent / "demo"  # noqa: E731
    else:
        dry_root, real_root = make_copy(), make_copy()
        project_of = lambda root: root  # noqa: E731
    before = _files(dry_root)

    dry = run_action(action, action.args(path=dry_root, **CASES[name]), dry_run=True)
    real = run_action(action, action.args(path=real_root, **CASES[name]))

    assert _files(dry_root) == before, "the dry run changed the tree"
    assert dry.dry_run is True
    assert real.dry_run is False
    assert (dry.created, dry.modified, dry.deleted, dry.unchanged) == (
        real.created,
        real.modified,
        real.deleted,
        real.unchanged,
    )
    assert dry.diffs == real.diffs
    assert dry.ok is real.ok
    assert dry.failure == real.failure
    assert _normalised(dry, project_of(dry_root)) == _normalised(
        real, project_of(real_root)
    )
    # Re-running with --force may rewrite identical files (add_celery does), which still
    # counts: the dry run has to report those too. A case that touches nothing proves
    # nothing.
    assert real.created or real.modified or real.unchanged, "the case did no work"


@pytest.mark.parametrize("name", sorted(CASES))
def test_no_action_reports_or_writes_the_scratch_path(
    name: str, make_copy: Callable[[], Path], tmp_path: Path
) -> None:
    action = ACTIONS[name]
    root = tmp_path / "parent" if name == "new_project" else make_copy()
    root.mkdir(exist_ok=True)

    dry = run_action(action, action.args(path=root, **CASES[name]), dry_run=True)

    assert SCRATCH_MARKER not in json.dumps(dry.to_dict())
    assert SCRATCH_MARKER not in dry.title
    # A real run must not write the marker into any generated file either.
    real_root = tmp_path / "real" if name == "new_project" else make_copy()
    real_root.mkdir(exist_ok=True)
    run_action(action, action.args(path=real_root, **CASES[name]))
    leaked = [
        p for p, data in _files(real_root).items() if SCRATCH_MARKER.encode() in data
    ]
    assert leaked == []


# --- performance -------------------------------------------------------------------

BUDGET_SECONDS = 2.0
APP_COUNT = 20


@pytest.fixture(scope="module")
def twenty_app_project(
    rich_template: Path, tmp_path_factory: pytest.TempPathFactory
) -> Path:
    root = tmp_path_factory.mktemp("twenty-apps") / "proj"
    shutil.copytree(rich_template, root)
    for index in range(APP_COUNT):
        run_action(ADD_APP, AddAppArgs(name=f"module{index}", path=root))
        run_action(
            ADD_MODEL,
            AddModelArgs(
                app=f"module{index}",
                model="Item",
                fields=["title:char:max=100", "body:text"],
                path=root,
            ),
        )
    return root


@pytest.mark.timing
@pytest.mark.skipif(
    os.environ.get("OCTAVE_SKIP_TIMING") == "1"
    or "PYTEST_XDIST_WORKER" in os.environ,
    reason="time limits do not hold in parallel runs, or OCTAVE_SKIP_TIMING=1",
)
def test_a_dry_run_on_a_twenty_app_project_stays_within_the_budget(
    twenty_app_project: Path,
) -> None:
    args = AddModelArgs(
        app="module3", model="Extra", fields=["title:char"], path=twenty_app_project
    )
    run_action(ADD_MODEL, args, dry_run=True)  # warm the imports and caches

    start = time.perf_counter()
    result = run_action(ADD_MODEL, args, dry_run=True)
    elapsed = time.perf_counter() - start

    print(f"\n20-app dry run: {elapsed:.3f}s (budget {BUDGET_SECONDS}s)")
    assert result.dry_run is True
    assert elapsed < BUDGET_SECONDS, (
        f"dry run took {elapsed:.2f}s, budget {BUDGET_SECONDS}s"
    )
