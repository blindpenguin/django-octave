"""``--locale`` on ``new`` and ``add-frontend``, and what it writes."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from django_octave.cli import app

runner = CliRunner()


def _run(*args: str, ok: bool = True):
    result = runner.invoke(app, list(args))
    assert (result.exit_code == 0) is ok, result.output
    return result


def _new(tmp_path: Path, *extra: str, frontend: bool = True) -> Path:
    _run(
        "new", "proj", "-d", "sqlite", "--no-docker", "--no-multitenancy",
        "--frontend" if frontend else "--no-frontend",
        *(["--no-register", "--no-crud"] if frontend else []),
        *extra, "--path", str(tmp_path),
    )  # fmt: skip
    return tmp_path / "proj"


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_new_writes_a_locale_file_per_language_and_the_script(tmp_path: Path) -> None:
    root = _new(tmp_path, "--locale", "en,de,fr")

    locales = root / "frontend" / "src" / "locales"
    assert sorted(p.name for p in locales.glob("*.json")) == [
        "de.json",
        "en.json",
        "fr.json",
    ]
    assert _json(locales / "de.json")["common"]["save"] == "Speichern"
    assert _json(locales / "fr.json") == _json(locales / "en.json")  # placeholders
    assert (root / "frontend" / "scripts" / "i18n.py").is_file()
    i18n = (root / "frontend" / "src" / "i18n.ts").read_text(encoding="utf-8")
    assert "fallbackLocale: 'en'" in i18n and "'fr'" in i18n


def test_the_default_is_english_only(tmp_path: Path) -> None:
    root = _new(tmp_path)

    locales = root / "frontend" / "src" / "locales"
    assert [p.name for p in locales.glob("*.json")] == ["en.json"]


def test_the_first_language_is_the_fallback(tmp_path: Path) -> None:
    root = _new(tmp_path, "--locale", "de,en")

    i18n = (root / "frontend" / "src" / "i18n.ts").read_text(encoding="utf-8")
    assert "fallbackLocale: 'de'" in i18n


def test_a_language_without_a_translation_is_reported(tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        ["new", "proj", "-d", "sqlite", "--no-docker", "--no-multitenancy", "--frontend",
         "--no-register", "--no-crud", "--locale", "en,fr", "--path", str(tmp_path)],
    )  # fmt: skip

    assert result.exit_code == 0
    assert "fr" in result.output and "placeholder" in result.output


def test_an_invalid_code_is_refused_before_anything_is_written(tmp_path: Path) -> None:
    result = _run(
        "new", "proj", "-d", "sqlite", "--no-docker", "--no-multitenancy", "--frontend",
        "--no-register", "--no-crud", "--locale", "en,x1", "--path", str(tmp_path), ok=False,
    )  # fmt: skip

    assert "x1" in result.output
    assert not (tmp_path / "proj").exists()


def test_new_projects_get_the_locale_middleware_and_the_languages(
    tmp_path: Path,
) -> None:
    root = _new(tmp_path, "--locale", "en,de")

    settings = (root / "config" / "settings" / "base.py").read_text(encoding="utf-8")
    assert "django.middleware.locale.LocaleMiddleware" in settings
    assert 'LANGUAGE_CODE = "en"' in settings
    assert '("de", "German")' in settings


def test_an_english_only_project_keeps_the_default_language_settings(
    tmp_path: Path,
) -> None:
    root = _new(tmp_path, frontend=False)

    settings = (root / "config" / "settings" / "base.py").read_text(encoding="utf-8")
    assert 'LANGUAGE_CODE = "en-us"' in settings and "LANGUAGES" not in settings
    assert "LocaleMiddleware" in settings


def test_add_frontend_does_not_touch_the_settings(tmp_path: Path) -> None:
    root = _new(tmp_path, frontend=False)
    settings = root / "config" / "settings" / "base.py"
    before = settings.read_text(encoding="utf-8")

    _run(
        "add-frontend",
        "--no-register",
        "--no-crud",
        "--locale",
        "en,de",
        "--path",
        str(root),
    )

    assert settings.read_text(encoding="utf-8") == before
    assert (root / "frontend" / "src" / "locales" / "de.json").is_file()


def test_a_dry_run_lists_the_locale_files(tmp_path: Path) -> None:
    root = _new(tmp_path, frontend=False)

    result = _run(
        "add-frontend", "--no-register", "--no-crud", "--locale", "en,de", "--dry-run",
        "--path", str(root),
    )  # fmt: skip

    assert "locales/de.json" in result.output
    assert not (root / "frontend").exists()


def test_models_are_merged_into_every_language_and_hand_edits_survive(
    tmp_path: Path,
) -> None:
    root = _new(tmp_path, "--locale", "en,de")
    _run("add", "shop", "--model", "Category", "--path", str(root))
    _run("add-frontend-crud", "shop", "Category", "--path", str(root))
    de = root / "frontend" / "src" / "locales" / "de.json"
    data = _json(de)
    data["models"]["categories"]["fields"]["name"] = "Bezeichnung"
    de.write_text(json.dumps(data), encoding="utf-8")

    _run("add-model", "shop", "Product", "--fields", "title:char", "--path", str(root))
    _run("add-frontend-crud", "shop", "Product", "--path", str(root))

    result = _json(de)
    assert result["models"]["categories"]["fields"]["name"] == "Bezeichnung"
    assert result["models"]["products"]["fields"]["title"] == "Titel"
    assert list(_json(de.with_name("en.json"))["models"]) == ["categories", "products"]


def test_refreshing_the_frontend_keeps_the_translations(tmp_path: Path) -> None:
    root = _new(tmp_path, "--locale", "en,de")
    de = root / "frontend" / "src" / "locales" / "de.json"
    data = _json(de)
    data["common"]["save"] = "Sichern"
    de.write_text(json.dumps(data), encoding="utf-8")

    _run(
        "add-frontend", "--no-register", "--no-crud", "--locale", "en,de", "--force",
        "--path", str(root),
    )  # fmt: skip

    assert _json(de)["common"]["save"] == "Sichern"


def test_a_frontend_from_before_translation_is_refused_with_the_way_out(
    tmp_path: Path,
) -> None:
    root = _new(tmp_path)
    (root / "frontend" / "src" / "i18n.ts").unlink()
    _run("add", "shop", "--model", "Category", "--path", str(root))

    result = _run(
        "add-frontend-crud", "shop", "Category", "--path", str(root), ok=False
    )

    assert "src/i18n.ts" in result.output and "--force" in result.output
