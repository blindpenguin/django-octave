"""The doctor's base: catalog, findings, confined file reading, facts and the report."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from django_octave.doctor import report as report_module
from django_octave.doctor.catalog import AREAS, CATALOG, finding
from django_octave.doctor.facts import build_facts
from django_octave.doctor.files import ProjectFiles
from django_octave.doctor.findings import NOTE, Finding, Report, Severity
from django_octave.errors import OctaveError
from django_octave.project.marker import new_marker, write_marker


def _f(code: str = "apps.stale-entry", path: str = "a", **fields: str) -> Finding:
    return finding(code, path, "message", **({"app": "x"} | fields))


def test_every_catalog_code_has_a_known_area_a_severity_and_a_hint() -> None:
    for code, info in CATALOG.items():
        assert code.split(".", 1)[0] in AREAS, code
        assert isinstance(info.severity, Severity)
        assert info.hint.strip(), code


def test_a_finding_takes_severity_and_hint_from_the_catalog() -> None:
    result = finding("apps.not-installed", "apps/blog", "msg", app="blog")

    assert result.severity is Severity.ERROR
    assert (
        result.hint == 'Add "apps.blog" to INSTALLED_APPS in config/settings/base.py.'
    )
    assert result.area == "apps"


def test_an_unknown_code_is_a_programming_error() -> None:
    with pytest.raises(KeyError):
        finding("nope.nothing", ".", "x")


def test_report_counts_severities_and_fails_only_on_errors_by_default() -> None:
    warning = _f("marker.missing", ".")
    info = _f("apps.settings-unreadable", "config")

    assert Report((warning, info)).summary == {"error": 0, "warning": 1, "info": 1}
    assert Report((warning, info)).ok is True
    assert Report((_f(),)).ok is False


def test_strict_makes_a_warning_fail_but_not_an_info() -> None:
    warning = _f("marker.missing", ".")
    info = _f("apps.settings-unreadable", "config")

    assert Report((warning,), strict=True).ok is False
    assert Report((info,), strict=True).ok is True


def test_report_as_dict_has_the_documented_shape() -> None:
    data = Report((_f(),), strict=True).as_dict()

    assert set(data) == {"ok", "strict", "summary", "findings", "note"}
    assert data["note"] == NOTE
    assert set(data["findings"][0]) == {"code", "severity", "path", "message", "hint"}  # type: ignore[index]


def test_files_read_text_and_cache_it(tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_text("one", encoding="utf-8")
    files = ProjectFiles(tmp_path)

    assert files.text("a.txt") == "one"
    (tmp_path / "a.txt").write_text("two", encoding="utf-8")
    assert files.text("a.txt") == "one"  # cached for the run
    assert files.text("missing.txt") is None


def test_a_path_that_leaves_the_project_is_missing_and_reported_once(
    tmp_path: Path,
) -> None:
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    project = tmp_path / "project"
    project.mkdir()
    os.symlink(outside, project / "link.txt")
    files = ProjectFiles(project)

    assert files.text("link.txt") is None
    assert files.exists("link.txt") is False
    assert files.text("link.txt") is None
    assert [p.code for p in files.problems] == ["path.outside-project"]


def test_an_unparsable_python_file_is_reported_once_and_skipped(tmp_path: Path) -> None:
    (tmp_path / "bad.py").write_text("def broken(:\n", encoding="utf-8")
    files = ProjectFiles(tmp_path)

    assert files.module("bad.py") is None
    assert files.module("bad.py") is None
    assert [(p.code, p.path) for p in files.problems] == [("file.unparsable", "bad.py")]


def test_a_file_that_is_not_utf8_is_reported_and_skipped(tmp_path: Path) -> None:
    (tmp_path / "bin.py").write_bytes(b"\xff\xfe\x00")
    files = ProjectFiles(tmp_path)

    assert files.text("bin.py") is None
    assert [p.code for p in files.problems] == ["file.unparsable"]


def test_listing_is_sorted_and_empty_for_a_missing_directory(tmp_path: Path) -> None:
    (tmp_path / "d").mkdir()
    (tmp_path / "d" / "b").write_text("", encoding="utf-8")
    (tmp_path / "d" / "a").write_text("", encoding="utf-8")
    files = ProjectFiles(tmp_path)

    assert files.listing("d") == ["a", "b"]
    assert files.listing("nope") == []


def _tree(root: Path, *paths: str) -> None:
    for rel in paths:
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("", encoding="utf-8")


def test_facts_find_apps_and_leave_core_and_users_out_of_the_domain(
    tmp_path: Path,
) -> None:
    _tree(
        tmp_path,
        "apps/__init__.py",
        "apps/core/__init__.py",
        "apps/users/__init__.py",
        "apps/blog/__init__.py",
        "apps/notapp/readme.txt",
    )

    facts = build_facts(ProjectFiles(tmp_path))

    assert facts.apps == ("blog", "core", "users")
    assert facts.domain_apps == ("blog",)


def test_facts_marker_states(tmp_path: Path) -> None:
    assert build_facts(ProjectFiles(tmp_path)).marker_state == "missing"

    (tmp_path / ".octave.toml").write_text("schema = ", encoding="utf-8")
    invalid = build_facts(ProjectFiles(tmp_path))
    assert invalid.marker_state == "invalid"
    assert ".octave.toml" in invalid.marker_message

    write_marker(
        tmp_path, new_marker(database="sqlite", docker=False, multitenancy=False)
    )
    assert build_facts(ProjectFiles(tmp_path)).marker_state == "ok"


def test_facts_marker_from_a_newer_generator_is_flagged(tmp_path: Path) -> None:
    marker = new_marker(database="sqlite", docker=False, multitenancy=False)
    write_marker(tmp_path, marker)
    text = (tmp_path / ".octave.toml").read_text(encoding="utf-8")
    import re

    (tmp_path / ".octave.toml").write_text(
        re.sub(r'generator_version = ".*"', 'generator_version = "999.0.0"', text),
        encoding="utf-8",
    )

    facts = build_facts(ProjectFiles(tmp_path))

    assert facts.marker_state == "newer"


def test_facts_detect_multitenancy_and_frontend_from_files(tmp_path: Path) -> None:
    _tree(tmp_path, "apps/core/tenancy.py", "frontend/package.json")

    facts = build_facts(ProjectFiles(tmp_path))

    assert facts.use_multitenancy is True
    assert facts.has_frontend is True


def test_diagnose_orders_findings_by_area_path_and_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    unordered = [
        _f("apps.stale-entry", "z"),
        _f("marker.missing", "."),
        _f("apps.stale-entry", "a"),
        _f("layout.missing", "manage.py"),
    ]
    monkeypatch.setattr(report_module, "CHECKS", (lambda files, facts: unordered,))

    result = report_module.diagnose(tmp_path)

    assert [(f.code, f.path) for f in result.findings] == [
        ("layout.missing", "manage.py"),
        ("marker.missing", "."),
        ("apps.stale-entry", "a"),
        ("apps.stale-entry", "z"),
    ]


def test_diagnose_twice_gives_the_same_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        report_module, "CHECKS", (lambda files, facts: [_f("marker.missing", ".")],)
    )

    assert report_module.diagnose(tmp_path) == report_module.diagnose(tmp_path)


def test_a_failing_check_becomes_a_warning_and_the_others_still_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(files: ProjectFiles, facts: object) -> list[Finding]:
        raise OctaveError("boom")

    monkeypatch.setattr(
        report_module,
        "CHECKS",
        (broken, lambda files, facts: [_f("marker.missing", ".")]),
    )

    result = report_module.diagnose(tmp_path)

    assert sorted(f.code for f in result.findings) == ["check.failed", "marker.missing"]
    assert (
        "boom" in next(f for f in result.findings if f.code == "check.failed").message
    )


def test_a_bug_in_a_check_is_not_hidden(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def buggy(files: ProjectFiles, facts: object) -> list[Finding]:
        raise ZeroDivisionError

    monkeypatch.setattr(report_module, "CHECKS", (buggy,))

    with pytest.raises(ZeroDivisionError):
        report_module.diagnose(tmp_path)


def test_diagnose_writes_nothing(tmp_path: Path) -> None:
    _tree(tmp_path, "apps/__init__.py", "config/urls.py")
    before = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*"))

    report_module.diagnose(tmp_path)

    assert (
        sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*"))
        == before
    )


def test_the_documentation_lists_exactly_the_codes_of_the_catalog() -> None:
    docs = Path(__file__).resolve().parents[2] / "docs" / "commands" / "doctor.md"
    import re

    listed = re.findall(
        r"^\| [^|]+ \| `([a-z-]+\.[a-z-]+)` \|", docs.read_text("utf-8"), flags=re.M
    )

    assert sorted(listed) == sorted(CATALOG)
