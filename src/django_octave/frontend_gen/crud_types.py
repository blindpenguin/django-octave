"""Shared types for frontend CRUD generation."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

CrudFieldKind = Literal[
    "string",
    "text",
    "number",
    "boolean",
    "decimal",
    "date",
    "datetime",
    "email",
    "slug",
    "fk",
    "readonly",
]


@dataclass(frozen=True, slots=True)
class CrudField:
    """One form/table field for generated CRUD pages."""

    name: str
    kind: CrudFieldKind
    required: bool = True
    related_plural: str | None = None
    related_label_field: str | None = None
    related_app: str | None = None
    related_model: str | None = None


@dataclass(frozen=True, slots=True)
class CrudFilter:
    """One filter of a generated list page, derived from the viewset's ``filterset_fields``."""

    key: str
    label: str
    kind: Literal["single", "multi"]
    param: str
    """API query parameter: ``status``, or ``category__in`` for several values."""
    options: tuple[tuple[str, str], ...] = ()
    """Fixed ``(value, label)`` options (booleans); empty for a relation."""
    related_plural: str | None = None
    related_label_field: str | None = None


@dataclass(frozen=True, slots=True)
class ResourceSpec:
    """A ModelViewSet-backed API resource discoverable for CRUD pages."""

    app_name: str
    model_name: str
    model_snake: str
    model_plural: str
    api_collection: str
    viewset_name: str
    label_field: str = "id"
    fields: tuple[CrudField, ...] = field(default_factory=tuple)
    skip_reason: str | None = None
    """If set, resource was found but should be soft-skipped for generation."""

    owner_field: str | None = None
    """Owner attribute of an owner-scoped viewset (``owner_field = "..."``); read-only in the SPA."""

    filterset_fields: tuple[tuple[str, tuple[str, ...]], ...] = ()
    """``(field, lookups)`` read from the viewset's ``filterset_fields`` (list or dict form)."""

    search_fields: tuple[str, ...] = ()
    ordering_fields: tuple[str, ...] = ()

    filters: tuple[CrudFilter, ...] = ()
    """Filters derived by ``enrich_resource``."""

    sorts: tuple[tuple[str, str], ...] = ()
    """``(ordering value, label)`` pairs, both directions per ordering field."""

    search: bool = False
    """The viewset has ``search_fields``, so the list shows a search box."""
