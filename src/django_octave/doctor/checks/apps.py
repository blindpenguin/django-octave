"""Apps: registered in settings, mounted in the URLs, with the stub files an app has."""

from __future__ import annotations

from django_octave.doctor.catalog import finding
from django_octave.doctor.facts import Facts
from django_octave.doctor.files import ProjectFiles
from django_octave.doctor.findings import Finding
from django_octave.doctor.readers import include_targets
from django_octave.project.cst_edit import (
    find_sequence,
    sequence_of,
    sequence_strings,
    string_value,
)

SETTINGS = "config/settings/base.py"
URLS = "config/urls.py"
STUBS = ("models.py", "serializers.py", "views.py", "urls.py")


def _app_of(entry: str) -> str | None:
    """``apps.blog`` and ``apps.blog.apps.BlogConfig`` are both the app ``blog``."""
    parts = entry.split(".")
    return parts[1] if len(parts) >= 2 and parts[0] == "apps" else None


def _settings(files: ProjectFiles, facts: Facts) -> list[Finding]:
    module = files.module(SETTINGS)
    if module is None:
        return []  # missing is a layout finding, unparsable a file finding
    ref = find_sequence(module, "INSTALLED_APPS")
    if ref is None:
        return [
            finding(
                "apps.settings-unreadable",
                SETTINGS,
                "INSTALLED_APPS is not a plain list or tuple",
            )
        ]
    listed = sequence_strings(module)
    entries = [
        value
        for element in sequence_of(module, ref).elements
        if (value := string_value(element.value)) is not None
    ]
    found: list[Finding] = []
    installed = {app for entry in listed if (app := _app_of(entry)) is not None}
    for app in facts.apps:
        if app not in installed:
            found.append(
                finding(
                    "apps.not-installed",
                    f"apps/{app}",
                    f"apps/{app}/ exists but apps.{app} is not in INSTALLED_APPS",
                    app=app,
                )
            )
    for entry in entries:
        app = _app_of(entry)
        if app is not None and not files.is_dir(f"apps/{app}"):
            found.append(
                finding(
                    "apps.stale-entry",
                    SETTINGS,
                    f'INSTALLED_APPS lists "{entry}" but apps/{app}/ does not exist',
                    app=app,
                )
            )
    return found


def _urls(files: ProjectFiles, facts: Facts) -> list[Finding]:
    module = files.module(URLS)
    if module is None:
        return []
    if find_sequence(module, "urlpatterns") is None:
        return [
            finding("apps.urls-unreadable", URLS, "urlpatterns is not a plain list")
        ]
    targets = include_targets(module)
    found: list[Finding] = []
    for app in facts.domain_apps:
        if files.is_file(f"apps/{app}/urls.py") and f"apps.{app}.urls" not in targets:
            found.append(
                finding(
                    "apps.urls-not-included",
                    f"apps/{app}/urls.py",
                    f'config/urls.py does not include "apps.{app}.urls"',
                    app=app,
                )
            )
    for target in sorted(targets):
        parts = target.split(".")
        if len(parts) == 3 and parts[0] == "apps" and parts[2] == "urls":
            app = parts[1]
            if not (
                files.is_file(f"apps/{app}/urls.py")
                or files.is_file(f"apps/{app}/urls/__init__.py")
            ):
                found.append(
                    finding(
                        "apps.urls-missing-module",
                        URLS,
                        f'config/urls.py includes "{target}" but apps/{app}/urls.py does not exist',
                        app=app,
                    )
                )
    return found


def _stubs(files: ProjectFiles, facts: Facts) -> list[Finding]:
    return [
        finding(
            "apps.stub-missing",
            f"apps/{app}/{name}",
            f"apps/{app}/{name} is missing",
            app=app,
            file=f"apps/{app}/{name}",
        )
        for app in facts.domain_apps
        for name in STUBS
        if not files.is_file(f"apps/{app}/{name}")
        and not files.is_dir(f"apps/{app}/{name.removesuffix('.py')}")
    ]


def check(files: ProjectFiles, facts: Facts) -> list[Finding]:
    return [*_settings(files, facts), *_urls(files, facts), *_stubs(files, facts)]
