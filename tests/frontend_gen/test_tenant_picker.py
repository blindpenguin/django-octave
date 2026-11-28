"""The SPA tenant picker is generated for multitenancy projects only."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from django_octave.frontend_gen.setup import render_frontend

TENANT_FILES = ("id.ts", "store.ts", "TenantPicker.vue", "TenantGate.vue")


def _render(tmp_path: Path, *, use_multitenancy: bool) -> Path:
    target = tmp_path / "frontend"
    render_frontend(
        target,
        project_name="Demo",
        project_slug="demo",
        locales=["en", "de"],
        use_multitenancy=use_multitenancy,
    )
    return target / "src"


def _text(src: Path, relative: str) -> str:
    return (src / relative).read_text(encoding="utf-8")


@pytest.mark.parametrize("name", TENANT_FILES)
def test_tenant_files_exist_with_multitenancy(tmp_path: Path, name: str) -> None:
    src = _render(tmp_path, use_multitenancy=True)

    assert (src / "tenant" / name).is_file()


def test_tenant_files_are_absent_without_multitenancy(tmp_path: Path) -> None:
    src = _render(tmp_path, use_multitenancy=False)

    assert not (src / "tenant").exists()


def test_client_sends_the_tenant_header_except_for_auth_and_tenant_calls(
    tmp_path: Path,
) -> None:
    client = _text(_render(tmp_path, use_multitenancy=True), "api/client.ts")

    assert "headers.set('X-Tenant-ID', tenant)" in client
    assert "!path.startsWith('/api/auth/')" in client
    assert "!path.startsWith('/api/tenants/')" in client
    assert (
        "A valid X-Tenant-ID header is required." in client
    )  # matches the server text
    assert "clearTenantId()" in client


def test_client_has_no_tenant_code_without_multitenancy(tmp_path: Path) -> None:
    src = _render(tmp_path, use_multitenancy=False)

    for relative in ("api/client.ts", "auth/useAuth.ts", "layouts/AppLayout.vue"):
        assert "tenant" not in _text(src, relative).lower(), relative


def test_the_server_detail_the_client_matches_is_the_one_the_project_sends() -> None:
    from django_octave.frontend_gen.setup import FRONTEND_TEMPLATES_ROOT

    tenancy = (
        FRONTEND_TEMPLATES_ROOT.parent / "project" / "apps" / "core" / "tenancy.py.j2"
    ).read_text(encoding="utf-8")
    client = (FRONTEND_TEMPLATES_ROOT / "src" / "api" / "client.ts.j2").read_text(
        encoding="utf-8"
    )

    assert 'default_detail = "A valid X-Tenant-ID header is required."' in tenancy
    assert "A valid X-Tenant-ID header is required." in client


def test_layout_shows_the_picker_and_gates_the_pages_with_multitenancy(
    tmp_path: Path,
) -> None:
    layout = _text(_render(tmp_path, use_multitenancy=True), "layouts/AppLayout.vue")

    assert "<TenantPicker />" in layout
    assert '<RouterView v-if="tenantId" :key="tenantId" />' in layout
    assert "<TenantGate v-else />" in layout
    assert "onMounted(loadTenants)" in layout


def test_logout_forgets_the_tenant(tmp_path: Path) -> None:
    auth = _text(_render(tmp_path, use_multitenancy=True), "auth/useAuth.ts")

    assert "clearTenantId()" in auth


def test_tenant_texts_exist_in_both_languages_with_the_same_keys(
    tmp_path: Path,
) -> None:
    src = _render(tmp_path, use_multitenancy=True)

    en = json.loads(_text(src, "locales/en.json"))["tenant"]
    de = json.loads(_text(src, "locales/de.json"))["tenant"]

    assert set(en) == set(de)
    assert {"choose", "none", "loadFailed", "retry", "switch"} <= set(en)


def test_tenant_components_only_use_keys_that_exist(tmp_path: Path) -> None:
    import re

    src = _render(tmp_path, use_multitenancy=True)
    texts = json.loads(_text(src, "locales/en.json"))["tenant"]
    used = {
        key
        for name in ("TenantPicker.vue", "TenantGate.vue")
        for key in re.findall(r"t\('tenant\.(\w+)'\)", _text(src, f"tenant/{name}"))
    }

    assert used
    assert used <= set(texts)
