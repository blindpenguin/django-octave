"""Frontend: the shared library is current and, with multitenancy, the SPA knows tenants."""

from __future__ import annotations

import re

from django_octave.doctor.catalog import finding
from django_octave.doctor.facts import Facts
from django_octave.doctor.files import ProjectFiles
from django_octave.doctor.findings import Finding
from django_octave.frontend_gen.crud_lib import packaged_version

_HEADER = re.compile(r"django-octave:lib (\d+)")
LIB = "frontend/src/lib"


def installed_lib_version(files: ProjectFiles) -> int | None:
    """The highest ``django-octave:lib <n>`` header in the first lines of the library files."""
    versions: list[int] = []
    for name in files.listing(LIB):
        text = files.text(f"{LIB}/{name}")
        if text is None:
            continue
        match = _HEADER.search("\n".join(text.splitlines()[:3]))
        if match:
            versions.append(int(match.group(1)))
    return max(versions, default=None)


def check(files: ProjectFiles, facts: Facts) -> list[Finding]:
    if not facts.has_frontend:
        return []
    found: list[Finding] = []
    if files.is_dir(LIB) and files.listing(LIB):
        installed = installed_lib_version(files)
        shipped = packaged_version()
        if installed is None or installed < shipped:
            shown = "unknown" if installed is None else str(installed)
            found.append(
                finding(
                    "frontend.lib-outdated",
                    LIB,
                    f"{LIB} is library version {shown}; this django-octave ships {shipped}",
                )
            )
    if facts.use_multitenancy:
        client = files.text("frontend/src/api/client.ts")
        if client is not None and "X-Tenant-ID" not in client:
            found.append(
                finding(
                    "frontend.client-no-tenant",
                    "frontend/src/api/client.ts",
                    "the API client does not send X-Tenant-ID, so tenant endpoints answer 403",
                )
            )
        auth_api = files.text("apps/users/auth_api.py")
        if auth_api is not None and "class TenantListView" not in auth_api:
            found.append(
                finding(
                    "frontend.no-tenant-list",
                    "apps/users/auth_api.py",
                    "there is no GET /api/tenants/ for the SPA's tenant picker",
                )
            )
    return found
