"""List filters, search and sorts are derived from what the viewset declares."""

from __future__ import annotations

from pathlib import Path

import pytest

from django_octave.frontend_gen.crud_discover import (
    discover_app_resources,
    viewset_lists,
)
from django_octave.frontend_gen.crud_fields import enrich_resource

MODELS = """\
from django.db import models


class Category(models.Model):
    name = models.CharField(max_length=50)


class Item(models.Model):
    title = models.CharField(max_length=200)
    stock = models.IntegerField(default=0)
    active = models.BooleanField(default=True)
    category = models.ForeignKey(Category, on_delete=models.CASCADE)
"""

VIEWS = """\
from rest_framework import viewsets


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()


class ItemViewSet(viewsets.ModelViewSet):
    queryset = Item.objects.all()
    filterset_fields = {FILTERS}
    search_fields = ["title"]
    ordering_fields = ["title", "stock", "nope"]
"""

URLS = """\
router.register("categories", CategoryViewSet, basename="category")
router.register("items", ItemViewSet, basename="item")
"""

DICT_FORM = '{"category": ["exact", "in"], "active": ["exact"], "title": ["exact"]}'
LIST_FORM = '["category", "active", "title", "stock"]'


def _project(tmp_path: Path, filters: str = DICT_FORM) -> Path:
    app = tmp_path / "apps" / "shop"
    app.mkdir(parents=True)
    (app / "models.py").write_text(MODELS, encoding="utf-8")
    (app / "views.py").write_text(VIEWS.replace("{FILTERS}", filters), encoding="utf-8")
    (app / "urls.py").write_text(URLS, encoding="utf-8")
    return tmp_path


def _item(root: Path):
    specs = {s.model_name: s for s in discover_app_resources(root, "shop")}
    return specs["Item"]


def _enrich(root: Path):
    return enrich_resource(root, _item(root))


# --- reading the viewset -------------------------------------------------------------


def test_the_dict_form_gives_the_lookups_of_every_field(tmp_path: Path) -> None:
    spec = _item(_project(tmp_path))

    assert dict(spec.filterset_fields)["category"] == ("exact", "in")
    assert dict(spec.filterset_fields)["active"] == ("exact",)


def test_the_list_form_means_exact_only(tmp_path: Path) -> None:
    spec = _item(_project(tmp_path, LIST_FORM))

    assert all(lookups == ("exact",) for _, lookups in spec.filterset_fields)
    assert [n for n, _ in spec.filterset_fields] == [
        "category",
        "active",
        "title",
        "stock",
    ]


def test_search_and_ordering_fields_are_read(tmp_path: Path) -> None:
    spec = _item(_project(tmp_path))

    assert spec.search_fields == ("title",)
    assert spec.ordering_fields == ("title", "stock", "nope")


def test_a_viewset_without_the_lists_has_none(tmp_path: Path) -> None:
    root = _project(tmp_path)
    category = {s.model_name: s for s in discover_app_resources(root, "shop")}[
        "Category"
    ]

    assert (category.filterset_fields, category.search_fields) == ((), ())
    assert category.ordering_fields == ()


@pytest.mark.parametrize(
    "source",
    [
        "class V:\n    filterset_fields = SOME_CONSTANT\n",
        "class V:\n    filterset_fields = build()\n",
        "class V(:\n",
    ],
)
def test_values_that_are_not_literals_count_as_absent(source: str) -> None:
    lists = viewset_lists(source)

    assert lists.get("V", {}).get("filterset_fields") is None


# --- derived filters -----------------------------------------------------------------


def test_a_foreign_key_with_the_in_lookup_is_a_multi_filter(tmp_path: Path) -> None:
    enriched, _ = _enrich(_project(tmp_path))

    category = {f.key: f for f in enriched.filters}["category"]
    assert (category.kind, category.param) == ("multi", "category__in")
    assert category.related_plural == "categories"


