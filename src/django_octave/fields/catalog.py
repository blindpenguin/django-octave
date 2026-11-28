"""The field types a model can declare, as data.

The parser and the code generator are the authority on what is accepted; this table
describes it for callers that cannot read the code (the ``list_field_types`` tool).
``tests/fields/test_catalog.py`` ties each row to the parser and the generator, so the
table cannot drift from them.
"""

from __future__ import annotations

from dataclasses import dataclass

from django_octave.fields.parser import ON_DELETE_CHOICES

SYNTAX = (
    "name:type[:option[=value]...] — for example title:char:max=200:unique. "
    "An option without a value is true (null, blank, unique). A default value cannot "
    "contain ':'. Names are snake_case."
)

COMMON_OPTIONS: dict[str, str] = {
    "null": "Allow NULL in the database (true/false).",
    "blank": "Allow an empty value in forms and the API (true/false).",
    "unique": "Enforce uniqueness (true/false).",
    "default": "Default value, written as a literal for the type.",
}


@dataclass(frozen=True, slots=True)
class FieldTypeInfo:
    name: str
    django_field: str
    summary: str
    example: str
    options: dict[str, str]
    """Options this type adds to the common ones."""
    required: tuple[str, ...] = ()
    """Options that must be given."""


_RELATION_OPTIONS = {
    "to": "Target model: Model (same app) or app_label.Model. Required.",
    "related_name": "Reverse accessor name, or '+' for none.",
}
_ON_DELETE = {
    "on_delete": "One of: "
    + ", ".join(sorted(ON_DELETE_CHOICES))
    + " (default cascade).",
}

FIELD_TYPES: tuple[FieldTypeInfo, ...] = (
    FieldTypeInfo(
        "char",
        "models.CharField",
        "Short text.",
        "title:char:max=200",
        {"max": "Maximum length (default 255)."},
    ),
    FieldTypeInfo("text", "models.TextField", "Long text.", "body:text", {}),
    FieldTypeInfo("int", "models.IntegerField", "Integer.", "views:int:default=0", {}),
    FieldTypeInfo(
        "bool",
        "models.BooleanField",
        "True or false.",
        "published:bool:default=false",
        {},
    ),
    FieldTypeInfo(
        "decimal",
        "models.DecimalField",
        "Fixed-point number.",
        "price:decimal:max_digits=8:decimal_places=2",
        {
            "max_digits": "Total digits (default 10).",
            "decimal_places": "Digits after the point (default 2).",
        },
    ),
    FieldTypeInfo("date", "models.DateField", "Calendar date.", "born:date:null", {}),
    FieldTypeInfo(
        "datetime",
        "models.DateTimeField",
        "Date and time.",
        "published_at:datetime:null",
        {},
    ),
    FieldTypeInfo(
        "email", "models.EmailField", "Email address.", "contact:email:unique", {}
    ),
    FieldTypeInfo("url", "models.URLField", "URL.", "site:url:blank", {}),
    FieldTypeInfo("slug", "models.SlugField", "URL slug.", "slug:slug:unique", {}),
    FieldTypeInfo("uuid", "models.UUIDField", "UUID.", "ref:uuid", {}),
    FieldTypeInfo(
        "fk",
        "models.ForeignKey",
        "Many-to-one relation.",
        "author:fk:to=Author",
        {**_RELATION_OPTIONS, **_ON_DELETE},
        ("to",),
    ),
    FieldTypeInfo(
        "o2o",
        "models.OneToOneField",
        "One-to-one relation.",
        "profile:o2o:to=users.User",
        {**_RELATION_OPTIONS, **_ON_DELETE},
        ("to",),
    ),
    FieldTypeInfo(
        "m2m",
        "models.ManyToManyField",
        "Many-to-many relation.",
        "tags:m2m:to=Tag",
        dict(_RELATION_OPTIONS),
        ("to",),
    ),
)
