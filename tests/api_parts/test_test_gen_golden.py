"""Golden text of every generated test/factory file.

The files in ``golden/`` were recorded from the string-building version of
``test_gen`` before its text moved into templates (spec ``test-gen-templates``).
A change to generated test text must show up here as a reviewed golden diff.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from django_octave.api_parts.test_gen import (
    build_api_test_source,
    build_model_factory_source,
    build_model_test_source,
    build_tenant_factory_source,
    build_user_factory_source,
    ensure_test_fixtures,
)
from django_octave.inspect.model_fields import ModelFieldInfo, RelationInfo

GOLDEN_DIR = Path(__file__).parent / "golden"

ALL_KINDS = {
    "id": "AutoField",
    "title": "CharField",
    "code": "CharField",
    "slug": "SlugField",
    "body": "TextField",
    "contact": "EmailField",
    "published": "BooleanField",
    "count": "IntegerField",
    "rank": "PositiveIntegerField",
    "small": "SmallIntegerField",
    "big": "BigIntegerField",
    "ref": "UUIDField",
    "day": "DateField",
    "moment": "DateTimeField",
    "at": "TimeField",
    "price": "DecimalField",
    "ratio": "FloatField",
    "homepage": "URLField",
    "tags": "ManyToManyField",
    "attachment": "FileField",
    "picture": "ImageField",
    "extra": "JSONField",
    "raw": "BinaryField",
    "created_at": "DateTimeField",
    "updated_at": "DateTimeField",
}


def _factory(
    fields: dict[str, str],
    relations: dict[str, RelationInfo] | None = None,
    *,
    tenant: bool = False,
    app_name: str = "blog",
) -> str:
    info = ModelFieldInfo(
        model_name="Post",
        fields=fields,
        relations=relations or {},
        has_tenant_aware=tenant,
    )
    return build_model_factory_source(app_name=app_name, model_name="Post", info=info)


def _api(**kwargs: object) -> str:
    return build_api_test_source(app_name="notes", model_name="Note", **kwargs)  # type: ignore[arg-type]


def _fixtures(
    initial: str | None,
    *,
    multitenancy: bool = False,
    twice: bool = False,
) -> Callable[[Path], str]:
    def run(tmp_path: Path) -> str:
        path = tmp_path / "conftest.py"
        if initial is not None:
            path.write_text(initial, encoding="utf-8")
        changed = ensure_test_fixtures(path, use_multitenancy=multitenancy)
        out = f"changed={changed}\n"
        if twice:
            out += f"second_run_changed={ensure_test_fixtures(path, use_multitenancy=multitenancy)}\n"
        return out + "---\n" + path.read_text(encoding="utf-8")

    return run


FK_USER = {"author": "ForeignKey"}
FK_MIXED = {
    "author": "ForeignKey",
    "owner": "ForeignKey",
    "category": "ForeignKey",
    "product": "OneToOneField",
    "labels": "ManyToManyField",
}

CASES: dict[str, Callable[[Path], str]] = {
    "factory_no_fields": lambda _: _factory({}),
    "factory_all_kinds": lambda _: _factory(ALL_KINDS),
    "factory_fk_to_user": lambda _: _factory(
        FK_USER, {"author": RelationInfo(kind="fk", to="User")}
    ),
    "factory_fk_mixed": lambda _: _factory(
        FK_MIXED,
        {
            "author": RelationInfo(kind="fk", to="settings.AUTH_USER_MODEL"),
            "owner": RelationInfo(kind="fk", to=None),
            "category": RelationInfo(kind="fk", to="Category"),
            "product": RelationInfo(kind="o2o", to="shop.Product"),
            "labels": RelationInfo(kind="m2m", to="Label"),
        },
    ),
    "factory_fk_unresolved_app": lambda _: _factory(
        {"category": "ForeignKey"},
        {"category": RelationInfo(kind="fk", to="Category")},
        app_name="",
    ),
    "factory_tenant": lambda _: _factory({"name": "CharField"}, tenant=True),
    "factory_tenant_only": lambda _: _factory({}, tenant=True),
    "tenant_factory": lambda _: build_tenant_factory_source(),
    "user_factory": lambda _: build_user_factory_source(),
    "model_test": lambda _: build_model_test_source(
        app_name="notes", model_name="Note"
    ),
    "api_plain": lambda _: _api(),
    "api_anonymous": lambda _: _api(anonymous_list_ok=True),
    "api_tenant": lambda _: _api(tenant_aware=True),
    "api_tenant_anonymous": lambda _: _api(tenant_aware=True, anonymous_list_ok=True),
    "api_owner": lambda _: _api(owner_field="owner"),
    "api_owner_anonymous": lambda _: _api(owner_field="owner", anonymous_list_ok=True),
    "api_owner_tenant": lambda _: _api(tenant_aware=True, owner_field="owner"),
    "api_owner_kw_plain": lambda _: _api(owner_kw="author=user"),
    "api_owner_kw_tenant": lambda _: _api(tenant_aware=True, owner_kw="author=user"),
    "api_owner_field_beats_kw": lambda _: _api(
        owner_field="created_by", owner_kw="assignee=user"
    ),
    "fixtures_no_conftest": _fixtures(None),
    "fixtures_no_conftest_tenant": _fixtures(None, multitenancy=True),
    "fixtures_without_pytest_import": _fixtures("X = 1\n"),
    "fixtures_idempotent": _fixtures("import pytest\n", twice=True),
    "fixtures_tenant_added_later": _fixtures(
        '"""Pytest configuration."""\n\nimport pytest\n\n\n@pytest.fixture\n'
        "def api_client():\n    return None\n\n\n@pytest.fixture\ndef user(db):\n"
        "    return None\n\n\n@pytest.fixture\ndef auth_client(user):\n    return None\n",
        multitenancy=True,
    ),
}


@pytest.mark.parametrize("case", sorted(CASES))
def test_generated_text_matches_the_recorded_golden(case: str, tmp_path: Path) -> None:
    expected = (GOLDEN_DIR / f"{case}.txt").read_text(encoding="utf-8")

    assert CASES[case](tmp_path) == expected


def test_every_golden_file_has_a_case() -> None:
    recorded = {path.stem for path in GOLDEN_DIR.glob("*.txt")}

    assert recorded == set(CASES)