def test_a_foreign_key_without_the_in_lookup_is_a_single_filter(tmp_path: Path) -> None:
    enriched, _ = _enrich(_project(tmp_path, LIST_FORM))

    category = {f.key: f for f in enriched.filters}["category"]
    assert (category.kind, category.param) == ("single", "category")


def test_a_boolean_is_a_yes_no_filter(tmp_path: Path) -> None:
    enriched, _ = _enrich(_project(tmp_path))

    active = {f.key: f for f in enriched.filters}["active"]
    assert (active.kind, active.options) == (
        "single",
        (("true", "Yes"), ("false", "No")),
    )


def test_text_gets_no_filter_and_no_warning(tmp_path: Path) -> None:
    enriched, warnings = _enrich(_project(tmp_path))

    assert "title" not in {f.key for f in enriched.filters}
    assert not any("title" in w for w in warnings)


def test_a_number_gets_no_filter_and_a_warning(tmp_path: Path) -> None:
    enriched, warnings = _enrich(_project(tmp_path, LIST_FORM))

    assert "stock" not in {f.key for f in enriched.filters}
    assert any("'stock'" in w and "no list filter" in w for w in warnings)


# --- sorts and search ----------------------------------------------------------------


def test_each_ordering_field_of_the_model_gets_both_directions(tmp_path: Path) -> None:
    enriched, _ = _enrich(_project(tmp_path))

    assert [value for value, _ in enriched.sorts] == [
        "title",
        "-title",
        "stock",
        "-stock",
    ]
    assert dict(enriched.sorts)["-title"] == "Title (Z to A)"


def test_search_is_on_when_the_viewset_has_search_fields(tmp_path: Path) -> None:
    enriched, _ = _enrich(_project(tmp_path))

    assert enriched.search is True


def test_a_viewset_without_lists_has_no_filters_sorts_or_search(tmp_path: Path) -> None:
    root = _project(tmp_path)
    category = {s.model_name: s for s in discover_app_resources(root, "shop")}[
        "Category"
    ]

    enriched, _ = enrich_resource(root, category)

    assert (enriched.filters, enriched.sorts, enriched.search) == ((), (), False)


# --- the generated model config --------------------------------------------------------


def _config_text(tmp_path: Path, filters: str = DICT_FORM) -> str:
    from django_octave.frontend_gen.crud_pages import render_crud_pages

    root = _project(tmp_path, filters)
    enriched, _ = _enrich(root)
    render_crud_pages(root / "frontend", enriched)
    return (root / "frontend" / "src" / "models" / "items.ts").read_text(
        encoding="utf-8"
    )


def test_the_config_lists_the_filters_with_their_api_parameters(tmp_path: Path) -> None:
    text = _config_text(tmp_path)

    assert "param: 'category__in'" in text and "kind: 'multi'" in text
    assert (
        "collection: '/api/categories/'"
        in text.split("filters:")[1].split("search:")[0]
    )
    assert (
        "options: [{ value: 'true', labelKey: 'common.yes' }, "
        "{ value: 'false', labelKey: 'common.no' }]" in text
    )
    assert "key: 'title'" not in text.split("filters:")[1].split("search:")[0]


def test_the_config_has_search_and_both_sort_directions(tmp_path: Path) -> None:
    text = _config_text(tmp_path)

    assert "search: true" in text
    assert "{ value: '-title' }" in text  # the text comes from the locale files


def test_a_viewset_without_lists_renders_a_config_without_controls(
    tmp_path: Path,
) -> None:
    from django_octave.frontend_gen.crud_pages import render_crud_pages

    root = _project(tmp_path)
    category = {s.model_name: s for s in discover_app_resources(root, "shop")}[
        "Category"
    ]
    enriched, _ = enrich_resource(root, category)
    render_crud_pages(root / "frontend", enriched)

    text = (root / "frontend" / "src" / "models" / "categories.ts").read_text(
        encoding="utf-8"
    )

    assert (
        "filters: [\n  ]" in text
        and "search: false" in text
        and "sorts: [\n  ]" in text
    )
