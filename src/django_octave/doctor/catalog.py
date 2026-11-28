"""Every finding code the doctor can raise, with its severity and what to do about it.

One place, so the report, the documentation and the tests cannot disagree about a code.
A hint may use ``{placeholders}``, filled from the keyword arguments of :func:`finding`.
"""

from __future__ import annotations

from dataclasses import dataclass

from django_octave.doctor.findings import Finding, Severity


@dataclass(frozen=True, slots=True)
class CodeInfo:
    severity: Severity
    hint: str


_E, _W, _I = Severity.ERROR, Severity.WARNING, Severity.INFO

CATALOG: dict[str, CodeInfo] = {
    # layout
    "layout.missing": CodeInfo(
        _E, "Is this the project root? Generate one with `django-octave new`."
    ),
    # marker
    "marker.missing": CodeInfo(
        _W,
        "The project was generated before `.octave.toml` existed. Commands work without "
        "it; backfilling it is planned with `upgrade-templates`.",
    ),
    "marker.invalid": CodeInfo(
        _E,
        "Fix the file as the message says, or delete it (commands then run without it).",
    ),
    "marker.newer": CodeInfo(_E, "Upgrade django-octave and run the check again."),
    "marker.multitenancy-drift": CodeInfo(
        _W,
        "Correct `multitenancy` in `.octave.toml` or the tenancy files, whichever is wrong.",
    ),
    "marker.frontend-drift": CodeInfo(
        _W,
        "Run `django-octave add-frontend` to create the frontend, or correct `frontend` "
        "in `.octave.toml`.",
    ),
    "marker.celery-drift": CodeInfo(
        _W,
        "Run `django-octave add-celery` to create the Celery files, or correct `celery` "
        "in `.octave.toml`.",
    ),
    # apps
    "apps.not-installed": CodeInfo(
        _E, 'Add "apps.{app}" to INSTALLED_APPS in config/settings/base.py.'
    ),
    "apps.stale-entry": CodeInfo(
        _E, 'Remove "apps.{app}" from INSTALLED_APPS, or restore apps/{app}/.'
    ),
    "apps.urls-not-included": CodeInfo(
        _W,
        'Add path("api/", include("apps.{app}.urls")) to urlpatterns in config/urls.py.',
    ),
    "apps.urls-missing-module": CodeInfo(
        _E, "Create apps/{app}/urls.py or remove the include from config/urls.py."
    ),
    "apps.stub-missing": CodeInfo(
        _W,
        "Create {file}; `django-octave add {app} --force` rewrites the app's stubs "
        "(it replaces the files it writes, so commit first).",
    ),
    "apps.settings-unreadable": CodeInfo(
        _I,
        "INSTALLED_APPS is not a plain list or tuple, so the app checks that need it were "
        "skipped.",
    ),
    "apps.urls-unreadable": CodeInfo(
        _I,
        "urlpatterns is not a plain list, so the checks of included apps were skipped.",
    ),
    # api
    "api.model-without-serializer": CodeInfo(
        _I, "Run `django-octave add-serializer {app} {model}` if it should have an API."
    ),
    "api.serializer-without-viewset": CodeInfo(
        _I, "Run `django-octave add-viewset {app} {model}` if it should have an API."
    ),
    # tenancy
    "tenancy.legacy-middleware": CodeInfo(
        _E,
        "Upgrade as described in docs/concepts/multitenancy.md#upgrading-an-existing-project.",
    ),
    "tenancy.module-missing": CodeInfo(
        _E,
        "Add apps/core/tenancy.py as described in "
        "docs/concepts/multitenancy.md#upgrading-an-existing-project.",
    ),
    "tenancy.viewset-without-mixin": CodeInfo(
        _E,
        "Put TenantScopedMixin before ModelViewSet in the bases of {viewset} "
        "(from apps.core.tenancy import TenantScopedMixin).",
    ),
    # frontend
    "frontend.lib-outdated": CodeInfo(
        _W,
        "Compare frontend/src/lib with the packaged library and merge what you want; "
        "django-octave never overwrites it.",
    ),
    "frontend.client-no-tenant": CodeInfo(
        _W,
        "Run `django-octave add-frontend --force` (it regenerates frontend/; commit first) "
        "or add the X-Tenant-ID header to src/api/client.ts yourself.",
    ),
    "frontend.no-tenant-list": CodeInfo(
        _W,
        "Run `django-octave add-frontend --force` to add GET /api/tenants/, or add "
        "TenantListView to apps/users/auth_api.py yourself.",
    ),
    # agents
    "agents.files-missing": CodeInfo(
        _W, "Run `django-octave agent-install --target {agent}`."
    ),
    # the doctor itself
    "file.unparsable": CodeInfo(
        _W, "Fix the file so it can be read; the checks that need it were skipped."
    ),
    "path.outside-project": CodeInfo(
        _W, "The doctor does not follow links out of the project; the path was skipped."
    ),
    "check.failed": CodeInfo(
        _W,
        "This check could not finish; the others ran. Please report it if it persists.",
    ),
}

AREAS: tuple[str, ...] = (
    "layout",
    "marker",
    "apps",
    "api",
    "tenancy",
    "frontend",
    "agents",
    "file",
    "path",
    "check",
)
"""The areas in the order a report prints them."""


def finding(code: str, path: str, message: str, **fields: str) -> Finding:
    """A :class:`Finding` for ``code`` with the severity and hint of the catalog."""
    info = CATALOG[code]
    return Finding(
        code=code,
        severity=info.severity,
        path=path,
        message=message,
        hint=info.hint.format(**fields) if fields else info.hint,
    )
