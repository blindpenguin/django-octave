"""Fixtures for the action-layer tests: one generated project, copied per test."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from django_octave.cli import app


@pytest.fixture(scope="session")
def project_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A generated project with one app (``blog``), built once per test session."""
    runner = CliRunner()
    parent = tmp_path_factory.mktemp("action-template")
    new = runner.invoke(
        app,
        ["new", "proj", "-d", "sqlite", "--no-docker", "--no-multitenancy",
         "--no-frontend", "--path", str(parent)],
    )  # fmt: skip
    assert new.exit_code == 0, new.output
    root = parent / "proj"
    added = runner.invoke(app, ["add", "blog", "--path", str(root)])
    assert added.exit_code == 0, added.output
    return root


@pytest.fixture
def make_project(project_template: Path, tmp_path: Path):
    """Factory: a fresh copy of the template project (mtimes kept), one per call."""
    count = 0

    def _make() -> Path:
        nonlocal count
        count += 1
        target = tmp_path / f"copy{count}" / "proj"
        shutil.copytree(project_template, target)
        return target

    return _make


@pytest.fixture
def project(make_project) -> Path:
    return make_project()


@pytest.fixture
def project_with_post(project: Path) -> Path:
    """The ``blog`` project with a ``Post`` model (and the stubs ``add-model`` writes)."""
    from django_octave.actions.add_model import ACTION, AddModelArgs
    from django_octave.actions.runner import run_action

    run_action(
        ACTION,
        AddModelArgs(
            app="blog",
            model="Post",
            fields=["title:char:max=200", "body:text", "created:datetime"],
            path=project,
        ),
    )
    return project
