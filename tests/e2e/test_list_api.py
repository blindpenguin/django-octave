"""The generated list endpoints page, filter, search and sort (opt in with ``OCTAVE_E2E=1``).

Generates a real project, adds a model with a boolean and a foreign key, and runs the
scenarios in `list_scenarios.py.tmpl` against real Django and DRF.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from .helpers import E2E_ENABLED, SKIP_REASON, build_project, cli, run

pytestmark = [pytest.mark.e2e, pytest.mark.skipif(not E2E_ENABLED, reason=SKIP_REASON)]

SCENARIOS = Path(__file__).parent / "list_scenarios.py.tmpl"


def _configure(root: Path) -> None:
    cli(
        "add-model", "shop", "Product", "--path", str(root),
        "--fields", "title:char:max=200,active:bool:default=true,category:fk:to=Category",
    )  # fmt: skip


@pytest.fixture(scope="module")
def project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build_project(
        tmp_path_factory.mktemp("octave-list"),
        multitenancy=False,
        apps=(("shop", "Category"),),
        configure=_configure,
    )


def test_the_generated_viewset_declares_what_the_frontend_uses(project: Path) -> None:
    views = (project / "apps" / "shop" / "views.py").read_text(encoding="utf-8")

    assert '"category": ["exact", "in"]' in views
    assert "ordering_fields" in views


def test_list_scenarios_pass(project: Path) -> None:
    shutil.copy(SCENARIOS, project / "tests" / "test_list_api.py")

    done = run(
        [
            "uv",
            "run",
            "pytest",
            "-q",
            "tests/test_list_api.py",
            "-p",
            "no:cacheprovider",
        ],
        project,
    )

    assert done.returncode == 0, done.stdout + done.stderr
