"""Generated projects for the doctor tests: built once, copied for each test."""

from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path

import pytest
from typer.testing import CliRunner

from django_octave.cli import app

_runner = CliRunner()


def cli(*args: str) -> None:
    result = _runner.invoke(app, list(args))
    assert result.exit_code == 0, result.output


def _generate(parent: Path, *, multitenancy: bool, frontend: bool) -> Path:
    cli(
        "new", "demo", "-d", "sqlite", "--no-docker",
        "--multitenancy" if multitenancy else "--no-multitenancy",
        "--frontend" if frontend else "--no-frontend",
        *(("--no-register", "--no-crud") if frontend else ()),
        "--path", str(parent),
    )  # fmt: skip
    root = parent / "demo"
    cli("add", "blog", "--path", str(root))
    cli(
        "add-model",
        "blog",
        "Post",
        "--fields",
        "title:char:max=200",
        "--path",
        str(root),
    )
    return root


@pytest.fixture(scope="session")
def _templates(
    tmp_path_factory: pytest.TempPathFactory,
) -> dict[tuple[bool, bool], Path]:
    base = tmp_path_factory.mktemp("doctor-templates")
    return {
        (mt, fe): _generate(base / f"{int(mt)}{int(fe)}", multitenancy=mt, frontend=fe)
        for mt in (False, True)
        for fe in (False, True)
    }


@pytest.fixture
def make_project(
    _templates: dict[tuple[bool, bool], Path], tmp_path: Path
) -> Callable[..., Path]:
    """``make_project(multitenancy=False, frontend=False)``: a fresh copy to change."""
    count = 0

    def make(*, multitenancy: bool = False, frontend: bool = False) -> Path:
        nonlocal count
        count += 1
        target = tmp_path / f"project{count}"
        shutil.copytree(_templates[(multitenancy, frontend)], target)
        return target

    return make


@pytest.fixture
def project(make_project: Callable[..., Path]) -> Path:
    return make_project()


@pytest.fixture(name="cli")
def cli_fixture() -> Callable[..., None]:
    """Run a django-octave command and fail the test when it fails."""
    return cli
