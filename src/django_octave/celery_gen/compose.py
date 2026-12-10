"""Inject Redis / Celery worker / Beat services into docker-compose.yml."""

from __future__ import annotations

import json
from pathlib import Path

from django_octave.errors import OctaveError
from django_octave.project.compose import (
    compose_db_has_healthcheck,
    compose_has_db,
    container_database_url,
)

COMPOSE_MARKER_BEGIN = "# --- django-octave celery begin ---"
COMPOSE_MARKER_END = "# --- django-octave celery end ---"


class ComposeInjectError(OctaveError, ValueError):
    """Raised when compose injection cannot complete safely."""


def build_compose_services(
    *,
    has_db: bool,
    has_web: bool,
    db_healthcheck: bool = False,
    database_url: str | None = None,
) -> str:
    """Return indented YAML service block (under ``services:``).

    ``database_url`` is set for the worker and Beat when there is a ``db`` service.
    ``db_healthcheck`` makes the worker wait for a healthy ``db``; Compose refuses that
    condition for a service without a health check.
    """
    depends_worker: list[str] = ["redis"]
    if has_web:
        depends_worker.append("web")
    if has_db:
        depends_worker.append("db")
    wait_for_db = has_db and db_healthcheck
    if wait_for_db:
        # The mapping form: every dependency needs a condition.
        worker_deps = "\n".join(
            f"      {name}:\n        condition: "
            + ("service_healthy" if name == "db" else "service_started")
            for name in depends_worker
        )
    else:
        worker_deps = "\n".join(f"      - {d}" for d in depends_worker)
    environment = """      REDIS_URL: redis://redis:6379/0
      CELERY_BROKER_URL: redis://redis:6379/0
      CELERY_RESULT_BACKEND: redis://redis:6379/0"""
    if has_db and database_url:
        # Quoted, with "$" doubled so Compose does not interpolate a password.
        quoted = json.dumps(database_url.replace("$", "$$"))
        environment += f"\n      DATABASE_URL: {quoted}"
    if wait_for_db:
        beat_deps = """      redis:
        condition: service_started
      worker:
        condition: service_started
      db:
        condition: service_healthy"""
    else:
        beat_deps = "      - redis\n      - worker"
    return f"""{COMPOSE_MARKER_BEGIN}
  redis:
    image: redis:7-alpine
    ports:
      - "127.0.0.1:6379:6379"

  worker:
    build:
      context: .
      target: dev
    command: uv run celery -A config worker -l INFO
    env_file:
      - .env
    volumes:
      - .:/app
    depends_on:
{worker_deps}
    environment:
{environment}

  beat:
    build:
      context: .
      target: dev
    command: uv run celery -A config beat -l INFO
    env_file:
      - .env
    volumes:
      - .:/app
    depends_on:
{beat_deps}
    environment:
{environment}
{COMPOSE_MARKER_END}
"""


def _services_body_bounds(text: str) -> tuple[int, int]:
    """Return (start, end) indices of content under top-level ``services:``.

    End is the start of the next top-level key (e.g. ``volumes:``) or EOF.
    """
    lines = text.splitlines(keepends=True)
    start_idx: int | None = None
    for i, line in enumerate(lines):
        if line.rstrip() == "services:" or line.startswith("services:"):
            start_idx = i + 1
            break
    if start_idx is None:
        raise ComposeInjectError("No top-level 'services:' key found in compose file")

    end_idx = len(lines)
    for i in range(start_idx, len(lines)):
        line = lines[i]
        if (
            line.strip()
            and not line.startswith((" ", "\t"))
            and not line.startswith("#")
        ):
            # next top-level key
            end_idx = i
            break
    start = sum(len(lines[i]) for i in range(start_idx))
    # recalculate properly
    start = sum(len(x) for x in lines[:start_idx])
    end = sum(len(x) for x in lines[:end_idx])
    return start, end


def inject_compose_services(compose_path: Path, *, force: bool = False) -> bool:
    """Inject celery services into ``compose_path``.

    Returns True if the file was modified.
    """
    if not compose_path.is_file():
        return False

    text = compose_path.read_text(encoding="utf-8")
    has_web = "  web:" in text

    block = build_compose_services(
        has_db=compose_has_db(text),
        has_web=has_web,
        db_healthcheck=compose_db_has_healthcheck(text),
        database_url=container_database_url(compose_path.parent / ".env.example"),
    )
    if not block.endswith("\n"):
        block += "\n"

    if COMPOSE_MARKER_BEGIN in text:
        if not force:
            return False
        start = text.index(COMPOSE_MARKER_BEGIN)
        end = text.index(COMPOSE_MARKER_END) + len(COMPOSE_MARKER_END)
        if end < len(text) and text[end] == "\n":
            end += 1
        text = text[:start] + block + text[end:]
        compose_path.write_text(text, encoding="utf-8")
        return True

    # Refuse if redis/worker/beat already present without markers
    if ("  redis:" in text or "  worker:" in text or "  beat:" in text) and not force:
        raise ComposeInjectError(
            f"{compose_path}: redis/worker/beat already present without "
            "django-octave markers. Use --force to replace via markers."
        )

    # Insert before next top-level key after services, or at end of services body
    try:
        body_start, body_end = _services_body_bounds(text)
    except ComposeInjectError:
        raise

    # Insert at end of services body (before volumes etc.)
    insert_at = body_end
    # ensure newline before block
    prefix = ""
    if insert_at > 0 and text[insert_at - 1] != "\n":
        prefix = "\n"
    elif insert_at > 0 and text[insert_at - 1] == "\n":
        # add blank line separation if previous line isn't blank
        pass
    if insert_at < len(text) and not text[insert_at:].startswith("\n") and prefix == "":
        # keep existing
        pass
    text = text[:insert_at] + prefix + "\n" + block + text[insert_at:]
    compose_path.write_text(text, encoding="utf-8")
    return True
