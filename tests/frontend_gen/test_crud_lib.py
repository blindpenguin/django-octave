"""The shared frontend library is written once and never overwritten."""

from __future__ import annotations

from pathlib import Path

from django_octave.frontend_gen.crud_lib import (
    ensure_lib,
    packaged_files,
    packaged_version,
)

EXPECTED = {
    "types.ts",
    "useCrudResource.ts",
    "labels.ts",
    "CrudList.vue",
    "CrudForm.vue",
    "CrudDetail.vue",
    "filters.ts",
    "messages.ts",
}


def test_every_packaged_file_carries_a_version_header() -> None:
    assert EXPECTED <= {p.name for p in packaged_files()}
    for path in packaged_files():
        assert "django-octave:lib" in path.read_text(encoding="utf-8")[:80], path.name


def test_a_fresh_frontend_gets_the_whole_library(tmp_path: Path) -> None:
    written, warnings = ensure_lib(tmp_path)

    assert {p.name for p in written} == {p.name for p in packaged_files()}
    assert all(p.parent == tmp_path / "src" / "lib" for p in written)
    assert warnings == []


def test_a_second_run_changes_nothing(tmp_path: Path) -> None:
    ensure_lib(tmp_path)
    before = {p.name: p.read_text() for p in (tmp_path / "src/lib").iterdir()}

    written, warnings = ensure_lib(tmp_path)

    assert written == [] and warnings == []
    assert {p.name: p.read_text() for p in (tmp_path / "src/lib").iterdir()} == before


def test_an_edited_library_is_kept(tmp_path: Path) -> None:
    ensure_lib(tmp_path)
    labels = tmp_path / "src/lib/labels.ts"
    labels.write_text("// django-octave:lib 1\n// mine\n", encoding="utf-8")

    ensure_lib(tmp_path)

    assert labels.read_text(encoding="utf-8").endswith("// mine\n")


def test_an_older_library_is_kept_and_reported(tmp_path: Path) -> None:
    lib = tmp_path / "src" / "lib"
    lib.mkdir(parents=True)
    (lib / "labels.ts").write_text("// django-octave:lib 0\n", encoding="utf-8")

    written, warnings = ensure_lib(tmp_path)

    assert written == []
    assert (lib / "labels.ts").read_text(encoding="utf-8") == "// django-octave:lib 0\n"
    (warning,) = warnings
    assert "version 0" in warning and str(packaged_version()) in warning
    assert "translated model configs" in warning  # they need the newer library


def test_a_hand_written_library_without_headers_is_kept_and_reported(
    tmp_path: Path,
) -> None:
    lib = tmp_path / "src" / "lib"
    lib.mkdir(parents=True)
    (lib / "mine.ts").write_text("export {}\n", encoding="utf-8")

    written, warnings = ensure_lib(tmp_path)

    assert written == [] and "unknown" in warnings[0]


def test_the_library_has_the_list_controls(tmp_path: Path) -> None:
    written, _ = ensure_lib(tmp_path)

    names = {p.name for p in written}
    assert {
        "CrudToolbar.vue",
        "CrudFilterButton.vue",
        "CrudFilterPanel.vue",
        "CrudActiveFilters.vue",
        "CrudSortButton.vue",
        "CrudSearchInput.vue",
        "useListQuery.ts",
        "useCrudList.ts",
    } <= names
    assert packaged_version() == 3
