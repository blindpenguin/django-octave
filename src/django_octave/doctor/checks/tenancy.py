"""Multitenancy: the tenant is bound by ``TenantScopedMixin`` on every tenant-aware viewset."""

from __future__ import annotations

from django_octave.doctor.catalog import finding
from django_octave.doctor.facts import Facts
from django_octave.doctor.files import ProjectFiles
from django_octave.doctor.findings import Finding
from django_octave.doctor.readers import ClassInfo, classes, is_viewset

MIXIN = "TenantScopedMixin"
TENANT_MODEL = "TenantAwareModel"


def _effective_bases(info: ClassInfo, local: dict[str, ClassInfo]) -> list[str]:
    """The bases of ``info`` with bases of classes of the same file spelled out in place."""
    bases: list[str] = []
    for base in info.bases:
        parent = local.get(base)
        if parent is not None and parent.name != info.name:
            bases.extend(_effective_bases(parent, local))
        else:
            bases.append(base)
    return bases


def _mixin_before_viewset(bases: list[str]) -> bool:
    if MIXIN not in bases:
        return False
    viewset_positions = [i for i, base in enumerate(bases) if base.endswith("ViewSet")]
    return not viewset_positions or bases.index(MIXIN) < min(viewset_positions)


def _viewsets(files: ProjectFiles, facts: Facts) -> list[Finding]:
    found: list[Finding] = []
    for app in facts.domain_apps:
        models_module = files.module(f"apps/{app}/models.py")
        views_module = files.module(f"apps/{app}/views.py")
        if models_module is None or views_module is None:
            continue
        tenant_models = {
            m.name for m in classes(models_module) if TENANT_MODEL in m.bases
        }
        views = classes(views_module)
        local = {v.name: v for v in views}
        for view in views:
            if not is_viewset(view) or view.queryset_model not in tenant_models:
                continue
            if not _mixin_before_viewset(_effective_bases(view, local)):
                found.append(
                    finding(
                        "tenancy.viewset-without-mixin",
                        f"apps/{app}/views.py",
                        f"{view.name} serves the tenant-aware model {view.queryset_model} "
                        f"without {MIXIN} before its ViewSet base",
                        viewset=view.name,
                    )
                )
    return found


def check(files: ProjectFiles, facts: Facts) -> list[Finding]:
    if not facts.use_multitenancy:
        return []
    found: list[Finding] = []
    middleware = files.text("apps/core/middleware.py") or ""
    if "TenantMiddleware" in middleware:
        found.append(
            finding(
                "tenancy.legacy-middleware",
                "apps/core/middleware.py",
                "the tenant is bound in middleware, which runs before JWT authentication",
            )
        )
    elif not files.is_file("apps/core/tenancy.py"):
        found.append(
            finding(
                "tenancy.module-missing",
                "apps/core/tenancy.py",
                "this multitenancy project has no apps/core/tenancy.py",
            )
        )
    return [*found, *_viewsets(files, facts)]
