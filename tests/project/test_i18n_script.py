"""The generated ``frontend/scripts/i18n.py``: .po export and import."""

from __future__ import annotations

import ast
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "src/django_octave/templates/frontend/scripts/i18n.py"
)


def _load() -> ModuleType:
    sys.dont_write_bytecode = True  # never leave a __pycache__ in the template tree
    spec = importlib.util.spec_from_file_location("octave_i18n_script", SCRIPT)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    sys.modules[spec.name] = module  # type: ignore[union-attr]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


EN = {
    "common": {"save": "Save", "quote": 'Say "hi"\nnew line', "tab": "a\tb"},
    "list": {"shown": "{shown} of {total} shown", "plural": "one item | {count} items"},
    "models": {"notes": {"fields": {"title": "Title"}}},
}
DE = {
    "common": {"save": "Speichern", "quote": 'Sag "hallo"\nneue Zeile', "tab": "a\tb"},
    "list": {
        "shown": "{shown} von {total} angezeigt",
        "plural": "ein Eintrag | {count} Einträge",
    },
    "models": {"notes": {"fields": {"title": "Titel"}}},
}


@pytest.fixture
def frontend(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    module = _load()
    (tmp_path / "src" / "locales").mkdir(parents=True)
    (tmp_path / "src" / "i18n.ts").write_text(
        "fallbackLocale: 'en',\n", encoding="utf-8"
    )
    for code, data in (("en", EN), ("de", DE)):
        (tmp_path / "src" / "locales" / f"{code}.json").write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module, "LOCALES", tmp_path / "src" / "locales")
    monkeypatch.setattr(module, "PO_DIR", tmp_path / "locales-po")
    return module, tmp_path


def _snapshot(root: Path) -> dict[str, str]:
    return {
        p.name: p.read_text(encoding="utf-8")
        for p in (root / "src/locales").glob("*.json")
    }


def test_export_writes_one_po_per_language_with_the_source_text_as_a_comment(
    frontend,
) -> None:
    module, root = frontend

    assert module.main(["export"]) == 0

    de = (root / "locales-po" / "de.po").read_text(encoding="utf-8")
    assert '"Language: de\\n"' in de
    assert '#. Save\nmsgid "common.save"\nmsgstr "Speichern"' in de
    en = (root / "locales-po" / "en.po").read_text(encoding="utf-8")
    assert "#." not in en  # the fallback language is its own source


def test_a_round_trip_changes_no_locale_file(frontend) -> None:
    module, root = frontend
    before = _snapshot(root)

    assert module.main(["export"]) == 0
    assert module.main(["import"]) == 0

    assert _snapshot(root) == before


def test_import_applies_a_translation_and_leaves_the_rest(frontend) -> None:
    module, root = frontend
    module.main(["export"])
    po = root / "locales-po" / "de.po"
    po.write_text(
        po.read_text(encoding="utf-8").replace(
            'msgstr "Speichern"', 'msgstr "Sichern"'
        ),
        encoding="utf-8",
    )

    assert module.main(["import"]) == 0

    de = json.loads((root / "src/locales/de.json").read_text(encoding="utf-8"))
    assert de["common"]["save"] == "Sichern"
    assert de["models"]["notes"]["fields"]["title"] == "Titel"


def test_an_empty_msgstr_keeps_the_existing_text(frontend) -> None:
    module, root = frontend
    module.main(["export"])
    po = root / "locales-po" / "de.po"
    po.write_text(
        po.read_text(encoding="utf-8").replace('msgstr "Speichern"', 'msgstr ""'),
        encoding="utf-8",
    )

    module.main(["import"])

    de = json.loads((root / "src/locales/de.json").read_text(encoding="utf-8"))
    assert de["common"]["save"] == "Speichern"


