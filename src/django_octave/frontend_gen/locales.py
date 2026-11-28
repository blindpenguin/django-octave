"""Locale files of the generated frontend: language codes, base texts, per-model entries.

The frontend keeps every user-facing text in ``frontend/src/locales/<code>.json``. This module
validates the language codes, writes the packaged texts, and merges a model's labels into the
files without ever replacing a value the developer has edited.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from pathlib import Path

from django_octave.frontend_gen.crud_types import ResourceSpec
from django_octave.languages import (
    BUNDLED,
    DEFAULT_LOCALE,
    LocaleError,
    parse_locales,
    untranslated,
)
from django_octave.naming import humanize_field_label

LOCALES_TEMPLATES_ROOT = (
    Path(__file__).resolve().parent.parent
    / "templates"
    / "frontend"
    / "src"
    / "locales"
)
LOCALES_DIR = Path("src") / "locales"
_FALLBACK_RE = re.compile(r"fallbackLocale:\s*['\"]([A-Za-z-]+)['\"]")

# German for the words the generator itself produces; any other label stays English.
_GERMAN_WORDS: dict[str, str] = {
    "id": "ID",
    "created_at": "Erstellt am",
    "updated_at": "Aktualisiert am",
    "title": "Titel",
    "name": "Name",
    "description": "Beschreibung",
    "content": "Inhalt",
    "email": "E-Mail",
    "active": "Aktiv",
    "price": "Preis",
    "status": "Status",
    "category": "Kategorie",
}


def base_texts(code: str) -> dict[str, object]:
    """The packaged texts for ``code``; languages without a translation get the English ones."""
    name = code if code in BUNDLED else DEFAULT_LOCALE
    path = LOCALES_TEMPLATES_ROOT / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8"))  # type: ignore[no-any-return]


def model_entry(spec: ResourceSpec, code: str) -> dict[str, object]:
    """The ``models.<route>`` entry of one model for one language."""
    german = code == "de"

    def label(name: str) -> str:
        if german and name in _GERMAN_WORDS:
            return _GERMAN_WORDS[name]
        return humanize_field_label(name)

    return {
        "name": humanize_field_label(spec.model_snake),
        "plural": humanize_field_label(spec.model_plural),
        "fields": {field.name: label(field.name) for field in spec.fields},
    }


def merge_keys(
    existing: Mapping[str, object],
    new: Mapping[str, object],
    *,
    overwrite: bool = False,
) -> dict[str, object]:
    """``existing`` plus the keys of ``new`` it lacks, in order; ``overwrite`` lets ``new`` win."""
    merged: dict[str, object] = dict(existing)
    for key, value in new.items():
        current = merged.get(key)
        if isinstance(value, Mapping) and isinstance(current, Mapping):
            merged[key] = merge_keys(current, value, overwrite=overwrite)
        elif key not in merged or overwrite:
            merged[key] = value
    return merged


def _read(path: Path) -> dict[str, object]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as exc:
        msg = f"Cannot read the locale file {path}: {exc}"
        raise LocaleError(msg) from exc
    except json.JSONDecodeError as exc:
        msg = (
            f"The locale file {path} is not valid JSON ({exc.msg}, line {exc.lineno})."
        )
        raise LocaleError(msg) from exc
    if not isinstance(data, dict):
        msg = f"The locale file {path} must hold a JSON object."
        raise LocaleError(msg)
    return data


def _dump(data: Mapping[str, object]) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def existing_locales(frontend_dir: Path) -> list[str]:
    """Language codes of the project's locale files, the fallback language first."""
    directory = frontend_dir / LOCALES_DIR
    if not directory.is_dir():
        return []
    codes = sorted(p.stem for p in directory.glob("*.json"))
    fallback = fallback_locale(frontend_dir)
    return sorted(codes, key=lambda code: (code != fallback, code))


def fallback_locale(frontend_dir: Path) -> str:
    """The fallback language written in ``src/i18n.ts``; English when unreadable."""
    try:
        text = (frontend_dir / "src" / "i18n.ts").read_text(encoding="utf-8")
    except OSError:
        return DEFAULT_LOCALE
    match = _FALLBACK_RE.search(text)
    return match.group(1) if match else DEFAULT_LOCALE


def write_base_locales(frontend_dir: Path, codes: Iterable[str]) -> list[Path]:
    """Write the packaged texts for each language; existing files are merged, not replaced."""
    directory = frontend_dir / LOCALES_DIR
    return _write_all(
        {directory / f"{code}.json": base_texts(code) for code in codes},
        overwrite=False,
    )


def merge_model(
    frontend_dir: Path, spec: ResourceSpec, *, overwrite: bool = False
) -> list[Path]:
    """Merge ``spec``'s entry into every locale file of the project."""
    codes = existing_locales(frontend_dir)
    if not codes:
        return []
    directory = frontend_dir / LOCALES_DIR
    entries = {
        directory / f"{code}.json": {
            "models": {spec.model_plural: model_entry(spec, code)}
        }
        for code in codes
    }
    return _write_all(entries, overwrite=overwrite)


def _write_all(
    entries: Mapping[Path, Mapping[str, object]], *, overwrite: bool
) -> list[Path]:
    """Read and merge every file first; write only when all of them are usable."""
    planned: dict[Path, str] = {}
    for path, new in entries.items():
        existing = _read(path) if path.is_file() else {}
        text = _dump(merge_keys(existing, new, overwrite=overwrite))
        if not path.is_file() or path.read_text(encoding="utf-8") != text:
            planned[path] = text
    for path, text in planned.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return list(planned)


def read_all(frontend_dir: Path) -> dict[str, dict[str, object]]:
    """Every locale file as data, to carry translations across a refresh of ``frontend/``."""
    directory = frontend_dir / LOCALES_DIR
    if not directory.is_dir():
        return {}
    return {p.stem: _read(p) for p in sorted(directory.glob("*.json"))}


def restore_all(
    frontend_dir: Path, saved: Mapping[str, Mapping[str, object]]
) -> list[Path]:
    """Put saved locale texts back over freshly written files (the saved values win)."""
    directory = frontend_dir / LOCALES_DIR
    entries: dict[Path, Mapping[str, object]] = {}
    for code, data in saved.items():
        path = directory / f"{code}.json"
        fresh = _read(path) if path.is_file() else {}
        entries[path] = merge_keys(fresh, data, overwrite=True)
    return _write_all(entries, overwrite=True)


__all__ = ["LocaleError", "parse_locales", "untranslated"]
