"""A model's form opens in a page or in a dialog (``--form-mode``)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from django_octave.cli import app
from django_octave.frontend_gen.crud_types import FormModeError, parse_form_mode

runner = CliRunner()


def _run(*args: str, ok: bool = True):
    result = runner.invoke(app, list(args))
    assert (result.exit_code == 0) is ok, result.output
    return result


@pytest.fixture
def project(tmp_path: Path) -> Path:
    _run(
        "new", "proj", "-d", "sqlite", "--no-docker", "--no-multitenancy", "--frontend",
        "--no-register", "--no-crud", "--locale", "en,de", "--path", str(tmp_path),
    )  # fmt: skip
    root = tmp_path / "proj"
    _run("add", "shop", "--model", "Category", "--path", str(root))
    _run("add-model", "shop", "Tag", "--fields", "title:char", "--path", str(root))
    return root


def _pages(root: Path, plural: str) -> set[str]:
    return {p.name for p in (root / "frontend/src/pages" / plural).glob("*.vue")}


def _router(root: Path) -> str:
    return (root / "frontend/src/router/index.ts").read_text(encoding="utf-8")


def _page(root: Path, plural: str, name: str) -> str:
    return (root / "frontend/src/pages" / plural / name).read_text(encoding="utf-8")


def _config(root: Path, plural: str) -> str:
    return (root / "frontend/src/models" / f"{plural}.ts").read_text(encoding="utf-8")


# --- the value ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [(None, "page"), ("", "page"), ("page", "page"), ("Modal", "modal")],
)
def test_parse_form_mode(text: str | None, expected: str) -> None:
    assert parse_form_mode(text) == expected


def test_another_mode_is_refused_naming_both_values() -> None:
    with pytest.raises(FormModeError, match="page, modal"):
        parse_form_mode("dialog")


def test_a_bad_mode_is_refused_before_anything_is_written(project: Path) -> None:
    result = _run(
        "add-frontend-crud",
        "shop",
        "Tag",
        "--form-mode",
        "dialog",
        "--path",
        str(project),
        ok=False,
    )

    assert "page, modal" in " ".join(result.output.split())
    assert not (project / "frontend/src/pages/tags").exists()
    assert not (project / "frontend/src/models/tags.ts").exists()


# --- page mode is what it was --------------------------------------------------------


def test_the_default_is_page_mode_with_four_pages_and_routes(project: Path) -> None:
    _run("add-frontend-crud", "shop", "Tag", "--path", str(project))

    assert _pages(project, "tags") == {
        "ListView.vue",
        "DetailView.vue",
        "CreateView.vue",
        "EditView.vue",
    }
    assert "formMode: 'page'" in _config(project, "tags")
    router = _router(project)
    assert all(
        f"name: 'tags-{n}'" in router for n in ("list", "create", "detail", "edit")
    )
    assert "CrudFormModal" not in _page(project, "tags", "ListView.vue")
    assert "router.push({ name: 'tags-create' })" in _page(
        project, "tags", "ListView.vue"
    )


# --- modal mode ----------------------------------------------------------------------


def test_modal_mode_has_list_and_detail_but_no_create_or_edit(project: Path) -> None:
    _run(
        "add-frontend-crud",
        "shop",
        "Tag",
        "--form-mode",
        "modal",
        "--path",
        str(project),
    )

    assert _pages(project, "tags") == {"ListView.vue", "DetailView.vue"}
    assert "formMode: 'modal'" in _config(project, "tags")
    router = _router(project)
    assert "name: 'tags-list'" in router and "name: 'tags-detail'" in router
    assert "tags-create" not in router and "tags-edit" not in router


def test_the_modal_pages_open_the_dialog_and_refresh_afterwards(project: Path) -> None:
    _run(
        "add-frontend-crud",
        "shop",
        "Tag",
        "--form-mode",
        "modal",
        "--path",
        str(project),
    )

    listing = _page(project, "tags", "ListView.vue")
    assert '<CrudFormModal v-model:open="creating"' in listing
    assert '@create="creating = true"' in listing and "list?.reload()" in listing
    detail = _page(project, "tags", "DetailView.vue")
    assert '<CrudFormModal v-model:open="editing"' in detail
    assert '@edit="editing = true"' in detail and "detail?.reload()" in detail
    assert len(listing.splitlines()) <= 30 and len(detail.splitlines()) <= 30


def test_pages_and_modal_models_live_side_by_side(project: Path) -> None:
    _run("add-frontend-crud", "shop", "Category", "--path", str(project))
    _run(
        "add-frontend-crud",
        "shop",
        "Tag",
        "--form-mode",
        "modal",
        "--path",
        str(project),
    )

    router = _router(project)
    assert "categories-create" in router and "categories-edit" in router
    assert "tags-create" not in router
    assert "CreateView.vue" in {
        p.name for p in (project / "frontend/src/pages/categories").glob("*.vue")
    }


def test_the_dialog_titles_and_message_are_in_both_languages(project: Path) -> None:
    for code, saved in (("en", "Saved"), ("de", "Gespeichert")):
        data = json.loads(
            (project / f"frontend/src/locales/{code}.json").read_text(encoding="utf-8")
        )
        assert data["crud"]["saved"] == saved


# --- switching with --force ----------------------------------------------------------


def test_switching_to_modal_removes_the_form_pages_and_routes_and_says_so(
    project: Path,
) -> None:
    _run("add-frontend-crud", "shop", "Tag", "--path", str(project))

    result = _run(
        "add-frontend-crud",
        "shop",
        "Tag",
        "--form-mode",
        "modal",
        "--force",
        "--path",
        str(project),
    )

    assert _pages(project, "tags") == {"ListView.vue", "DetailView.vue"}
    assert "tags-create" not in _router(project)
    assert "Removed" in result.output and "CreateView.vue" in " ".join(
        result.output.split()
    )


def test_switching_back_to_page_creates_them_again(project: Path) -> None:
    _run(
        "add-frontend-crud",
        "shop",
        "Tag",
        "--form-mode",
        "modal",
        "--path",
        str(project),
    )

    _run(
        "add-frontend-crud",
        "shop",
        "Tag",
        "--form-mode",
        "page",
        "--force",
        "--path",
        str(project),
    )

    assert "EditView.vue" in _pages(project, "tags")
    assert "tags-edit" in _router(project)


def test_switching_one_model_leaves_the_others_alone(project: Path) -> None:
    _run("add-frontend-crud", "shop", "Category", "--path", str(project))
    _run("add-frontend-crud", "shop", "Tag", "--path", str(project))
    before = _page(project, "categories", "CreateView.vue")

    _run(
        "add-frontend-crud",
        "shop",
        "Tag",
        "--form-mode",
        "modal",
        "--force",
        "--path",
        str(project),
    )

    assert _page(project, "categories", "CreateView.vue") == before
    assert "categories-create" in _router(project)


def test_a_dry_run_lists_the_removals_and_changes_nothing(project: Path) -> None:
    _run("add-frontend-crud", "shop", "Tag", "--path", str(project))

    result = _run(
        "add-frontend-crud",
        "shop",
        "Tag",
        "--form-mode",
        "modal",
        "--force",
        "--dry-run",
        "--path",
        str(project),
    )

    assert "CreateView.vue" in result.output
    assert "CreateView.vue" in _pages(project, "tags")


# --- every model at once -------------------------------------------------------------


def test_add_frontend_with_crud_applies_the_mode_to_every_model(project: Path) -> None:
    _run(
        "add-frontend", "--no-register", "--crud", "--form-mode", "modal", "--force", "--locale", "en,de",
        "--path", str(project),
    )  # fmt: skip

    for plural in ("categories", "tags"):
        assert _pages(project, plural) == {"ListView.vue", "DetailView.vue"}
        assert "formMode: 'modal'" in _config(project, plural)