def test_an_unknown_key_and_a_fuzzy_entry_are_reported_not_applied(
    frontend, capsys
) -> None:
    module, root = frontend
    (root / "locales-po").mkdir()
    (root / "locales-po" / "de.po").write_text(
        'msgid ""\nmsgstr ""\n\n'
        'msgid "nope.key"\nmsgstr "x"\n\n'
        '#, fuzzy\nmsgid "common.save"\nmsgstr "Unsicher"\n',
        encoding="utf-8",
    )

    assert module.main(["import"]) == 0

    notes = capsys.readouterr().err
    assert "unknown key 'nope.key'" in notes and "fuzzy entry 'common.save'" in notes
    de = json.loads((root / "src/locales/de.json").read_text(encoding="utf-8"))
    assert de["common"]["save"] == "Speichern"


def test_a_multi_line_msgstr_is_joined(frontend) -> None:
    module, root = frontend
    (root / "locales-po").mkdir()
    (root / "locales-po" / "de.po").write_text(
        'msgid ""\nmsgstr ""\n\nmsgid "common.save"\nmsgstr ""\n"Spei"\n"chern!"\n',
        encoding="utf-8",
    )

    module.main(["import"])

    de = json.loads((root / "src/locales/de.json").read_text(encoding="utf-8"))
    assert de["common"]["save"] == "Speichern!"


def test_a_malformed_po_file_names_file_and_line_and_writes_nothing(
    frontend, capsys
) -> None:
    module, root = frontend
    module.main(["export"])
    (root / "locales-po" / "en.po").write_text(
        'msgid ""\nmsgstr ""\n\nmsgid "common.save"\nmsgstr "Broken\n', encoding="utf-8"
    )
    po = root / "locales-po" / "de.po"
    po.write_text(
        po.read_text(encoding="utf-8").replace(
            'msgstr "Speichern"', 'msgstr "Sichern"'
        ),
        encoding="utf-8",
    )
    before = _snapshot(root)

    assert module.main(["import"]) == 1

    assert "en.po:5" in capsys.readouterr().err
    assert _snapshot(root) == before  # the valid de.po was not applied either


def test_plural_forms_are_refused_with_the_line(frontend, capsys) -> None:
    module, root = frontend
    (root / "locales-po").mkdir()
    (root / "locales-po" / "de.po").write_text(
        'msgid "a"\nmsgid_plural "b"\nmsgstr[0] "x"\n', encoding="utf-8"
    )

    assert module.main(["import"]) == 1

    assert "de.po:2" in capsys.readouterr().err


def test_a_locale_file_that_is_not_json_is_refused_naming_it(frontend, capsys) -> None:
    module, root = frontend
    (root / "src/locales/de.json").write_text("{ nope", encoding="utf-8")

    assert module.main(["export"]) == 1

    assert "de.json" in capsys.readouterr().err
    assert not (root / "locales-po").exists()


def test_the_script_parses_with_older_python_grammar_and_uses_only_the_standard_library() -> (
    None
):
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"), feature_version=(3, 12))

    modules = {
        n.module.split(".")[0]
        for n in ast.walk(tree)
        if isinstance(n, ast.ImportFrom) and n.module
    } | {
        a.name.split(".")[0]
        for n in ast.walk(tree)
        if isinstance(n, ast.Import)
        for a in n.names
    }
    assert modules <= set(sys.stdlib_module_names)


def test_bytecode_in_the_template_tree_is_not_copied_into_a_project(
    tmp_path: Path,
) -> None:
    from django_octave.frontend_gen.setup import render_frontend

    stray = SCRIPT.parent / "__pycache__"
    stray.mkdir(exist_ok=True)
    (stray / "i18n.cpython-314.pyc").write_bytes(b"\x00")
    try:
        target = render_frontend(
            tmp_path / "frontend", project_name="Proj", project_slug="proj"
        )
    finally:
        (stray / "i18n.cpython-314.pyc").unlink()
        stray.rmdir()

    assert (target / "scripts" / "i18n.py").is_file()
    assert not list(target.rglob("*.pyc")) and not list(target.rglob("__pycache__"))
