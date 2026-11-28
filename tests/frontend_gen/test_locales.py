"""Locale files: codes, base texts, per-model entries and the merge rules."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from django_octave.frontend_gen.crud_types import CrudField, ResourceSpec
from django_octave.frontend_gen.locales import (
    LocaleError,
    base_texts,
    existing_locales,
    fallback_locale,
    merge_keys,
    merge_model,
    model_entry,
    parse_locales,
    read_all,
    restore_all,
    untranslated,
    write_base_locales,
)


def _flat(data: dict, prefix: str = "") -> set[str]:
    keys: set[str] = set()
    for key, value in data.items():
        path = f"{prefix}{key}"
        keys |= _flat(value, f"{path}.") if isinstance(value, dict) else {path}
    return keys


def _spec(plural: str = "notes", *names: str) -> ResourceSpec:
    return ResourceSpec(
        app_name="notes",
        model_name="Note",
        model_snake="note",
        model_plural=plural,
        api_collection=f"/api/{plural}/",
        viewset_name="NoteViewSet",
        fields=tuple(
            CrudField(name=n, kind="string") for n in names or ("id", "title")
        ),
    )


def _project(tmp_path: Path, codes: str = "en,de") -> Path:
    frontend = tmp_path / "frontend"
    (frontend / "src").mkdir(parents=True)
    (frontend / "src" / "i18n.ts").write_text(
        f"createI18n({{ fallbackLocale: '{codes.split(',')[0]}' }})\n", encoding="utf-8"
    )
    write_base_locales(frontend, parse_locales(codes))
    return frontend


# --- language codes ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (None, ["en"]),
        ("", ["en"]),
        ("en,de", ["en", "de"]),
        (" de , en ,de", ["de", "en"]),
        ("pt-BR,fr", ["pt-BR", "fr"]),
    ],
)
def test_parse_locales(text: str | None, expected: list[str]) -> None:
    assert parse_locales(text) == expected


@pytest.mark.parametrize("text", ["e", "en,x1", "english", "en_US", "en,,de", "../x"])
def test_an_invalid_code_is_refused_and_named(text: str) -> None:
    with pytest.raises(LocaleError, match="Invalid language code"):
        parse_locales(text)


# --- base texts ----------------------------------------------------------------------


def test_english_and_german_have_exactly_the_same_keys() -> None:
    assert _flat(base_texts("en")) == _flat(base_texts("de"))


def test_every_text_has_the_same_placeholders_in_both_languages() -> None:
    import re

    en, de = base_texts("en"), base_texts("de")

    def walk(a: dict, b: dict, path: str = "") -> None:
        for key, value in a.items():
            if isinstance(value, dict):
                walk(value, b[key], f"{path}{key}.")  # type: ignore[arg-type]
            else:
                assert sorted(re.findall(r"\{\w+\}", value)) == sorted(
                    re.findall(r"\{\w+\}", b[key])  # type: ignore[arg-type]
                ), f"{path}{key}"

    walk(en, de)


def test_another_language_gets_the_english_texts_and_is_reported() -> None:
    assert base_texts("fr") == base_texts("en")
    assert untranslated(["en", "de", "fr", "pt-BR"]) == ["fr", "pt-BR"]


# --- model entries -------------------------------------------------------------------


def test_a_model_entry_has_names_and_a_label_per_field() -> None:
    entry = model_entry(_spec("support_tickets", "id", "created_at", "subject"), "en")

    assert entry["plural"] == "Support Tickets"
    assert entry["fields"] == {
        "id": "ID",
        "created_at": "Created At",
        "subject": "Subject",
    }


def test_german_translates_the_standard_words_and_leaves_the_rest() -> None:
    fields = model_entry(_spec("notes", "id", "created_at", "title", "subject"), "de")[
        "fields"
    ]

    assert fields == {
        "id": "ID",
        "created_at": "Erstellt am",
        "title": "Titel",
        "subject": "Subject",
    }


# --- merging -------------------------------------------------------------------------


def test_merge_keeps_existing_values_and_adds_missing_keys_in_order() -> None:
    merged = merge_keys(
        {"a": "mine", "b": {"x": "1"}},
        {"a": "new", "b": {"x": "2", "y": "3"}, "c": "4"},
    )

    assert merged == {"a": "mine", "b": {"x": "1", "y": "3"}, "c": "4"}
    assert list(merged) == ["a", "b", "c"]


def test_merge_with_overwrite_lets_the_new_values_win() -> None:
    assert merge_keys({"a": "mine", "z": "keep"}, {"a": "new"}, overwrite=True) == {
        "a": "new",
        "z": "keep",
    }


def test_adding_a_model_merges_into_every_language(tmp_path: Path) -> None:
    frontend = _project(tmp_path)

    written = merge_model(frontend, _spec("notes", "id", "title"))

    assert {p.name for p in written} == {"en.json", "de.json"}
    de = json.loads((frontend / "src/locales/de.json").read_text(encoding="utf-8"))
    assert de["models"]["notes"]["fields"]["title"] == "Titel"
    assert de["common"]["save"] == "Speichern"  # the other entries are untouched


def test_a_hand_translated_label_survives_adding_more_models(tmp_path: Path) -> None:
    frontend = _project(tmp_path)
    merge_model(frontend, _spec("notes", "id", "title"))
    path = frontend / "src/locales/de.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["models"]["notes"]["fields"]["title"] = "Überschrift"
    path.write_text(json.dumps(data), encoding="utf-8")

    merge_model(frontend, _spec("notes", "id", "title"))
    merge_model(frontend, _spec("tags", "id", "name"))

    result = json.loads(path.read_text(encoding="utf-8"))
    assert result["models"]["notes"]["fields"]["title"] == "Überschrift"
    assert list(result["models"]) == ["notes", "tags"]


def test_force_rewrites_the_entry_of_that_model_only(tmp_path: Path) -> None:
    frontend = _project(tmp_path)
    merge_model(frontend, _spec("notes", "id", "title"))
    merge_model(frontend, _spec("tags", "id", "name"))
    path = frontend / "src/locales/de.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["models"]["notes"]["fields"]["title"] = "Mine"
    data["models"]["tags"]["fields"]["name"] = "Mine"
    path.write_text(json.dumps(data), encoding="utf-8")

    merge_model(frontend, _spec("notes", "id", "title"), overwrite=True)

    result = json.loads(path.read_text(encoding="utf-8"))
    assert result["models"]["notes"]["fields"]["title"] == "Titel"
    assert result["models"]["tags"]["fields"]["name"] == "Mine"


def test_a_second_merge_changes_nothing(tmp_path: Path) -> None:
    frontend = _project(tmp_path)
    merge_model(frontend, _spec("notes", "id", "title"))

    assert merge_model(frontend, _spec("notes", "id", "title")) == []


def test_an_invalid_file_is_refused_with_its_name_and_nothing_is_written(
    tmp_path: Path,
) -> None:
    frontend = _project(tmp_path)
    bad = frontend / "src/locales/de.json"
    bad.write_text("{ not json", encoding="utf-8")
    en_before = (frontend / "src/locales/en.json").read_text(encoding="utf-8")

    with pytest.raises(LocaleError, match="de.json"):
        merge_model(frontend, _spec("notes", "id", "title"))

    assert (frontend / "src/locales/en.json").read_text(encoding="utf-8") == en_before


# --- the project's languages ---------------------------------------------------------


def test_the_fallback_language_comes_first(tmp_path: Path) -> None:
    frontend = _project(tmp_path, "de,en")

    assert fallback_locale(frontend) == "de"
    assert existing_locales(frontend) == ["de", "en"]


def test_translations_survive_a_refresh_of_the_frontend(tmp_path: Path) -> None:
    frontend = _project(tmp_path)
    merge_model(frontend, _spec("notes", "id", "title"))
    path = frontend / "src/locales/de.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["common"]["save"] = "Sichern"
    path.write_text(json.dumps(data), encoding="utf-8")
    saved = read_all(frontend)

    write_base_locales(frontend, ["en"])  # a fresh tree would carry the packaged texts
    (frontend / "src/locales/de.json").unlink()
    restore_all(frontend, saved)

    result = json.loads(path.read_text(encoding="utf-8"))
    assert result["common"]["save"] == "Sichern"
    assert "notes" in result["models"]
