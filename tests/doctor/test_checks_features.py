"""Tenancy, frontend and agent checks."""

from __future__ import annotations

from pathlib import Path

import pytest

from django_octave.doctor import Report, diagnose
from django_octave.frontend_gen.crud_lib import packaged_version


def codes(report: Report) -> list[str]:
    return [finding.code for finding in report.findings]


def _edit(path: Path, old: str, new: str, *, everywhere: bool = False) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, (path, old)
    path.write_text(text.replace(old, new, -1 if everywhere else 1), encoding="utf-8")


# --- tenancy --------------------------------------------------------------------------------


def test_a_generated_tenant_viewset_has_the_mixin_first(make_project) -> None:
    project = make_project(multitenancy=True)

    assert "TenantScopedMixin, viewsets.ModelViewSet" in (
        project / "apps/blog/views.py"
    ).read_text(encoding="utf-8")
    assert "tenancy.viewset-without-mixin" not in codes(diagnose(project))


def test_a_tenant_viewset_without_the_mixin_is_an_error(make_project) -> None:
    project = make_project(multitenancy=True)
    _edit(
        project / "apps/blog/views.py",
        "TenantScopedMixin, viewsets.ModelViewSet",
        "viewsets.ModelViewSet",
    )

    report = diagnose(project)

    finding = next(
        f for f in report.findings if f.code == "tenancy.viewset-without-mixin"
    )
    assert finding.severity.value == "error"
    assert "BlogViewSet" in finding.message  # the starter model of `add blog`
    assert "TenantScopedMixin before ModelViewSet" in finding.hint
    assert report.ok is False


def test_a_mixin_after_the_viewset_base_is_an_error(make_project) -> None:
    project = make_project(multitenancy=True)
    _edit(
        project / "apps/blog/views.py",
        "TenantScopedMixin, viewsets.ModelViewSet",
        "viewsets.ModelViewSet, TenantScopedMixin",
    )

    assert "tenancy.viewset-without-mixin" in codes(diagnose(project))


def test_the_owner_mixin_in_front_of_the_tenant_mixin_is_fine(make_project) -> None:
    project = make_project(multitenancy=True)
    _edit(
        project / "apps/blog/views.py",
        "TenantScopedMixin, viewsets.ModelViewSet",
        "OwnerScopedMixin, TenantScopedMixin, viewsets.ModelViewSet",
    )

    assert "tenancy.viewset-without-mixin" not in codes(diagnose(project))


def test_a_mixin_inherited_from_a_local_base_viewset_counts(make_project) -> None:
    project = make_project(multitenancy=True)
    views = project / "apps/blog/views.py"
    _edit(
        views,
        "class PostViewSet(TenantScopedMixin, viewsets.ModelViewSet):",
        "class BaseViewSet(TenantScopedMixin, viewsets.ModelViewSet):\n    pass\n\n\nclass PostViewSet(BaseViewSet):",
    )

    assert "tenancy.viewset-without-mixin" not in codes(diagnose(project))


def test_a_viewset_of_a_model_that_is_not_tenant_aware_needs_no_mixin(
    make_project,
) -> None:
    project = make_project(multitenancy=True)
    _edit(
        project / "apps/blog/models.py",
        "TenantAwareModel",
        "TimeStampedModel",
        everywhere=True,
    )
    _edit(
        project / "apps/blog/views.py",
        "TenantScopedMixin, viewsets.ModelViewSet",
        "viewsets.ModelViewSet",
        everywhere=True,
    )

    assert "tenancy.viewset-without-mixin" not in codes(diagnose(project))


def test_without_multitenancy_the_tenant_checks_do_not_run(project: Path) -> None:
    found = codes(diagnose(project))

    assert not [c for c in found if c.startswith("tenancy.")]


def test_the_legacy_middleware_layout_is_an_error(make_project) -> None:
    project = make_project(multitenancy=True)
    (project / "apps/core/middleware.py").write_text(
        "class TenantMiddleware:\n    pass\n", encoding="utf-8"
    )
    (project / "apps/core/tenancy.py").unlink()

    found = codes(diagnose(project))

    assert "tenancy.legacy-middleware" in found
    assert "tenancy.module-missing" not in found  # one finding, one upgrade path


