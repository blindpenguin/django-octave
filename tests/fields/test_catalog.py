"""The field-type catalog must describe exactly what the parser and generator accept."""

from __future__ import annotations

import pytest

from django_octave.fields.catalog import COMMON_OPTIONS, FIELD_TYPES, SYNTAX
from django_octave.fields.codegen import _RELATION_CTOR, _TYPE_MAP
from django_octave.fields.parser import (
    ALLOWED_TYPES,
    ON_DELETE_CHOICES,
    FieldParseError,
    parse_field,
)

# A value each option accepts; only used to check that the parser knows the option.
SAMPLE_VALUES = {
    "null": "true",
    "blank": "true",
    "unique": "true",
    "default": "1",
    "max": "10",
    "max_digits": "8",
    "decimal_places": "2",
    "to": "Author",
    "related_name": "+",
    "on_delete": "cascade",
}
BY_NAME = {info.name: info for info in FIELD_TYPES}


def test_the_catalog_covers_exactly_the_types_the_parser_allows() -> None:
    assert set(BY_NAME) == ALLOWED_TYPES
    assert len(FIELD_TYPES) == len(BY_NAME)


@pytest.mark.parametrize("name", sorted(ALLOWED_TYPES))
def test_the_django_class_is_the_one_the_generator_writes(name: str) -> None:
    classes = {**_TYPE_MAP, **_RELATION_CTOR}  # relations have their own table

    assert BY_NAME[name].django_field == classes[name]


@pytest.mark.parametrize("name", sorted(ALLOWED_TYPES))
def test_every_example_parses_and_has_its_own_type(name: str) -> None:
    spec = parse_field(BY_NAME[name].example)

    assert spec.type_key == name


@pytest.mark.parametrize("name", sorted(ALLOWED_TYPES))
def test_every_option_listed_for_a_type_is_known_to_the_parser(name: str) -> None:
    info = BY_NAME[name]
    needs_target = ":to=Author" if name in {"fk", "o2o", "m2m"} else ""
    needs_digits = ":max_digits=8:decimal_places=2" if name == "decimal" else ""

    for option in (*COMMON_OPTIONS, *info.options):
        raw = f"f:{name}{needs_target}{needs_digits}:{option}={SAMPLE_VALUES[option]}"
        try:
            parse_field(raw)
        except FieldParseError as exc:
            # A value the type does not accept is fine; an option the parser does not
            # know, or one it rejects for this type, is not.
            assert "Unknown field option" not in str(exc), (raw, str(exc))
            assert "is only valid for" not in str(exc), (raw, str(exc))


def test_an_option_the_parser_does_not_know_is_rejected_so_the_check_above_means_something() -> (
    None
):
    with pytest.raises(FieldParseError, match="Unknown field option"):
        parse_field("f:char:bogus=1")


@pytest.mark.parametrize("name", ["fk", "o2o", "m2m"])
def test_relations_require_a_target(name: str) -> None:
    assert BY_NAME[name].required == ("to",)
    with pytest.raises(FieldParseError, match="require"):
        parse_field(f"f:{name}")


@pytest.mark.parametrize("name", sorted(ALLOWED_TYPES - {"fk", "o2o", "m2m"}))
def test_only_relations_have_required_options(name: str) -> None:
    assert BY_NAME[name].required == ()


def test_options_that_only_some_types_accept_are_listed_only_on_those_types() -> None:
    for name, info in BY_NAME.items():
        assert ("max" in info.options) == (name == "char")
        assert ("max_digits" in info.options) == (name == "decimal")
        assert ("to" in info.options) == (name in {"fk", "o2o", "m2m"})
        assert ("on_delete" in info.options) == (name in {"fk", "o2o"})


def test_the_on_delete_description_lists_every_choice() -> None:
    text = BY_NAME["fk"].options["on_delete"]

    assert all(choice in text for choice in ON_DELETE_CHOICES)


def test_the_syntax_text_matches_how_the_parser_reads_a_declaration() -> None:
    assert "name:type" in SYNTAX
    assert parse_field("title:char:max=200:unique").unique is True
