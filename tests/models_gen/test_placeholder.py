"""``add-model`` replaces the untouched placeholder of ``add`` without ``--force``."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from typer.testing import CliRunner

from django_octave.cli import app
from django_octave.mcp.config import McpConfig
from django_octave.mcp.tools import call_tool
from django_octave.models_gen.placeholder import placeholder_blocker

runner = CliRunner()
FILES = ("models.py", "serializers.py", "admin.py", "views.py", "urls.py")


def _project(tmp_path: Path, *, multitenancy: bool = False) -> Path:
    tenancy = "--multitenancy" if multitenancy else "--no-multitenancy"
    for args in (
        ["new", "proj", "-d", "sqlite", "--no-docker", tenancy, "--no-frontend",
         "--path", str(tmp_path)],
        ["add", "tasks", "--path", str(tmp_path / "proj")],
    ):  # fmt: skip
        result = runner.invoke(app, args)
        assert result.exit_code == 0, result.output
    return tmp_path / "proj"


def _add_model(root: Path, *extra: str):
    args = ["add-model", "tasks", "Task", "-f", "title:char", "--path", str(root)]
    return runner.invoke(app, [*args, *extra])


def _model_name(root: Path) -> str:
    text = (root / "apps" / "tasks" / "models.py").read_text(encoding="utf-8")
    return text.split("class ")[1].split("(")[0]


def _snapshot(root: Path) -> dict[str, str]:
    return {
        name: (root / "apps" / "tasks" / name).read_text(encoding="utf-8")
        for name in FILES
    }


def _edit(root: Path, filename: str, change: Callable[[str], str]) -> None:
    path = root / "apps" / "tasks" / filename
    before = path.read_text(encoding="utf-8")
    after = change(before)
    assert after != before
    path.write_text(after, encoding="utf-8")


def _blocker(root: Path, *, multitenancy: bool = False) -> str | None:
    return placeholder_blocker(
        root / "apps" / "tasks",
        app_name="tasks",
        model_name="Task",
        use_multitenancy=multitenancy,
    )


@pytest.fixture
def root(tmp_path: Path) -> Path:
    project = _project(tmp_path)
    assert _model_name(project) == "Task"
    return project


@pytest.mark.parametrize("multitenancy", [True, False])
def test_the_placeholder_is_replaced_without_force(
    tmp_path: Path, multitenancy: bool
) -> None:
    root = _project(tmp_path, multitenancy=multitenancy)

    result = _add_model(root)

    assert result.exit_code == 0, result.output
    assert "untouched placeholder" in result.output
    files = _snapshot(root)
    assert "title = models.CharField" in files["models.py"]
    assert "name = models.CharField" not in files["models.py"]
    assert '"title"' in files["serializers.py"]
    assert '"title"' in files["admin.py"]
    assert ("TenantScopedMixin, viewsets" in files["views.py"]) is multitenancy


def test_layout_and_quotes_are_not_a_change(root: Path) -> None:
    _edit(
        root,
        "models.py",
        lambda s: s.replace('("name",)', "(\n            'name',\n        )"),
    )

    assert _blocker(root) is None


@pytest.mark.parametrize(
    ("filename", "old", "new"),
    [
        ("models.py", "max_length=255", "max_length=100"),
        ("models.py", "    class Meta:", "    done = models.BooleanField()\n\n    class Meta:"),
        ("models.py", "        return self.name", "        return self.name  # keep"),
        ("models.py", "        return self.name", "        return self.name\n    # todo"),
        ("serializers.py", '"name", ', ""),
        ("admin.py", "@admin.register(Task)\n", ""),
        ("views.py", "[IsAuthenticated]", "[]"),
        ("views.py", "    permission_classes", "    def perform_create(self, s): ...\n    permission_classes"),
    ],
)  # fmt: skip
def test_a_changed_class_needs_force_and_nothing_is_written(
    root: Path, filename: str, old: str, new: str
) -> None:
    _edit(root, filename, lambda s: s.replace(old, new))
    before = _snapshot(root)

    result = _add_model(root)

    assert result.exit_code != 0
    assert filename in result.output
    assert _snapshot(root) == before
    assert _add_model(root, "--force").exit_code == 0


def test_missing_stubs_do_not_block(root: Path) -> None:
    (root / "apps" / "tasks" / "admin.py").unlink()
    _edit(root, "serializers.py", lambda s: s.split("class ")[0])

    assert _blocker(root) is None
    assert _add_model(root).exit_code == 0


def test_a_file_that_does_not_parse_blocks(root: Path) -> None:
    _edit(root, "admin.py", lambda s: s + "def (:\n")

    assert _blocker(root) == "admin.py cannot be parsed"


def test_a_migration_blocks(root: Path) -> None:
    (root / "apps" / "tasks" / "migrations" / "0001_initial.py").write_text("")
    before = _snapshot(root)

    result = _add_model(root)

    assert result.exit_code != 0
    assert "0001_initial.py" in " ".join(result.output.split())
    assert _snapshot(root) == before


def test_dry_run_shows_the_replacement_and_writes_nothing(root: Path) -> None:
    before = _snapshot(root)

    result = _add_model(root, "--dry-run")

    assert result.exit_code == 0, result.output
    assert "title = models.CharField" in result.output  # the diff
    assert _snapshot(root) == before


def test_the_mcp_tool_replaces_the_placeholder_too(root: Path) -> None:
    arguments = {
        "app": "tasks",
        "model": "Task",
        "fields": ["title:char"],
        "path": ".",
        "dry_run": False,
    }

    result = call_tool("add_model", arguments, McpConfig(root=root.resolve()))

    assert not result.is_error, result.data
    assert "title = models.CharField" in _snapshot(root)["models.py"]
