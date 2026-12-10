#!/usr/bin/env python3
"""Start this project for local development: the API and, if there is one, the frontend.

    uv run python scripts/dev.py

On the first run it also does the setup that is missing: it copies .env.example to .env,
starts the Compose database when nothing answers on its local port, applies migrations
and installs the frontend packages. It never creates a superuser, generates migrations or
edits source files. Unix only; standard library only.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import tomllib
import urllib.parse
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PORT = 8000
DEFAULT_FRONTEND_PORT = 5173
STOP_TIMEOUT = 5.0
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")
DB_PORTS = {"postgres": 5432, "postgresql": 5432, "mysql": 3306}


@dataclass(frozen=True)
class Step:
    """One setup action: run ``argv``, or copy ``copy`` (source, destination)."""

    name: str
    argv: Sequence[str] | None = None
    cwd: Path = ROOT
    copy: tuple[Path, Path] | None = None
    hint: str = ""  # printed when the step fails


@dataclass(frozen=True)
class Server:
    label: str
    argv: Sequence[str]
    cwd: Path
    env: Mapping[str, str]
    url: str


@dataclass
class Plan:
    steps: list[Step] = field(default_factory=list)
    servers: list[Server] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Start the API and the frontend for local development."
    )
    only = parser.add_mutually_exclusive_group()
    only.add_argument("--backend-only", action="store_true", help="start only the API")
    only.add_argument(
        "--frontend-only", action="store_true", help="start only the frontend"
    )
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="API port")
    parser.add_argument(
        "--frontend-port", type=int, default=DEFAULT_FRONTEND_PORT, help="frontend port"
    )
    parser.add_argument(
        "--no-setup",
        action="store_true",
        help="skip .env, migrations and package installation",
    )
    parser.add_argument(
        "--require-frontend",
        action="store_true",
        help="fail when the frontend cannot start (for example pnpm is missing)",
    )
    return parser.parse_args(argv)


def port_is_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        # Like the servers themselves: a port in TIME_WAIT after a restart is still free.
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def port_answers(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=1):
            return True
    except OSError:
        return False


def read_env_value(path: Path, key: str) -> str | None:
    """The value of ``key`` in a dotenv file, or None. Values are never printed."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in lines:
        name, sep, value = line.partition("=")
        if sep and name.strip() == key:
            return value.strip()
    return None


def read_features(root: Path) -> dict[str, bool]:
    """``multitenancy`` and ``celery`` from .octave.toml; False when unreadable."""
    try:
        data = tomllib.loads((root / ".octave.toml").read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):  # fmt: skip
        return {"multitenancy": False, "celery": False}
    return {
        "multitenancy": bool(data.get("project", {}).get("multitenancy", False)),
        "celery": bool(data.get("features", {}).get("celery", False)),
    }


def package_manager(frontend: Path) -> str:
    if (frontend / "package-lock.json").is_file() and not (
        frontend / "pnpm-lock.yaml"
    ).is_file():
        return "npm"
    return "pnpm"


def compose_has_db(root: Path) -> bool:
    try:
        text = (root / "docker-compose.yml").read_text(encoding="utf-8")
    except OSError:
        return False
    return re.search(r"^  db:[ \t]*(#.*)?$", text, re.MULTILINE) is not None


def database_address(url: str) -> tuple[str, int] | None:
    """Host and port of a server database URL, or None. The URL is never printed."""
    try:
        parts = urllib.parse.urlsplit(url.strip().strip("\"'"))
        port = parts.port or DB_PORTS.get(parts.scheme)
    except ValueError:
        return None
    if not parts.hostname or port is None:
        return None
    return parts.hostname, port


