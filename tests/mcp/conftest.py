"""Fixtures for the MCP tool-layer tests: an allowed root holding a generated project."""

from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path

import pytest
from typer.testing import CliRunner

from django_octave.cli import app
from django_octave.mcp.config import McpConfig


@pytest.fixture(scope="session")
def project_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A generated project with an app (``blog``) and a ``Post`` model, built once."""
    runner = CliRunner()
    parent = tmp_path_factory.mktemp("mcp-template")
    for args in (
        ["new", "proj", "-d", "sqlite", "--no-docker", "--no-multitenancy",
         "--no-frontend", "--path", str(parent)],
        ["add", "blog", "--path", str(parent / "proj")],
        ["add-model", "blog", "Post", "--fields", "title:char:max=200,body:text",
         "--path", str(parent / "proj")],
    ):  # fmt: skip
        result = runner.invoke(app, args)
        assert result.exit_code == 0, result.output
    return parent / "proj"


@pytest.fixture
def root(project_template: Path, tmp_path: Path) -> Path:
    """The allowed root: a directory that contains the project as ``proj``."""
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    shutil.copytree(project_template, allowed / "proj")
    return allowed


@pytest.fixture
def config(root: Path) -> McpConfig:
    return McpConfig.resolve(root)


@pytest.fixture
def tree() -> Callable[[Path], dict[str, bytes]]:
    from django_octave.rollback import snapshot_tree

    def _tree(directory: Path) -> dict[str, bytes]:
        return {
            p.relative_to(directory).as_posix(): s.data
            for p, s in snapshot_tree(directory).items()
        }

    return _tree
