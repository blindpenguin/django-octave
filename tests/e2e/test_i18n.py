"""Translation end to end (opt in with ``OCTAVE_E2E=1``).

Builds a frontend with three languages and two models, round-trips the locale files through
``.po``, and checks that the API answers in the requested language. How the app looks in a
browser is not covered.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

from .helpers import E2E_ENABLED, SKIP_REASON, cli, run

pytestmark = [pytest.mark.e2e, pytest.mark.skipif(not E2E_ENABLED, reason=SKIP_REASON)]

SCENARIOS = Path(__file__).parent / "i18n_scenarios.py.tmpl"


@pytest.fixture(scope="module")
def project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    parent = tmp_path_factory.mktemp("octave-i18n")
    cli(
        "new", "demo", "-d", "sqlite", "--no-docker", "--no-multitenancy",
        "--frontend", "--no-register", "--no-crud", "--locale", "en,de,fr",
        "--path", str(parent),
    )  # fmt: skip
    root = parent / "demo"
    cli("add", "shop", "--model", "Category", "--path", str(root))
    cli(
        "add-model", "shop", "Product", "--path", str(root),
        "--fields", "title:char:max=200,active:bool,category:fk:to=Category",
    )  # fmt: skip
    cli("add-frontend-crud", "shop", "Category", "--path", str(root))
    cli("add-frontend-crud", "shop", "Product", "--path", str(root))
    return root


@pytest.mark.skipif(shutil.which("pnpm") is None, reason="pnpm is not installed")
def test_the_frontend_with_three_languages_typechecks_and_builds(project: Path) -> None:
    for step in (["pnpm", "install"], ["pnpm", "build"]):
        done = run(step, project / "frontend")
        assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]


def test_the_po_round_trip_changes_no_locale_file(project: Path) -> None:
    frontend = project / "frontend"
    before = {
        p.name: p.read_text(encoding="utf-8")
        for p in (frontend / "src/locales").glob("*.json")
    }

    for command in ("export", "import"):
        done = run([sys.executable, "scripts/i18n.py", command], frontend)
        assert done.returncode == 0, done.stdout + done.stderr

    after = {
        p.name: p.read_text(encoding="utf-8")
        for p in (frontend / "src/locales").glob("*.json")
    }
    assert after == before
    assert sorted(p.name for p in (frontend / "locales-po").glob("*.po")) == [
        "de.po",
        "en.po",
        "fr.po",
    ]
    de = json.loads(before["de.json"])
    assert de["models"]["products"]["fields"]["title"] == "Titel"


def test_a_translation_made_in_a_po_file_reaches_the_json(project: Path) -> None:
    frontend = project / "frontend"
    po = frontend / "locales-po" / "de.po"
    run([sys.executable, "scripts/i18n.py", "export"], frontend)
    po.write_text(
        po.read_text(encoding="utf-8").replace(
            'msgstr "Speichern"', 'msgstr "Sichern"'
        ),
        encoding="utf-8",
    )

    done = run([sys.executable, "scripts/i18n.py", "import"], frontend)

    assert done.returncode == 0, done.stdout + done.stderr
    de = json.loads((frontend / "src/locales/de.json").read_text(encoding="utf-8"))
    assert de["common"]["save"] == "Sichern"


def test_the_api_answers_in_the_requested_language(project: Path) -> None:
    shutil.copy(project / ".env.example", project / ".env")
    for step in (
        ["uv", "sync"],
        ["uv", "run", "python", "manage.py", "makemigrations"],
    ):
        done = run(step, project)
        assert done.returncode == 0, done.stdout + done.stderr
    shutil.copy(SCENARIOS, project / "tests" / "test_i18n_api.py")

    done = run(
        [
            "uv",
            "run",
            "pytest",
            "-q",
            "tests/test_i18n_api.py",
            "-p",
            "no:cacheprovider",
        ],
        project,
    )

    assert done.returncode == 0, done.stdout + done.stderr