def plan_database(
    result: Plan,
    root: Path,
    url: str | None,
    *,
    which: Callable[[str], str | None],
    db_answers: Callable[[str, int], bool],
) -> None:
    """Add the step that starts the ``db`` service, when this machine needs it."""
    address = database_address(url or "")
    if address is None or not compose_has_db(root):
        return
    host, port = address
    if host == "db":
        result.problems.append(
            "DATABASE_URL points at the host 'db', which only resolves inside Compose. "
            "Set the host to localhost in .env; docker-compose.yml gives the containers "
            "their own URL."
        )
        return
    if host not in LOCAL_HOSTS or db_answers(host, port):
        return
    hint = "Start Docker, or run your own database on the port in DATABASE_URL."
    if which("docker") is None:
        result.problems.append(
            f"No database answers on port {port} and docker was not found. {hint}"
        )
        return
    result.steps.append(
        Step(
            "start the db service",
            ["docker", "compose", "up", "-d", "--wait", "db"],
            root,
            hint=hint,
        )
    )
    result.notes.append(
        "The db container keeps running after this script; "
        "`docker compose stop db` stops it."
    )


def plan(
    root: Path,
    options: argparse.Namespace,
    *,
    which: Callable[[str], str | None] = shutil.which,
    port_free: Callable[[int], bool] = port_is_free,
    db_answers: Callable[[str, int], bool] = port_answers,
    python: str = sys.executable,
) -> Plan:
    """Decide what to set up and which servers to run. Reads files; starts nothing."""
    result = Plan()
    frontend = root / "frontend"
    has_frontend = (frontend / "package.json").is_file()
    want_backend = not options.frontend_only
    want_frontend = not options.backend_only

    if options.frontend_only and not has_frontend:
        result.problems.append("This project has no frontend/ to start.")
    want_frontend = want_frontend and has_frontend

    features = read_features(root)
    env_file, example = root / ".env", root / ".env.example"

    if want_frontend:
        manager = package_manager(frontend)
        missing = [tool for tool in (manager, "node") if which(tool) is None]
        if missing:
            message = (
                f"{' and '.join(missing)} not found, so the frontend cannot start. "
                "Install Node.js (https://nodejs.org) and pnpm (`npm install -g pnpm`)."
            )
            if options.require_frontend:
                result.problems.append(message)
            else:
                result.notes.append(f"{message} Starting the API only.")
            want_frontend = False
    if not want_backend and not want_frontend and not result.problems:
        result.problems.append("There is nothing to start.")

    if not options.no_setup:
        if want_backend and not env_file.is_file() and example.is_file():
            result.steps.append(
                Step("create .env from .env.example", copy=(example, env_file))
            )
            result.notes.append(
                "Creating .env from .env.example. The local settings accept its values; "
                "production settings reject the placeholder DJANGO_SECRET_KEY."
            )
        if want_backend:
            url = (
                os.environ.get("DATABASE_URL")
                or read_env_value(env_file, "DATABASE_URL")
                or read_env_value(example, "DATABASE_URL")
            )
            plan_database(result, root, url, which=which, db_answers=db_answers)
            result.steps.append(
                Step("apply migrations", [python, "manage.py", "migrate", "--noinput"])
            )
            result.notes.append(
                "To create an admin account: uv run python manage.py createsuperuser"
            )
        if want_frontend and not (frontend / "node_modules").is_dir():
            result.steps.append(
                Step(
                    f"install frontend packages ({manager})",
                    [manager, "install"],
                    frontend,
                )
            )

    for label, wanted, port in (
        ("API", want_backend, options.port),
        ("frontend", want_frontend, options.frontend_port),
    ):
        if wanted and not port_free(port):
            result.problems.append(f"Port {port} ({label}) is already in use.")
    if options.port == options.frontend_port and want_backend and want_frontend:
        result.problems.append("--port and --frontend-port must differ.")

    if want_backend:
        env = {"PYTHONUNBUFFERED": "1"}
        if options.frontend_port != DEFAULT_FRONTEND_PORT:
            origins = (
                os.environ.get("CORS_ALLOWED_ORIGINS")
                or read_env_value(env_file, "CORS_ALLOWED_ORIGINS")
                or read_env_value(example, "CORS_ALLOWED_ORIGINS")
                or ""
            )
            extra = (
                f"http://localhost:{options.frontend_port},"
                f"http://127.0.0.1:{options.frontend_port}"
            )
            env["CORS_ALLOWED_ORIGINS"] = f"{origins},{extra}" if origins else extra
        result.servers.append(
            Server(
                "api",
                [python, "manage.py", "runserver", f"127.0.0.1:{options.port}"],
                root,
                env,
                f"http://127.0.0.1:{options.port}/api/schema/swagger-ui/",
            )
        )
    if want_frontend:
        env = {"PYTHONUNBUFFERED": "1"}
        if options.port != DEFAULT_PORT:
            env["VITE_API_BASE_URL"] = f"http://localhost:{options.port}"
        runner = ["pnpm", "exec"] if manager == "pnpm" else ["npx"]
        result.servers.append(
            Server(
                "web",
                [*runner, "vite", "--port", str(options.frontend_port), "--strictPort"],
                frontend,
                env,
                f"http://localhost:{options.frontend_port}/",
            )
        )

    if want_backend and features["celery"]:
        result.notes.append(
            "Celery is enabled: start a worker and Beat in other terminals "
            "(see the README)."
        )
    if want_backend and features["multitenancy"]:
        result.notes.append(
            "Multitenancy is enabled: API calls need the X-Tenant-ID header."
        )
    return result


