"""Build the generated production image for real (opt in with ``OCTAVE_E2E_DOCKER=1``).

Needs a running Docker daemon and network access (base images, PyPI). Skips cleanly
when either the flag or the daemon is missing. Every image and container it creates
is removed afterwards.
"""

from __future__ import annotations

import json
import os
import secrets
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import pytest

from .helpers import cli, run


def _docker_available() -> bool:
    if shutil.which("docker") is None:
        return False
    return (
        subprocess.run(["docker", "info"], capture_output=True, check=False).returncode
        == 0
    )  # noqa: S607


pytestmark = [
    pytest.mark.e2e,
    pytest.mark.skipif(
        os.environ.get("OCTAVE_E2E_DOCKER") != "1",
        reason="set OCTAVE_E2E_DOCKER=1 to run (builds Docker images)",
    ),
    pytest.mark.skipif(not _docker_available(), reason="Docker daemon not available"),
]

DATABASES = ["sqlite", "postgres", "mariadb"]
TAG_PREFIX = "octave-e2e"


def _docker(
    *args: str, cwd: Path | None = None, timeout: int = 900
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        ["docker", *args],  # noqa: S607
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
    )


def _sh(image: str, command: str) -> subprocess.CompletedProcess[str]:
    return _docker("run", "--rm", "--entrypoint", "sh", image, "-c", command)


@pytest.fixture(scope="module")
def built(
    tmp_path_factory: pytest.TempPathFactory,
) -> Iterator[dict[str, tuple[Path, str]]]:
    """Generate one Docker-enabled project per database and build its default image."""
    images: dict[str, tuple[Path, str]] = {}
    try:
        for database in DATABASES:
            parent = tmp_path_factory.mktemp(f"octave-docker-{database}")
            cli(
                "new", "demo", "-d", database, "--docker", "--no-multitenancy",
                "--no-frontend", "--path", str(parent),
            )  # fmt: skip
            root = parent / "demo"
            tag = f"{TAG_PREFIX}-{database}-{secrets.token_hex(4)}"
            done = _docker("build", "-q", "-t", tag, ".", cwd=root)
            assert done.returncode == 0, done.stdout + done.stderr
            images[database] = (root, tag)
        yield images
    finally:
        for _, tag in images.values():
            _docker("rmi", "-f", tag)


@pytest.mark.parametrize("database", DATABASES)
def test_image_runs_as_non_root_without_compilers_curl_or_uv(
    built: dict[str, tuple[Path, str]], database: str
) -> None:
    _, tag = built[database]

    assert _docker("run", "--rm", tag, "whoami").stdout.strip() == "app"
    for binary in ("curl", "gcc", "cc", "uv"):
        found = _sh(tag, f"command -v {binary} || echo absent").stdout.strip()
        assert found == "absent", f"{binary} present in the production image: {found}"


@pytest.mark.parametrize("database", DATABASES)
def test_image_has_no_dev_dependencies_and_no_secret_in_its_environment(
    built: dict[str, tuple[Path, str]], database: str
) -> None:
    _, tag = built[database]

    assert (
        "No module named 'pytest'" in _sh(tag, "python -c 'import pytest' 2>&1").stdout
    )
    env = _docker(
        "image", "inspect", tag, "--format", "{{range .Config.Env}}{{println .}}{{end}}"
    )
    assert "DJANGO_SECRET_KEY" not in env.stdout
    assert "DATABASE_URL" not in env.stdout
    cmd = _docker("image", "inspect", tag, "--format", "{{json .Config.Cmd}}").stdout
    assert cmd.startswith('["gunicorn"')  # started from the venv, not `uv run`


@pytest.mark.parametrize(
    ("database", "module"), [("postgres", "psycopg"), ("mariadb", "MySQLdb")]
)
def test_image_contains_a_working_database_driver(
    built: dict[str, tuple[Path, str]], database: str, module: str
) -> None:
    _, tag = built[database]

    done = _sh(tag, f"python -c 'import {module}'")

    assert done.returncode == 0, done.stderr


def _get(url: str, host: str | None = None) -> tuple[int, str]:
    request = urllib.request.Request(url, headers={"X-Forwarded-Proto": "https"})  # noqa: S310
    if host:
        request.add_header("Host", host)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
            return response.status, response.read().decode()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode()


