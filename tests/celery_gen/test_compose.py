"""Unit tests for compose service injection."""

from __future__ import annotations

from pathlib import Path

import pytest

from django_octave.celery_gen.compose import (
    COMPOSE_MARKER_BEGIN,
    COMPOSE_MARKER_END,
    ComposeInjectError,
    build_compose_services,
    inject_compose_services,
)

SAMPLE = """services:
  web:
    build: .
    ports:
      - "8000:8000"

  db:
    image: postgres:16-alpine

volumes:
  pgdata:
"""


def test_build_compose_services_deps() -> None:
    block = build_compose_services(has_db=True, has_web=True)
    assert "redis:" in block
    assert "worker:" in block
    assert "beat:" in block
    assert "- redis" in block
    assert "- web" in block
    assert "- db" in block


def test_build_compose_services_binds_redis_to_localhost() -> None:
    block = build_compose_services(has_db=False, has_web=True)

    assert '"127.0.0.1:6379:6379"' in block
    assert '- "6379:6379"' not in block


def test_inject_compose_insert_and_force(tmp_path: Path) -> None:
    path = tmp_path / "docker-compose.yml"
    path.write_text(SAMPLE, encoding="utf-8")
    assert inject_compose_services(path) is True
    text = path.read_text(encoding="utf-8")
    assert COMPOSE_MARKER_BEGIN in text
    assert "\nvolumes:" in text
    # celery block ends before top-level volumes
    assert text.index(COMPOSE_MARKER_END) < text.index("\nvolumes:")

    assert inject_compose_services(path) is False  # no force, markers present
    assert inject_compose_services(path, force=True) is True


def test_inject_refuses_unmarked_services(tmp_path: Path) -> None:
    path = tmp_path / "docker-compose.yml"
    path.write_text(
        "services:\n  web:\n    build: .\n  redis:\n    image: redis\n",
        encoding="utf-8",
    )
    with pytest.raises(ComposeInjectError):
        inject_compose_services(path)


def test_inject_missing_file(tmp_path: Path) -> None:
    assert inject_compose_services(tmp_path / "missing.yml") is False


def test_celery_services_build_the_dev_target() -> None:
    block = build_compose_services(has_db=True, has_web=True)

    assert (
        block.count("build:\n      context: .\n      target: dev\n") == 2
    )  # worker + beat
    assert "build: ." not in block


HEALTHY = SAMPLE.replace(
    "    image: postgres:16-alpine\n",
    "    image: postgres:16-alpine\n    healthcheck:\n      test: ['CMD', 'true']\n",
)
LOCAL_URL = "DATABASE_URL=postgres://postgres:pa$word@localhost:5432/demo\n"


def _inject(tmp_path: Path, compose: str, env: str | None) -> str:
    path = tmp_path / "docker-compose.yml"
    path.write_text(compose, encoding="utf-8")
    if env is not None:
        (tmp_path / ".env.example").write_text(env, encoding="utf-8")
    inject_compose_services(path)
    return path.read_text(encoding="utf-8")


def test_worker_and_beat_get_the_url_of_the_db_service(tmp_path: Path) -> None:
    text = _inject(tmp_path, HEALTHY, LOCAL_URL)

    url = 'DATABASE_URL: "postgres://postgres:pa$$word@db:5432/demo"\n'
    assert text.count(url) == 2


def test_worker_and_beat_wait_for_a_db_with_a_health_check(tmp_path: Path) -> None:
    text = _inject(tmp_path, HEALTHY, LOCAL_URL)

    assert text.count("      db:\n        condition: service_healthy\n") == 2
    assert "- db" not in text


def test_a_db_without_a_health_check_is_not_waited_for(tmp_path: Path) -> None:
    text = _inject(tmp_path, SAMPLE, LOCAL_URL)

    assert "service_healthy" not in text
    assert "- db\n" in text


@pytest.mark.parametrize(
    "env",
    [None, "DEBUG=1\n", "DATABASE_URL=postgres://u:p@db.example.com:5432/demo\n"],
)
def test_without_a_local_url_nothing_is_overridden(
    tmp_path: Path, env: str | None
) -> None:
    text = _inject(tmp_path, HEALTHY, env)

    assert "DATABASE_URL" not in text


def test_a_project_without_db_gets_no_database_url(tmp_path: Path) -> None:
    text = _inject(tmp_path, "services:\n  web:\n    build: .\n", LOCAL_URL)

    assert "DATABASE_URL" not in text
    assert "- db" not in text


def test_forced_reinjection_keeps_one_url_per_service(tmp_path: Path) -> None:
    first = _inject(tmp_path, HEALTHY, LOCAL_URL)

    inject_compose_services(tmp_path / "docker-compose.yml", force=True)

    assert (tmp_path / "docker-compose.yml").read_text(encoding="utf-8") == first
