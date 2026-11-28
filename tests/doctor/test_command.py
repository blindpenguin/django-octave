"""``doctor`` / ``check`` on the command line, and the fresh-project guarantee."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from django_octave.cli import app
from django_octave.doctor import diagnose

runner = CliRunner(env={"COLUMNS": "120", "NO_COLOR": "1", "TERM": "dumb"})


def _tree(root: Path) -> dict[str, bytes]:
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def _remove_from_installed_apps(project: Path) -> None:
    settings = project / "config/settings/base.py"
    settings.write_text(
        settings.read_text("utf-8").replace('    "apps.blog",\n', ""), encoding="utf-8"
    )


def _drift_marker(project: Path) -> None:
    marker = project / ".octave.toml"
    marker.write_text(
        marker.read_text("utf-8").replace("celery = false", "celery = true"),
        encoding="utf-8",
    )


def _doctor(project: Path, *args: str, command: str = "doctor"):
    return runner.invoke(app, [command, "--path", str(project), *args])


# --- a fresh project is clean, whatever the options --------------------------------------


@pytest.mark.parametrize("multitenancy", [False, True])
@pytest.mark.parametrize("frontend", [False, True])
def test_the_doctor_is_clean_on_generated_projects_with_everything_added(
    tmp_path: Path, cli, multitenancy: bool, frontend: bool
) -> None:
    cli(
        "new", "demo", "-d", "sqlite", "--no-docker",
        "--multitenancy" if multitenancy else "--no-multitenancy",
        "--frontend" if frontend else "--no-frontend",
        *(("--no-register", "--crud") if frontend else ()),
        "--celery", "--agent", "claude", "--agent", "codex", "--agent", "vibe",
        "--path", str(tmp_path),
    )  # fmt: skip
    project = tmp_path / "demo"
    cli("add", "shop", "--model", "Category", "--path", str(project))
    cli(
        "add-model", "shop", "Product", "--fields", "title:char:max=200,category:fk:to=Category",
        "--path", str(project),
    )  # fmt: skip
    if frontend:
        cli(
            "add-frontend-crud",
            "shop",
            "Product",
            "--form-mode",
            "modal",
            "--path",
            str(project),
        )

    report = diagnose(project)

    assert [(f.code, f.path) for f in report.findings] == []


def test_the_doctor_is_clean_on_a_docker_project(tmp_path: Path, cli) -> None:
    cli(
        "new", "demo", "-d", "postgres", "--docker", "--no-multitenancy", "--no-frontend",
        "--path", str(tmp_path),
    )  # fmt: skip

    assert diagnose(tmp_path / "demo").findings == ()


# --- the command ------------------------------------------------------------------------------


def test_a_clean_project_exits_0_and_says_so(project: Path) -> None:
    result = _doctor(project)

    assert result.exit_code == 0, result.output
    assert "No findings." in result.output
    assert "does not run Django" in " ".join(result.output.split())


def test_an_error_exits_1_and_shows_code_path_message_and_hint(project: Path) -> None:
    _remove_from_installed_apps(project)

    result = _doctor(project)
    text = " ".join(result.output.split())

    assert result.exit_code == 1
    assert "apps.not-installed" in text
    assert "apps/blog" in text
    assert 'Add "apps.blog" to INSTALLED_APPS' in text
    assert "1 error" in text


def test_a_warning_alone_exits_0_unless_strict(project: Path) -> None:
    _drift_marker(project)

    assert _doctor(project).exit_code == 0
    assert _doctor(project, "--strict").exit_code == 1


def test_an_info_alone_never_fails_even_when_strict(project: Path) -> None:
    (project / "config/urls.py").write_text(
        "urlpatterns = base + more\n", encoding="utf-8"
    )

    result = _doctor(project, "--strict")

    assert result.exit_code == 0
    assert "apps.urls-unreadable" in result.output


def test_json_prints_only_json_with_the_documented_shape(project: Path) -> None:
    _remove_from_installed_apps(project)

    result = _doctor(project, "--json")

    data = json.loads(result.stdout)
    assert result.exit_code == 1
    assert data["ok"] is False
    assert data["summary"] == {"error": 1, "warning": 0, "info": 0}
    assert data["findings"][0]["code"] == "apps.not-installed"
    assert set(data["findings"][0]) == {"code", "severity", "path", "message", "hint"}


def test_json_contains_no_absolute_path(project: Path) -> None:
    (project / ".octave.toml").write_text("schema = ", encoding="utf-8")

    result = _doctor(project, "--json")

    assert str(project) not in result.stdout


def test_several_problems_are_all_reported_in_one_run(project: Path) -> None:
    _remove_from_installed_apps(project)
    _drift_marker(project)
    (project / "apps/blog/serializers.py").unlink()

    codes = {
        f["code"] for f in json.loads(_doctor(project, "--json").stdout)["findings"]
    }

    assert {"apps.not-installed", "marker.celery-drift", "apps.stub-missing"} <= codes


def test_the_report_is_the_same_on_every_run(project: Path) -> None:
    _remove_from_installed_apps(project)
    _drift_marker(project)

    assert _doctor(project, "--json").stdout == _doctor(project, "--json").stdout


def test_check_is_the_same_command_as_doctor(project: Path) -> None:
    _drift_marker(project)

    assert _doctor(project, command="check").output == _doctor(project).output


def test_a_path_that_is_not_a_directory_is_a_usage_error(tmp_path: Path) -> None:
    result = _doctor(tmp_path / "nowhere")

    assert result.exit_code == 2


def test_a_directory_that_is_no_project_reports_the_missing_parts(
    tmp_path: Path,
) -> None:
    result = _doctor(tmp_path, "--json")

    codes = [f["code"] for f in json.loads(result.stdout)["findings"]]
    assert result.exit_code == 1
    assert codes.count("layout.missing") == 4


def test_markup_in_a_message_is_printed_as_text(project: Path) -> None:
    (project / "apps/blog/views.py").write_text("x = [bold](\n", encoding="utf-8")

    result = _doctor(project)

    assert "file.unparsable" in result.output
    assert "apps/blog/views.py" in " ".join(result.output.split())


def test_the_doctor_changes_nothing(project: Path) -> None:
    _remove_from_installed_apps(project)
    before = _tree(project)

    _doctor(project)
    _doctor(project, "--json", "--strict")

    assert _tree(project) == before


def test_the_doctor_does_not_import_or_run_project_code(
    project: Path, tmp_path: Path
) -> None:
    marker = tmp_path / "ran.txt"
    (project / "manage.py").write_text(
        f"open({str(marker)!r}, 'w').write('x')\n", encoding="utf-8"
    )
    (project / "apps/blog/models.py").write_text(
        f"open({str(marker)!r}, 'w').write('x')\n", encoding="utf-8"
    )

    _doctor(project)

    assert not marker.exists()