def run_setup(steps: Sequence[Step]) -> int:
    """Run the steps in order. Returns 0, or the exit code of the first that failed."""
    for step in steps:
        print(f"==> {step.name}", flush=True)
        if step.copy is not None:
            shutil.copyfile(*step.copy)
            continue
        assert step.argv is not None
        code = subprocess.run(step.argv, cwd=step.cwd, check=False).returncode  # noqa: S603
        if code != 0:
            print(
                f"Setup step failed ({step.name}): exit code {code}.", file=sys.stderr
            )
            if step.hint:
                print(step.hint, file=sys.stderr)
            return code or 1
    return 0


def _pump(label: str, stream, lock: threading.Lock) -> None:
    for line in stream:
        with lock:
            print(f"{label:>3} │ {line.rstrip()}", flush=True)


def _stop(process: subprocess.Popen[str]) -> None:
    if process.poll() is not None:
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    deadline = time.monotonic() + STOP_TIMEOUT
    while process.poll() is None and time.monotonic() < deadline:
        time.sleep(0.05)
    if process.poll() is None:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait()


def run_servers(servers: Sequence[Server]) -> int:
    """Start the servers, show their output, stop them all together. Returns the exit code."""
    lock = threading.Lock()
    running: list[tuple[Server, subprocess.Popen[str]]] = []

    def on_terminate(signum: int, frame: object) -> None:
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, on_terminate)
    try:
        for server in servers:
            process = subprocess.Popen(  # noqa: S603
                server.argv,
                cwd=server.cwd,
                env={**os.environ, **server.env},
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                start_new_session=True,
            )
            running.append((server, process))
            threading.Thread(
                target=_pump, args=(server.label, process.stdout, lock), daemon=True
            ).start()
            print(f"{server.label:>3} │ starting: {server.url}", flush=True)
        while True:
            for server, process in running:
                code = process.poll()
                if code is not None:
                    print(
                        f"{server.label} exited with code {code}; stopping the rest.",
                        file=sys.stderr,
                    )
                    return 1
            time.sleep(0.2)
    except KeyboardInterrupt:
        print("\nStopping…", flush=True)
        return 0
    finally:
        for _, process in running:
            _stop(process)


def main(argv: Sequence[str] | None = None) -> int:
    options = parse_args(argv)
    result = plan(ROOT, options)
    for note in result.notes:
        print(f"Note: {note}")
    if result.problems:
        for problem in result.problems:
            print(f"Error: {problem}", file=sys.stderr)
        return 2
    code = run_setup(result.steps)
    if code != 0:
        return code
    return run_servers(result.servers)


if __name__ == "__main__":
    sys.exit(main())