def test_container_serves_admin_with_collected_static_files(
    built: dict[str, tuple[Path, str]],
) -> None:
    _, tag = built["sqlite"]
    name = f"{TAG_PREFIX}-run-{secrets.token_hex(4)}"
    started = _docker(
        "run", "-d", "--name", name, "-p", "127.0.0.1::8000",
        "-e", "DJANGO_SETTINGS_MODULE=config.settings.prod",
        "-e", f"DJANGO_SECRET_KEY={secrets.token_urlsafe(48)}",
        "-e", "DJANGO_ALLOWED_HOSTS=localhost",
        "-e", "DATABASE_URL=sqlite:////tmp/run.sqlite3",
        tag,
    )  # fmt: skip
    assert started.returncode == 0, started.stderr
    try:
        port = _docker("port", name, "8000/tcp").stdout.strip().rsplit(":", 1)[-1]
        base = f"http://127.0.0.1:{port}"
        deadline = time.monotonic() + 40
        status = 0
        while time.monotonic() < deadline:
            try:
                status, body = _get(f"{base}/admin/login/", host="localhost")
                break
            except OSError:
                time.sleep(1)
        assert status == 200, _docker("logs", name).stdout
        assert "/static/admin/css/base." in body  # manifest-hashed asset
        assert _get(f"{base}/api/schema/", host="localhost")[0] in {401, 403}
        assert _get(f"{base}/admin/login/", host="evil.example")[0] == 400
    finally:
        _docker("rm", "-f", name)


def test_dev_target_still_builds_with_uv_for_compose(
    built: dict[str, tuple[Path, str]],
) -> None:
    root, _ = built["sqlite"]
    tag = f"{TAG_PREFIX}-dev-{secrets.token_hex(4)}"
    try:
        done = _docker("build", "-q", "--target", "dev", "-t", tag, ".", cwd=root)
        assert done.returncode == 0, done.stdout + done.stderr
        assert _sh(tag, "command -v uv").returncode == 0
    finally:
        _docker("rmi", "-f", tag)


def test_build_uses_the_lock_file_when_present(
    built: dict[str, tuple[Path, str]],
) -> None:
    root, _ = built["sqlite"]
    locked = run(["uv", "lock"], root)
    assert locked.returncode == 0, locked.stdout + locked.stderr
    tag = f"{TAG_PREFIX}-locked-{secrets.token_hex(4)}"
    try:
        done = _docker("build", "-t", tag, ".", cwd=root)
        assert done.returncode == 0, done.stdout + done.stderr
        assert "uv sync --locked" in done.stdout + done.stderr
    finally:
        _docker("rmi", "-f", tag)
        (root / "uv.lock").unlink(missing_ok=True)


# Random host ports, so the test does not collide with whatever already runs here.
_ANY_PORTS = """services:
  web:
    ports: !override ["127.0.0.1::8000"]
  db:
    ports: !reset []
  redis:
    ports: !reset []
"""


