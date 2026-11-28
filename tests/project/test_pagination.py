"""New projects page every list endpoint with a bounded page size."""

from __future__ import annotations

import ast
from pathlib import Path

from typer.testing import CliRunner

from django_octave.cli import app

runner = CliRunner()


def _new(tmp_path: Path) -> Path:
    result = runner.invoke(
        app,
        ["new", "proj", "-d", "sqlite", "--no-docker", "--no-multitenancy"]
        + ["--no-frontend", "--path", str(tmp_path)],
    )
    assert result.exit_code == 0, result.output
    return tmp_path / "proj"


def test_a_new_project_enables_the_standard_pagination(tmp_path: Path) -> None:
    root = _new(tmp_path)

    settings = (root / "config" / "settings" / "base.py").read_text(encoding="utf-8")
    assert (
        '"DEFAULT_PAGINATION_CLASS": "apps.core.pagination.StandardPagination"'
        in settings
    )


def test_the_pagination_class_bounds_the_page_size(tmp_path: Path) -> None:
    root = _new(tmp_path)
    source = (root / "apps" / "core" / "pagination.py").read_text(encoding="utf-8")

    tree = ast.parse(source)
    (cls,) = [n for n in tree.body if isinstance(n, ast.ClassDef)]
    values = {
        target.id: ast.literal_eval(node.value)
        for node in cls.body
        if isinstance(node, ast.Assign)
        for target in node.targets
        if isinstance(target, ast.Name)
    }
    assert cls.name == "StandardPagination"
    assert values == {
        "page_size": 25,
        "page_size_query_param": "page_size",
        "max_page_size": 100,
    }
