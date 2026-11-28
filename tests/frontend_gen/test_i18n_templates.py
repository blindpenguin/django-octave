"""Every user-facing text of a generated frontend is a key lookup, not literal English."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from django_octave.cli import app

runner = CliRunner()
PROJECT = "proj"
TEXT_ATTRIBUTES = ("label", "title", "placeholder", "aria-label", "description", "alt")
_ATTRIBUTE = re.compile(rf'(?<![\w:@#-])({"|".join(TEXT_ATTRIBUTES)})="([^"]*)"')


def _cli(*args: str) -> None:
    result = runner.invoke(app, list(args))
    assert result.exit_code == 0, result.output


@pytest.fixture(scope="module")
def frontend(tmp_path_factory: pytest.TempPathFactory) -> Path:
    parent = tmp_path_factory.mktemp("i18n")
    _cli(
        "new", "proj", "-d", "sqlite", "--no-docker", "--no-multitenancy",
        "--frontend", "--register", "--no-crud", "--locale", "en,de",
        "--path", str(parent),
    )  # fmt: skip
    root = parent / "proj"
    _cli("add", "shop", "--model", "Category", "--path", str(root))
    _cli(
        "add-model", "shop", "Product", "--path", str(root),
        "--fields", "title:char:max=200,active:bool,category:fk:to=Category",
    )  # fmt: skip
    _cli("add-frontend-crud", "shop", "Category", "--path", str(root))
    _cli(
        "add-frontend-crud",
        "shop",
        "Product",
        "--form-mode",
        "modal",
        "--path",
        str(root),
    )
    return root / "frontend"


def _template(text: str) -> str:
    match = re.search(r"<template>(.*)</template>\s*$", text, re.DOTALL)
    return match.group(1) if match else ""


def _literal_texts(text: str) -> list[str]:
    """Literal words in a template's text nodes and text attributes."""
    body = _template(text)
    found = [m.group(2) for m in _ATTRIBUTE.finditer(body)]
    body = re.sub(r"\{\{.*?\}\}", " ", body, flags=re.DOTALL)  # lookups and expressions
    body = re.sub(r"<!--.*?-->", " ", body, flags=re.DOTALL)
    body = re.sub(r'="[^"]*"', '=""', body)  # attribute values may hold `=>` and quotes
    body = re.sub(r"<[^>]*>", "\x00", body)  # tags (their attributes are checked above)
    found += [chunk for chunk in body.split("\x00")]
    words = [
        re.sub(r"&\w+;", " ", chunk).replace(PROJECT, " ").strip() for chunk in found
    ]
    return [w for w in words if re.search(r"[A-Za-z]{2}", w)]


def test_no_vue_file_has_a_literal_english_text(frontend: Path) -> None:
    files = sorted((frontend / "src").rglob("*.vue"))
    assert len(files) > 15  # pages, layouts, the library and the model pages

    problems = {
        str(path.relative_to(frontend)): texts
        for path in files
        if (texts := _literal_texts(path.read_text(encoding="utf-8")))
    }

    assert problems == {}


def test_the_scan_notices_a_literal_text() -> None:
    sample = '<script setup lang="ts"></script>\n<template>\n  <UButton label="Save">Cancel</UButton>\n</template>\n'

    assert sorted(_literal_texts(sample)) == ["Cancel", "Save"]


def test_the_scan_allows_lookups_and_the_project_name() -> None:
    sample = "<template>\n  <h1>{{ t('a.b') }}</h1>\n  <p>proj</p>\n  <UInput :label=\"t('x')\" />\n</template>\n"

    assert _literal_texts(sample) == []


def test_no_translation_uses_v_html(frontend: Path) -> None:
    for path in (frontend / "src").rglob("*.vue"):
        assert "v-html" not in path.read_text(encoding="utf-8"), path


def _keys(data: dict, prefix: str = "") -> set[str]:
    keys: set[str] = set()
    for key, value in data.items():
        keys |= (
            _keys(value, f"{prefix}{key}.")
            if isinstance(value, dict)
            else {f"{prefix}{key}"}
        )
    return keys


def test_every_key_a_generated_file_uses_exists_in_the_locale_files(
    frontend: Path,
) -> None:
    available = _keys(
        json.loads((frontend / "src/locales/en.json").read_text(encoding="utf-8"))
    )
    used: set[str] = set()
    for path in (frontend / "src").rglob("*"):
        if path.suffix in {".vue", ".ts"} and "locales" not in path.parts:
            used |= set(
                re.findall(r"\bt\('([\w.]+)'", path.read_text(encoding="utf-8"))
            )

    assert used  # the scan finds the calls
    assert sorted(used - available) == []


def test_english_and_german_files_of_a_generated_project_have_the_same_keys(
    frontend: Path,
) -> None:
    en = _keys(
        json.loads((frontend / "src/locales/en.json").read_text(encoding="utf-8"))
    )
    de = _keys(
        json.loads((frontend / "src/locales/de.json").read_text(encoding="utf-8"))
    )

    assert en == de