def test_compose_up_reaches_the_database_with_an_unedited_env_file(
    tmp_path: Path,
) -> None:
    cli(
        "new", "demo", "-d", "postgres", "--docker", "--celery", "--no-multitenancy",
        "--no-frontend", "--path", str(tmp_path),
    )  # fmt: skip
    root = tmp_path / "demo"
    shutil.copy(root / ".env.example", root / ".env")
    host_env = root / ".venv" / "pyvenv.cfg"
    assert run(["uv", "sync"], root).returncode == 0
    before = host_env.read_text(encoding="utf-8")
    (root / "docker-compose.override.yml").write_text(_ANY_PORTS, encoding="utf-8")
    project = f"{TAG_PREFIX}-up-{secrets.token_hex(4)}"
    password = secrets.token_urlsafe(24)

    def compose(*args: str) -> subprocess.CompletedProcess[str]:
        return _docker("compose", "-p", project, *args, cwd=root)

    try:
        up = compose("up", "-d", "--build")
        assert up.returncode == 0, up.stdout + up.stderr
        manage = ("exec", "-T", "web", "uv", "run", "python", "manage.py")
        migrated = compose(*manage, "migrate", "--noinput")
        assert migrated.returncode == 0, migrated.stdout + migrated.stderr
        made = compose(
            "exec", "-T", "-e", f"DJANGO_SUPERUSER_PASSWORD={password}", "web",
            "uv", "run", "python", "manage.py", "createsuperuser", "--noinput",
            "--email", "admin@example.com",
        )  # fmt: skip
        assert made.returncode == 0, made.stdout + made.stderr

        port = compose("port", "web", "8000").stdout.strip().rsplit(":", 1)[-1]
        request = urllib.request.Request(  # noqa: S310
            f"http://127.0.0.1:{port}/api/auth/token/",
            data=json.dumps(
                {"email": "admin@example.com", "password": password}
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        deadline = time.monotonic() + 120
        while True:
            try:
                with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
                    body = json.loads(response.read())
                break
            except urllib.error.HTTPError:
                raise
            except OSError:
                assert time.monotonic() < deadline, compose("logs", "web").stdout
                time.sleep(1)
        assert "access" in body
        assert host_env.read_text(encoding="utf-8") == before  # `up` left it alone

        # The other direction: uv on the host while the stack is up.
        host = run(["uv", "run", "python", "manage.py", "check"], root)
        assert host.returncode == 0, host.stdout + host.stderr
        time.sleep(5)  # a broken environment takes a moment to stop the server
        running = compose("ps", "--services", "--status", "running").stdout.split()
        assert {"web", "db", "redis", "worker", "beat"} <= set(running)
        with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
            assert response.status == 200
        assert host_env.read_text(encoding="utf-8") == before
        inside = compose("exec", "-T", "web", "uv", "run", "python", "-c",
                         "import sys; print(sys.prefix)")  # fmt: skip
        assert inside.stdout.strip() == "/home/app/.venv", inside.stderr
    finally:
        compose("down", "-v", "--rmi", "local", "--remove-orphans")


def test_compose_up_creates_no_virtualenv_in_the_project(tmp_path: Path) -> None:
    cli(
        "new", "demo", "-d", "sqlite", "--docker", "--no-multitenancy",
        "--no-frontend", "--path", str(tmp_path),
    )  # fmt: skip
    root = tmp_path / "demo"
    shutil.copy(root / ".env.example", root / ".env")
    (root / "docker-compose.override.yml").write_text(
        'services:\n  web:\n    ports: !override ["127.0.0.1::8000"]\n',
        encoding="utf-8",
    )
    project = f"{TAG_PREFIX}-venv-{secrets.token_hex(4)}"

    def compose(*args: str) -> subprocess.CompletedProcess[str]:
        return _docker("compose", "-p", project, *args, cwd=root)

    try:
        up = compose("up", "-d", "--build")
        assert up.returncode == 0, up.stdout + up.stderr
        done = compose("exec", "-T", "web", "uv", "run", "python", "manage.py", "check")
        assert done.returncode == 0, done.stdout + done.stderr
        assert not (root / ".venv").exists()
    finally:
        compose("down", "-v", "--rmi", "local", "--remove-orphans")


OTHER_UID = 1234  # neither the image's default user nor, usually, whoever runs this


def _own(root: Path, owner: str, mode: str = "u+rwX,go+rX") -> None:
    """Give ``root`` to ``owner`` from a throw-away container, so no sudo is needed."""
    done = _docker(
        "run", "--rm", "-v", f"{root}:/x", "alpine",
        "sh", "-c", f"chown -R {owner} /x && chmod -R {mode} /x",
    )  # fmt: skip
    assert done.returncode == 0, done.stderr


def test_compose_runs_as_the_owner_of_the_project(tmp_path: Path) -> None:
    cli(
        "new", "demo", "-d", "sqlite", "--docker", "--celery", "--no-multitenancy",
        "--no-frontend", "--path", str(tmp_path),
    )  # fmt: skip
    root = tmp_path / "demo"
    shutil.copy(root / ".env.example", root / ".env")
    # This project uses SQLite: there is no db service to override.
    ports = _ANY_PORTS.replace("  db:\n    ports: !reset []\n", "")
    (root / "docker-compose.override.yml").write_text(ports, encoding="utf-8")
    project = f"{TAG_PREFIX}-uid-{secrets.token_hex(4)}"
    me = f"{os.getuid()}:{os.getgid()}"

    def compose(*args: str) -> subprocess.CompletedProcess[str]:
        return _docker("compose", "-p", project, *args, cwd=root)

    def in_web(code: str) -> str:
        done = compose("exec", "-T", "web", "uv", "run", "python", "-c", code)
        assert done.returncode == 0, done.stdout + done.stderr
        return done.stdout.strip()

    try:
        _own(root, f"{OTHER_UID}:{OTHER_UID}")
        up = compose("up", "-d", "--build")
        assert up.returncode == 0, up.stdout + up.stderr
        made = compose(
            "exec", "-T", "web", "uv", "run", "python", "manage.py", "startapp", "probe"
        )
        assert made.returncode == 0, made.stdout + made.stderr
        assert (root / "probe").stat().st_uid == OTHER_UID
        time.sleep(5)  # a service that cannot write takes a moment to exit
        running = compose("ps", "--services", "--status", "running").stdout.split()
        assert {"web", "redis", "worker", "beat"} <= set(running)
        # The server itself, not only an `exec`: PID 1 of the container.
        assert f"Uid:\t{OTHER_UID}\t" in in_web("print(open('/proc/1/status').read())")

        # Docker Desktop can show the mount as root's while the default user may write.
        _own(root, "0:0", mode="a+rwX")
        assert in_web("import os; print(os.getuid())") == "1000"
    finally:
        compose("down", "-v", "--rmi", "local", "--remove-orphans")
        _own(root, me)
