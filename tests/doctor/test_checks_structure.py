"""Layout, marker, apps and API-part checks: each code raised, and not raised on a good project."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from django_octave.doctor import Report, diagnose


def codes(report: Report) -> list[str]:
    return [finding.code for finding in report.findings]


def _edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, (path, old)
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


@pytest.mark.parametrize("multitenancy", [False, True])
def test_a_freshly_generated_project_has_no_findings(
    make_project, multitenancy: bool
) -> None:
    assert diagnose(make_project(multitenancy=multitenancy)).findings == ()


# --- layout ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "rel",
    ["manage.py", "apps/__init__.py", "config/settings/base.py", "config/urls.py"],
)
def test_a_missing_layout_file_is_an_error(project: Path, rel: str) -> None:
    (project / rel).unlink()

    report = diagnose(project)

    assert ("layout.missing", rel) in [(f.code, f.path) for f in report.findings]
    assert report.ok is False


def test_an_empty_directory_reports_every_layout_file_and_does_not_crash(
    tmp_path: Path,
) -> None:
    report = diagnose(tmp_path)

    assert codes(report).count("layout.missing") == 4
    assert "marker.missing" in codes(report)


# --- marker ---------------------------------------------------------------------------------


def test_a_missing_marker_is_a_warning(project: Path) -> None:
    (project / ".octave.toml").unlink()

    finding = next(f for f in diagnose(project).findings if f.code == "marker.missing")

    assert finding.severity.value == "warning"


def test_an_invalid_marker_is_an_error_naming_the_problem(project: Path) -> None:
    (project / ".octave.toml").write_text("schema = ", encoding="utf-8")

    finding = next(f for f in diagnose(project).findings if f.code == "marker.invalid")

    assert ".octave.toml" in finding.message


def test_a_marker_from_a_newer_generator_is_an_error(project: Path) -> None:
    path = project / ".octave.toml"
    path.write_text(
        re.sub(
            r'generator_version = ".*"',
            'generator_version = "999.0.0"',
            path.read_text("utf-8"),
        ),
        encoding="utf-8",
    )

    assert "marker.newer" in codes(diagnose(project))


@pytest.mark.parametrize(
    ("section", "key", "code"),
    [
        ("project", "multitenancy", "marker.multitenancy-drift"),
        ("features", "frontend", "marker.frontend-drift"),
        ("features", "celery", "marker.celery-drift"),
    ],
)
def test_a_marker_that_disagrees_with_the_files_is_a_warning(
    project: Path, section: str, key: str, code: str
) -> None:
    _edit(project / ".octave.toml", f"{key} = false", f"{key} = true")

    report = diagnose(project)

    assert code in codes(report)
    assert report.ok is True  # warnings do not fail without --strict


# --- apps -----------------------------------------------------------------------------------


def test_an_app_that_is_not_in_installed_apps_is_an_error(project: Path) -> None:
    _edit(project / "config/settings/base.py", '    "apps.blog",\n', "")

    finding = next(
        f for f in diagnose(project).findings if f.code == "apps.not-installed"
    )

    assert finding.path == "apps/blog"
    assert "apps.blog" in finding.hint


def test_an_app_config_path_counts_as_installed(project: Path) -> None:
    _edit(
        project / "config/settings/base.py",
        '"apps.blog"',
        '"apps.blog.apps.BlogConfig"',
    )

    assert "apps.not-installed" not in codes(diagnose(project))


def test_an_installed_apps_entry_without_a_directory_is_an_error(project: Path) -> None:
    shutil.rmtree(project / "apps" / "blog")

    assert "apps.stale-entry" in codes(diagnose(project))


def test_installed_apps_that_is_not_a_plain_list_is_one_info_and_no_app_errors(
    project: Path,
) -> None:
    settings = project / "config/settings/base.py"
    text = settings.read_text(encoding="utf-8")
    settings.write_text(
        re.sub(
            r"INSTALLED_APPS = \[.*?\n\]",
            "INSTALLED_APPS = BASE + LOCAL",
            text,
            flags=re.S,
        ),
        encoding="utf-8",
    )

    found = codes(diagnose(project))

    assert found.count("apps.settings-unreadable") == 1
    assert "apps.not-installed" not in found
    assert "apps.stale-entry" not in found


def test_an_app_whose_urls_are_not_included_is_a_warning(project: Path) -> None:
    urls = project / "config/urls.py"
    urls.write_text(
        re.sub(
            r"\s*path\([^\n]*apps\.blog\.urls[^\n]*\),?", "", urls.read_text("utf-8")
        ),
        encoding="utf-8",
    )

    assert "apps.urls-not-included" in codes(diagnose(project))


def test_an_include_of_a_missing_module_is_an_error(project: Path) -> None:
    (project / "apps/blog/urls.py").unlink()

    found = codes(diagnose(project))

    assert "apps.urls-missing-module" in found
    assert "apps.stub-missing" in found


@pytest.mark.parametrize("name", ["models.py", "serializers.py", "views.py", "urls.py"])
def test_a_missing_stub_file_is_a_warning(project: Path, name: str) -> None:
    (project / "apps/blog" / name).unlink()

    paths = [
        f.path for f in diagnose(project).findings if f.code == "apps.stub-missing"
    ]

    assert paths == [f"apps/blog/{name}"]


def test_core_and_users_do_not_need_the_domain_stubs(project: Path) -> None:
    findings = [f for f in diagnose(project).findings if f.code == "apps.stub-missing"]

    assert findings == []


def test_urlpatterns_that_is_not_a_plain_list_is_one_info(project: Path) -> None:
    (project / "config/urls.py").write_text(
        "urlpatterns = base + more\n", encoding="utf-8"
    )

    found = codes(diagnose(project))

    assert found.count("apps.urls-unreadable") == 1
    assert "apps.urls-not-included" not in found


def test_a_syntax_error_in_settings_is_one_file_finding_and_the_rest_still_runs(
    project: Path,
) -> None:
    (project / "config/settings/base.py").write_text(
        "INSTALLED_APPS = [\n", encoding="utf-8"
    )
    (project / "apps/blog/views.py").unlink()

    found = codes(diagnose(project))

    assert found.count("file.unparsable") == 1
    assert "apps.stub-missing" in found


# --- api parts ------------------------------------------------------------------------------


def test_a_model_without_a_serializer_is_an_info(project: Path, cli) -> None:
    cli("add-model", "blog", "Comment", "--fields", "body:text", "--path", str(project))
    serializers = project / "apps/blog/serializers.py"
    text = serializers.read_text(encoding="utf-8")
    serializers.write_text(
        re.sub(r"class CommentSerializer.*?(?=\nclass |\Z)", "", text, flags=re.S),
        encoding="utf-8",
    )

    report = diagnose(project)

    infos = [f for f in report.findings if f.code == "api.model-without-serializer"]
    assert [f.message for f in infos] == ["model Comment has no serializer"]
    assert infos[0].severity.value == "info"
    assert "add-serializer blog Comment" in infos[0].hint
    assert report.ok is True


def _remove_class(path: Path, name: str) -> None:
    """Delete class ``name`` (and the decorator above it) from a generated file."""
    text = path.read_text(encoding="utf-8")
    start = text.index(f"class {name}(")
    decorator = text.rfind("@extend_schema_view", 0, start)
    if decorator != -1 and "\nclass " not in text[decorator:start]:
        start = decorator
    end = text.find("\n\n\n", start)
    path.write_text(
        text[:start] + ("" if end == -1 else text[end + 3 :]), encoding="utf-8"
    )


def test_a_serializer_without_a_viewset_is_an_info(project: Path, cli) -> None:
    cli(
        "add-model",
        "blog",
        "Tag",
        "--fields",
        "name:char:max=50",
        "--path",
        str(project),
    )
    _remove_class(project / "apps/blog/views.py", "TagViewSet")

    found = [
        f
        for f in diagnose(project).findings
        if f.code == "api.serializer-without-viewset"
    ]

    assert [f.message for f in found] == ["serializer TagSerializer has no viewset"]
    assert "add-viewset blog Tag" in found[0].hint


def test_an_abstract_model_needs_no_serializer(project: Path) -> None:
    models = project / "apps/blog/models.py"
    models.write_text(
        models.read_text("utf-8")
        + "\n\nclass Base(models.Model):\n    class Meta:\n        abstract = True\n",
        encoding="utf-8",
    )

    assert "api.model-without-serializer" not in codes(diagnose(project))
