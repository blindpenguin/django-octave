"""Tests for ProjectContext derivation."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from django_octave.cli import app
from django_octave.options import DatabaseChoice
from django_octave.prompts.new_project import NewProjectOptions
from django_octave.rendering import versions
from django_octave.rendering.context import ProjectContext, normalize_slug


def _new_project(parent: Path, database: DatabaseChoice) -> Path:
    result = CliRunner().invoke(
        app,
        ["new", "demo", "-d", database.value, "--docker", "--no-multitenancy",
         "--no-frontend", "--path", str(parent)],
    )  # fmt: skip
    assert result.exit_code == 0, result.output
    return parent / "demo"


def test_normalize_slug() -> None:
    assert normalize_slug("My API") == "my_api"
    assert normalize_slug("Hello-World") == "hello_world"
    with pytest.raises(ValueError):
        normalize_slug("***")


def test_context_sqlite_no_docker() -> None:
    options = NewProjectOptions(
        name="Demo",
        path=Path("/tmp"),
        database=DatabaseChoice.SQLITE,
        docker=False,
        multitenancy=False,
        frontend=False,
        register=False,
        crud=False,
        force=False,
    )
    ctx = ProjectContext.from_options(options)
    assert ctx.project_slug == "demo"
    assert ctx.include_db_service is False
    assert versions.PSYCOPG not in ctx.packages
    assert "sqlite" in ctx.db_url_example


def test_context_postgres_docker() -> None:
    options = NewProjectOptions(
        name="Demo",
        path=Path("/tmp"),
        database=DatabaseChoice.POSTGRES,
        docker=True,
        multitenancy=True,
        frontend=False,
        register=False,
        crud=False,
        force=False,
    )
    ctx = ProjectContext.from_options(options)
    assert ctx.include_db_service is True
    assert versions.PSYCOPG in ctx.packages
    assert ctx.use_multitenancy is True


@pytest.mark.parametrize(
    ("database", "url"),
    [
        (DatabaseChoice.POSTGRES, "postgres://postgres:postgres@db:5432/demo"),
        (DatabaseChoice.MARIADB, "mysql://root:root@db:3306/demo"),
    ],
)
def test_compose_points_web_at_the_db_service(
    tmp_path: Path, database: DatabaseChoice, url: str
) -> None:
    root = _new_project(tmp_path, database)

    compose = (root / "docker-compose.yml").read_text(encoding="utf-8")
    web, db = compose.split("\n  db:\n")

    assert f"      DATABASE_URL: {url}\n" in web
    assert "      db:\n        condition: service_healthy\n" in web
    assert "    healthcheck:\n" in db
    env_example = (root / ".env.example").read_text(encoding="utf-8")
    assert url.replace("@db:", "@localhost:") in env_example
    prod = (root / "docker-compose.prod.yml").read_text(encoding="utf-8")
    assert "DATABASE_URL" not in prod


def test_compose_for_sqlite_has_no_database_override(tmp_path: Path) -> None:
    root = _new_project(tmp_path, DatabaseChoice.SQLITE)

    compose = (root / "docker-compose.yml").read_text(encoding="utf-8")

    assert "DATABASE_URL" not in compose
    assert "healthcheck" not in compose
    assert "depends_on" not in compose
