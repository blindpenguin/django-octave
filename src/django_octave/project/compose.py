"""What a project's development Compose file says about its database."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

COMPOSE_FILE = "docker-compose.yml"
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})

_DB_SERVICE = re.compile(
    r"^  db:[ \t]*(?:#.*)?$(?P<body>(?:\n(?:    .*|[ \t]*(?:#.*)?$))*)", re.MULTILINE
)
_HEALTHCHECK = re.compile(r"^    healthcheck:", re.MULTILINE)


def compose_has_db(text: str) -> bool:
    return _DB_SERVICE.search(text) is not None


def compose_db_has_healthcheck(text: str) -> bool:
    match = _DB_SERVICE.search(text)
    return match is not None and _HEALTHCHECK.search(match["body"]) is not None


def has_db_service(root: Path) -> bool:
    """Whether ``root`` has a development Compose file with a ``db`` service."""
    try:
        text = (root / COMPOSE_FILE).read_text(encoding="utf-8")
    except OSError:
        return False
    return compose_has_db(text)


def database_start_steps(root: Path) -> tuple[str, ...]:
    """The next step that must come before ``migrate``, if the project needs one."""
    return ("docker compose up -d db",) if has_db_service(root) else ()


def container_database_url(env_file: Path) -> str | None:
    """``DATABASE_URL`` of ``env_file`` as a container reaches it (host ``db``).

    None when there is no value, or it names a host that is neither local nor ``db``:
    that database is somewhere else, and the containers should keep reading ``.env``.
    """
    try:
        lines = env_file.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in lines:
        name, sep, value = line.partition("=")
        if not sep or name.strip() != "DATABASE_URL":
            continue
        parts = urlsplit(value.strip().strip("\"'"))
        if parts.hostname not in LOCAL_HOSTS | {"db"}:
            return None
        credentials, at, host_port = parts.netloc.rpartition("@")
        port = re.search(r":\d+$", host_port)
        netloc = f"{credentials}{at}db{port[0] if port else ''}"
        return urlunsplit(parts._replace(netloc=netloc))
    return None
