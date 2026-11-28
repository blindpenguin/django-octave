"""``--dry-run`` on every generating command: a plan is printed and nothing is written."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from django_octave.cli import app
from django_octave.rollback import snapshot_tree

runner = CliRunner()


def _tree(root: Path) -> dict[str, bytes]:
    return {
        p.relative_to(root).as_posix(): s.data for p, s in snapshot_tree(root).items()
    }


def _flat(text: str) -> str:
    return " ".join(text.split())


def _run(*args: str, expect: int = 0) -> str:
    result = runner.invoke(app, list(args))
    assert result.exit_code == expect, result.output
    return result.output


@pytest.fixture(scope="module")
def template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A project with an app, a model + viewset, Celery and a frontend, built once."""
    parent = tmp_path_factory.mktemp("dry-run-template")
    root = parent / "proj"
    _run("new", "proj", "-d", "sqlite", "--no-docker", "--no-multitenancy",
         "--no-frontend", "--path", str(parent))  # fmt: skip
    path = str(root)
    _run("add", "blog", "--path", path)
    _run(
        "add-model",
        "blog",
        "Post",
        "--fields",
        "title:char:max=200,body:text",
        "--path",
        path,
    )
    _run("add-celery", "--path", path)
    _run("add-frontend", "--no-register", "--no-crud", "--path", path)
    return root


@pytest.fixture
def project(template: Path, tmp_path: Path) -> Path:
    target = tmp_path / "proj"
    shutil.copytree(template, target)
    return target


# One invocation per generating command; --force where the stub already exists.
COMMANDS: dict[str, list[str]] = {
    "add": ["add", "shop"],
    "add-model": ["add-model", "blog", "Comment", "--fields", "text:text"],
    "add-serializer": ["add-serializer", "blog", "Post", "--force"],
    "add-viewset": ["add-viewset", "blog", "Post", "--force"],
    "add-permission": ["add-permission", "blog", "IsMine"],
    "add-action": ["add-action", "blog", "Post", "publish"],
    "add-admin": ["add-admin", "blog", "Post", "--force"],
    "add-test": ["add-test", "blog", "Post"],
    "add-celery": ["add-celery", "--force"],
    "add-task": ["add-task", "blog", "send_digest"],
    "add-frontend": ["add-frontend", "--no-register", "--no-crud", "--force"],
    "add-frontend-crud": ["add-frontend-crud", "blog", "Post", "--force"],
}


@pytest.mark.parametrize("command", list(COMMANDS))
def test_dry_run_prints_a_plan_and_writes_nothing(project: Path, command: str) -> None:
    before = _tree(project)

    output = _run(*COMMANDS[command], "--path", str(project), "--dry-run")

    assert _tree(project) == before
    flat = _flat(output)
    assert "Dry run" in flat
    assert "Nothing was written." in flat
    assert "Next steps" not in flat


def test_dry_run_of_new_creates_nothing_and_lists_the_files(tmp_path: Path) -> None:
    output = _run(
        "new", "demo", "-d", "sqlite", "--no-docker", "--no-multitenancy",
        "--no-frontend", "--path", str(tmp_path), "--dry-run",
    )  # fmt: skip

    assert list(tmp_path.iterdir()) == []
    flat = _flat(output)
    assert "Would create" in flat
    assert "• manage.py" in flat


def test_dry_run_created_files_show_their_size_not_their_content(project: Path) -> None:
    output = _flat(_run("add", "shop", "--path", str(project), "--dry-run"))

    assert re.search(r"• apps/shop/models\.py \(\+\d+ lines\)", output)
    assert "class Shop" not in output


def test_dry_run_modified_files_show_a_unified_diff(project: Path) -> None:
    output = _run(
        "add-model",
        "blog",
        "Comment",
        "--fields",
        "text:text",
        "--path",
        str(project),
        "--dry-run",
    )

    assert "Would modify" in _flat(output)
    assert "--- a/apps/blog/models.py" in output
    assert "+++ b/apps/blog/models.py" in output
    assert "+class Comment" in output


def test_dry_run_plan_lists_exactly_the_files_a_real_run_changes(
    template: Path, tmp_path: Path
) -> None:
    planned_root = tmp_path / "planned"
    real_root = tmp_path / "real"
    shutil.copytree(template, planned_root)
    shutil.copytree(template, real_root)
    args = ["add-model", "blog", "Comment", "--fields", "text:text"]

    plan = _run(*args, "--path", str(planned_root), "--dry-run")
    before = _tree(real_root)
    _run(*args, "--path", str(real_root))
    after = _tree(real_root)

    changed = sorted(p for p in after if before.get(p) != after[p])
    planned = sorted(re.findall(r"^\s*•\s+(\S+)", plan, flags=re.M))
    assert planned == changed


def test_dry_run_reports_the_same_error_as_a_real_run(project: Path) -> None:
    before = _tree(project)
    args = [
        "add-model",
        "blog",
        "Post",
        "--fields",
        "title:char",
        "--path",
        str(project),
    ]

    real = _run(*args, expect=1)
    dry = _run(*args, "--dry-run", expect=1)

    assert _flat(dry) == _flat(real)
    assert "already exists" in _flat(dry)
    assert _tree(project) == before


@pytest.mark.parametrize(
    "args",
    [
        ["add-serializer", "blog", "Nope"],
        ["add-viewset", "nope", "Post"],
        ["add-task", "blog", "Bad Name"],
    ],
)
def test_dry_run_of_a_failing_command_exits_1_without_a_plan(
    project: Path, args: list[str]
) -> None:
    output = _run(*args, "--path", str(project), "--dry-run", expect=1)

    assert "Dry run" not in output


def test_dry_run_reports_a_failing_later_step_like_a_real_run(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing(*_args: object, **_kwargs: object) -> None:
        raise ValueError("no viewsets")

    monkeypatch.setattr("django_octave.actions.add_frontend.generate_crud_all", failing)
    before = _tree(project)

    output = _run(
        "add-frontend", "--no-register", "--crud", "--force", "--path", str(project),
        "--dry-run", expect=1,
    )  # fmt: skip

    assert "CRUD generation failed: no viewsets" in _flat(output)
    assert _tree(project) == before


def test_dry_run_of_new_into_an_existing_directory_needs_force_like_a_real_run(
    tmp_path: Path,
) -> None:
    base = ["new", "demo", "-d", "sqlite", "--no-docker", "--no-multitenancy",
            "--no-frontend", "--path", str(tmp_path)]  # fmt: skip
    _run(*base)
    before = _tree(tmp_path / "demo")

    refused = _run(*base, "--dry-run", expect=1)
    forced = _run(*base, "--force", "--dry-run")

    assert "already exists" in _flat(refused) or "not empty" in _flat(refused)
    assert "Overwrote" in _flat(forced)
    assert _tree(tmp_path / "demo") == before


def test_dry_run_lists_files_that_would_be_rewritten_without_changing(
    project: Path,
) -> None:
    args = ["add-celery", "--force", "--path", str(project)]
    _run(*args)

    output = _flat(_run(*args, "--dry-run"))

    assert "Would rewrite without changing (" in output
    assert "• config/celery.py" in output
    assert "Would create" not in output
    assert "Would modify" not in output
