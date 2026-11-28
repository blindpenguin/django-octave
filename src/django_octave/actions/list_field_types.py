"""``list_field_types``: the field types and options a model declaration accepts."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from django_octave.actions.base import Query
from django_octave.fields.catalog import COMMON_OPTIONS, FIELD_TYPES, SYNTAX


@dataclass(frozen=True, slots=True)
class ListFieldTypesArgs:
    """No arguments."""


def run(_args: ListFieldTypesArgs) -> Mapping[str, object]:
    return {
        "syntax": SYNTAX,
        "common_options": dict(COMMON_OPTIONS),
        "types": [
            {
                "type": info.name,
                "django_field": info.django_field,
                "summary": info.summary,
                "example": info.example,
                "options": dict(info.options),
                "required_options": list(info.required),
            }
            for info in FIELD_TYPES
        ],
    }


QUERY = Query(
    name="list_field_types",
    summary=(
        "List the field types and options accepted in model field declarations "
        "(name:type[:options]), with an example of each."
    ),
    args=ListFieldTypesArgs,
    run=run,
)
