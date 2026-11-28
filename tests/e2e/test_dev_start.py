"""``scripts/dev.py`` starts a real generated project and stops it cleanly.

Opt in with ``OCTAVE_E2E=1``. Needs ``pnpm`` and network access.
"""

from __future__ import annotations

import os
import shutil
import signal
import socket
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from .helpers import E2E_ENABLED, SKIP_REASON, build_project

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.skipif(not E2E_ENABLED, reason=SKIP_REASON),
    pytest.mark.skipif(shutil.which("pnpm") is None, reason="pnpm is not installed"),
]


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _port_is_free(port: int) -> bool:
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # ignore TIME_WAIT
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def _get(url: str) -> int | None:
    try:
        with urllib.request.urlopen(url, timeout=2) as response:  # noqa: S310
            return response.status
    except urllib.error.HTTPError as exc:
        return exc.code
    except OSError:
        return None


def _wait_for(url: str, process: subprocess.Popen[str], timeout: float = 240) -> int:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        assert process.poll() is None, "scripts/dev.py exited early"
        status = _get(url)
        if status is not None:
            return status
        time.sleep(1)
    raise AssertionError(f"{url} did not answer within {timeout} seconds")


def test_the_script_starts_both_servers_and_stops_them(tmp_path: Path) -> None:
    project = build_project(tmp_path, multitenancy=False)
    api_port, web_port = _free_port(), _free_port()
    process = subprocess.Popen(
        [
            "uv", "run", "python", "scripts/dev.py",
            "--port", str(api_port), "--frontend-port", str(web_port),
        ],
        cwd=project,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env={**os.environ},
    )  # fmt: skip
    try:
        assert _wait_for(f"http://127.0.0.1:{api_port}/api/schema/", process) == 200
        assert _wait_for(f"http://localhost:{web_port}/", process) == 200
        process.send_signal(signal.SIGINT)
        assert process.wait(timeout=30) == 0
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()

    deadline = time.monotonic() + 10
    while time.monotonic() < deadline and not (
        _port_is_free(api_port) and _port_is_free(web_port)
    ):
        time.sleep(0.2)
    assert _port_is_free(api_port), "the API is still running"
    assert _port_is_free(web_port), "the frontend is still running"