def test_a_missing_tenancy_module_is_an_error(make_project) -> None:
    project = make_project(multitenancy=True)
    (project / "apps/core/tenancy.py").unlink()

    # the tenant-aware base model still marks the project as multitenant
    assert "tenancy.module-missing" in codes(diagnose(project))


# --- frontend -------------------------------------------------------------------------------


def test_a_generated_frontend_is_current(make_project) -> None:
    assert codes(diagnose(make_project(frontend=True))) == []
    assert codes(diagnose(make_project(multitenancy=True, frontend=True))) == []


def test_an_older_library_version_is_a_warning(make_project) -> None:
    project = make_project(frontend=True)
    for path in (project / "frontend/src/lib").iterdir():
        text = path.read_text(encoding="utf-8")
        path.write_text(
            text.replace(
                f"django-octave:lib {packaged_version()}", "django-octave:lib 1"
            ),
            encoding="utf-8",
        )

    finding = next(
        f for f in diagnose(project).findings if f.code == "frontend.lib-outdated"
    )

    assert (
        f"version 1; this django-octave ships {packaged_version()}" in finding.message
    )


def test_a_library_without_version_headers_is_reported_as_unknown(make_project) -> None:
    project = make_project(frontend=True)
    for path in (project / "frontend/src/lib").iterdir():
        path.write_text("// no header\n", encoding="utf-8")

    finding = next(
        f for f in diagnose(project).findings if f.code == "frontend.lib-outdated"
    )

    assert "version unknown" in finding.message


def test_the_library_check_uses_the_same_header_as_the_generator() -> None:
    from django_octave.doctor.files import ProjectFiles
    from django_octave.frontend_gen.crud_lib import LIB_TEMPLATES_ROOT

    files = ProjectFiles(LIB_TEMPLATES_ROOT.parent)
    from django_octave.doctor.checks import frontend

    assert frontend.LIB == "frontend/src/lib"
    versions = []
    for source in LIB_TEMPLATES_ROOT.iterdir():
        text = files.text(f"frontend_lib/{source.name}")
        match = frontend._HEADER.search("\n".join((text or "").splitlines()[:3]))
        if match:
            versions.append(int(match.group(1)))
    assert max(versions) == packaged_version()


def test_a_multitenancy_client_without_the_header_is_a_warning(make_project) -> None:
    project = make_project(multitenancy=True, frontend=True)
    client = project / "frontend/src/api/client.ts"
    client.write_text(
        client.read_text("utf-8").replace("X-Tenant-ID", "X-Other"), encoding="utf-8"
    )

    found = codes(diagnose(project))

    assert "frontend.client-no-tenant" in found


def test_an_auth_api_without_the_tenant_list_is_a_warning(make_project) -> None:
    project = make_project(multitenancy=True, frontend=True)
    auth = project / "apps/users/auth_api.py"
    auth.write_text(
        auth.read_text("utf-8").replace("class TenantListView", "class Gone"),
        encoding="utf-8",
    )

    assert "frontend.no-tenant-list" in codes(diagnose(project))


def test_frontend_checks_are_skipped_without_a_frontend(project: Path) -> None:
    assert not [c for c in codes(diagnose(project)) if c.startswith("frontend.")]


# --- agents ---------------------------------------------------------------------------------


@pytest.mark.parametrize("target", ["claude", "codex", "cursor", "vibe"])
def test_a_recorded_agent_with_its_files_is_fine(
    project: Path, cli, target: str
) -> None:
    cli("agent-install", "--target", target, "--path", str(project))

    assert "agents.files-missing" not in codes(diagnose(project))


def test_a_recorded_agent_whose_files_are_gone_is_a_warning(project: Path, cli) -> None:
    cli("agent-install", "--target", "claude", "--path", str(project))
    (project / ".mcp.json").unlink()

    finding = next(
        f for f in diagnose(project).findings if f.code == "agents.files-missing"
    )

    assert finding.path == ".mcp.json"
    assert "agent-install --target claude" in finding.hint


def test_an_agent_that_is_not_recorded_is_not_checked(project: Path) -> None:
    assert "agents.files-missing" not in codes(diagnose(project))


def test_an_agent_recorded_by_a_newer_django_octave_is_ignored(project: Path) -> None:
    marker = project / ".octave.toml"
    marker.write_text(
        marker.read_text("utf-8") + '\n[agents]\ntargets = ["zed"]\n', encoding="utf-8"
    )

    assert "agents.files-missing" not in codes(diagnose(project))
