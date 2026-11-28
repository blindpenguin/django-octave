"""The generated shared library and CRUD pages typecheck and build.

Opt in with ``OCTAVE_E2E=1``. Needs ``pnpm`` and network access for ``pnpm install``.
Rendering in a browser is not covered here; it is checked by hand.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from .helpers import E2E_ENABLED, SKIP_REASON, cli, run

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.skipif(not E2E_ENABLED, reason=SKIP_REASON),
    pytest.mark.skipif(shutil.which("pnpm") is None, reason="pnpm is not installed"),
]


def test_generated_crud_pages_typecheck_and_build(tmp_path: Path) -> None:
    cli(
        "new", "demo", "-d", "sqlite", "--no-docker", "--no-multitenancy",
        "--frontend", "--no-register", "--no-crud", "--path", str(tmp_path),
    )  # fmt: skip
    root = tmp_path / "demo"
    cli("add", "shop", "--model", "Category", "--path", str(root))
    cli(
        "add-model", "shop", "Product", "--path", str(root),
        "--fields",
        "title:char:max=200,note:text,price:decimal,active:bool:default=true,"
        "category:fk:to=Category",
    )  # fmt: skip
    cli("add-frontend-crud", "shop", "Category", "--path", str(root))
    cli("add-frontend-crud", "shop", "Product", "--form-mode", "modal", "--path", str(root))

    frontend = root / "frontend"
    for step in (["pnpm", "install"], ["pnpm", "build"]):
        done = run(step, frontend)
        assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]


def test_multitenancy_frontend_typechecks_and_builds(tmp_path: Path) -> None:
    cli(
        "new", "demo", "-d", "sqlite", "--no-docker", "--multitenancy",
        "--frontend", "--no-register", "--no-crud", "--path", str(tmp_path),
    )  # fmt: skip
    root = tmp_path / "demo"
    cli("add", "shop", "--model", "Category", "--path", str(root))
    cli("add-frontend-crud", "shop", "Category", "--path", str(root))

    frontend = root / "frontend"
    assert (frontend / "src" / "tenant" / "store.ts").is_file()
    for step in (["pnpm", "install"], ["pnpm", "build"]):
        done = run(step, frontend)
        assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]
