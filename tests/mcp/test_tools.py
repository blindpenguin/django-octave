"""The SDK-free tool layer: validation, confinement, results, errors, and the queries."""

from __future__ import annotations

import json
import logging
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from django_octave.actions.registry import ACTIONS, QUERIES, TOOLS, UnknownActionError
from django_octave.mcp.config import McpConfig
from django_octave.mcp.tools import ToolResult, call_tool, tool_specs

Tree = Callable[[Path], dict[str, bytes]]


def _call(config: McpConfig, name: str, **arguments: object) -> ToolResult:
    """Call a tool on the fixture project unless it takes no project path."""
    if name not in {"list_field_types", "new_project"}:
        arguments.setdefault("path", "proj")
    return call_tool(name, arguments, config)


def _error(result: ToolResult) -> dict[str, object]:
    assert result.is_error, result
    assert result.data["ok"] is False
    return result.data["error"]  # type: ignore[return-value]


# --- the tool list -----------------------------------------------------------------


def test_tool_specs_list_every_tool_sorted_with_its_schema() -> None:
    specs = tool_specs()

    assert [s.name for s in specs] == sorted(TOOLS)
    assert len(specs) == len(ACTIONS) + len(QUERIES)
    for spec in specs:
        assert spec.input_schema["type"] == "object"
        assert spec.description.strip()


def test_tool_specs_hints_follow_the_annotation_matrix() -> None:
    by_name = {s.name: s for s in tool_specs()}

    for name in QUERIES:
        assert by_name[name].read_only is True
        assert by_name[name].destructive is False
    for name in ACTIONS:
        assert by_name[name].read_only is False
        assert by_name[name].destructive is True  # every generator has a force argument
    assert not any(s.open_world for s in by_name.values())


def test_writing_tool_descriptions_mention_the_preview_default_and_queries_do_not() -> (
    None
):
    by_name = {s.name: s for s in tool_specs()}

    assert "dry_run" in by_name["add_model"].description
    assert "dry_run" not in by_name["inspect_project"].description


# --- writing tools -----------------------------------------------------------------


def test_a_writing_tool_previews_by_default_and_writes_nothing(
    config: McpConfig, root: Path, tree: Tree
) -> None:
    before = tree(root)

    result = _call(
        config, "add_model", app="blog", model="Comment", fields=["text:text"]
    )

    assert result.is_error is False
    assert result.data["ok"] is True
    assert result.data["dry_run"] is True
    assert "apps/blog/models.py" in result.data["modified"]  # type: ignore[operator]
    assert tree(root) == before
    assert result.text.startswith("Preview: ")


def test_a_writing_tool_writes_when_dry_run_is_false(
    config: McpConfig, root: Path
) -> None:
    result = _call(
        config,
        "add_model",
        app="blog",
        model="Comment",
        fields=["text:text"],
        dry_run=False,
    )

    assert result.is_error is False
    assert result.data["dry_run"] is False
    models = (root / "proj" / "apps" / "blog" / "models.py").read_text(encoding="utf-8")
    assert "class Comment" in models
    assert result.text.startswith("Done: ")


def test_the_preview_reports_the_same_files_as_the_real_call(
    config: McpConfig, root: Path
) -> None:
    arguments = {"app": "blog", "model": "Comment", "fields": ["text:text"]}

    preview = call_tool("add_model", {"path": "proj", **arguments}, config)
    real = call_tool(
        "add_model", {"path": "proj", "dry_run": False, **arguments}, config
    )

    for key in ("created", "modified", "deleted", "diffs"):
        assert preview.data[key] == real.data[key]


def test_results_contain_no_absolute_path_and_are_json(
    config: McpConfig, root: Path
) -> None:
    result = _call(config, "add_model", app="blog", model="Comment")

    dumped = json.dumps(result.data)
    assert str(root) not in dumped
    assert result.data["next_steps"][0] == "cd proj"  # type: ignore[index]


def test_new_project_previews_under_the_root_and_names_the_project_relatively(
    config: McpConfig, root: Path
) -> None:
    result = call_tool("new_project", {"name": "demo"}, config)

    assert result.is_error is False
    assert not (root / "demo").exists()
    assert "manage.py" in result.data["created"]  # type: ignore[operator]
    assert "Location: `demo`" in result.data["notes"][-1]  # type: ignore[index]
    assert str(root) not in json.dumps(result.data)


def test_new_project_creates_the_project_when_dry_run_is_false(
    config: McpConfig, root: Path
) -> None:
    result = call_tool("new_project", {"name": "demo", "dry_run": False}, config)

    assert result.is_error is False
    assert (root / "demo" / "manage.py").is_file()


def test_new_project_with_a_traversing_name_is_refused(
    config: McpConfig, root: Path
) -> None:
    result = call_tool("new_project", {"name": "../escape", "dry_run": False}, config)

    assert _error(result)["code"] == "InvalidProjectNameError"
    assert not (root.parent / "escape").exists()


# --- confinement -------------------------------------------------------------------


@pytest.mark.parametrize("path", ["..", "../elsewhere", "proj/../.."])
def test_a_path_that_leaves_the_root_is_refused_and_nothing_is_written(
    config: McpConfig, root: Path, tree: Tree, path: str
) -> None:
    before = tree(root)

    result = call_tool(
        "add_model",
        {"app": "blog", "model": "X", "path": path, "dry_run": False},
        config,
    )

    error = _error(result)
    assert error["code"] == "PathOutsideRootError"
    assert str(root) not in json.dumps(result.data)
    assert tree(root) == before


def test_an_absolute_path_outside_the_root_is_refused(
    config: McpConfig, tmp_path: Path
) -> None:
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()

    result = call_tool("inspect_project", {"path": str(elsewhere)}, config)

    assert _error(result)["code"] == "PathOutsideRootError"


def test_an_absolute_path_inside_the_root_is_accepted(
    config: McpConfig, root: Path
) -> None:
    result = call_tool("inspect_project", {"path": str(root / "proj")}, config)

    assert result.is_error is False


def test_a_project_with_a_symlink_leaving_the_root_is_refused(
    config: McpConfig, root: Path, tmp_path: Path
) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "proj" / "apps" / "escape").symlink_to(outside, target_is_directory=True)

    for name, extra in (
        ("inspect_project", {}),
        ("add_model", {"app": "blog", "model": "X"}),
    ):
        result = call_tool(name, {"path": "proj", **extra}, config)
        assert _error(result)["code"] == "PathOutsideRootError", name


# --- argument validation -----------------------------------------------------------


def test_an_unknown_argument_is_refused_and_the_allowed_ones_are_listed(
    config: McpConfig,
) -> None:
    result = _call(config, "add_model", app="blog", model="X", bogus=1)

    error = _error(result)
    assert error["code"] == "InvalidArgumentError"
    assert "bogus" in str(error["message"])
    assert "model" in str(error["message"])


def test_missing_required_arguments_are_named(config: McpConfig) -> None:
    result = call_tool("add_model", {"path": "proj"}, config)

    error = _error(result)
    assert error["code"] == "MissingArgumentError"
    assert error["message"] == "Missing required arguments: app, model"


@pytest.mark.parametrize(
    ("tool", "arguments", "fragment"),
    [
        (
            "add_model",
            {"app": "blog", "model": "X", "fields": "title:char"},
            "fields must be a list",
        ),
        (
            "add_model",
            {"app": "blog", "model": "X", "fields": [1]},
            "fields[0] must be a str",
        ),
        (
            "add_model",
            {"app": "blog", "model": "X", "force": "yes"},
            "force must be a bool",
        ),
        ("add_model", {"app": 5, "model": "X"}, "app must be a str"),
        ("add_model", {"app": "blog", "model": "X", "path": 3}, "path must be a str"),
        (
            "add_task",
            {"app": "blog", "task_name": "t", "every": "soon"},
            "every must be a float",
        ),
        (
            "add_task",
            {"app": "blog", "task_name": "t", "every": True},
            "every must be a float",
        ),
        (
            "new_project",
            {"name": "demo", "database": "oracle"},
            "database must be one of",
        ),
        (
            "add_model",
            {"app": "blog", "model": "X", "dry_run": "no"},
            "dry_run must be a bool",
        ),
    ],
)
def test_a_value_of_the_wrong_type_is_refused_without_coercion(
    config: McpConfig, tool: str, arguments: dict[str, object], fragment: str
) -> None:
    arguments = {"path": "proj", **arguments} if "path" not in arguments else arguments

    result = call_tool(tool, arguments, config)

    error = _error(result)
    assert error["code"] == "InvalidArgumentError"
    assert fragment in str(error["message"])


def test_integers_are_accepted_for_number_arguments(config: McpConfig) -> None:
    result = call_tool(
        "add_task",
        {"app": "blog", "task_name": "t", "every": 30, "path": "proj"},
        config,
    )

    # The call is valid; it fails later because the project has no Celery wiring.
    assert result.data.get("error", {}).get("code") != "InvalidArgumentError"  # type: ignore[union-attr]


def test_null_counts_as_an_omitted_argument(config: McpConfig) -> None:
    result = _call(
        config, "add_model", app="blog", model="Comment", fields=None, force=None
    )

    assert result.is_error is False


def test_the_enum_argument_is_converted(config: McpConfig) -> None:
    result = call_tool("new_project", {"name": "pg", "database": "postgres"}, config)

    assert result.is_error is False
    assert "pyproject.toml" in result.data["created"]  # type: ignore[operator]


def test_an_unknown_tool_raises_for_the_server_to_report(config: McpConfig) -> None:
    with pytest.raises(UnknownActionError, match="add_nothing"):
        call_tool("add_nothing", {}, config)


def test_a_query_does_not_take_dry_run(config: McpConfig) -> None:
    result = call_tool("inspect_project", {"path": "proj", "dry_run": True}, config)

    assert _error(result)["code"] == "InvalidArgumentError"


# --- failures ----------------------------------------------------------------------


def test_an_existing_model_fails_with_its_code_a_hint_and_a_relative_message(
    config: McpConfig, root: Path
) -> None:
    result = _call(config, "add_model", app="blog", model="Post")

    error = _error(result)
    assert error["code"] == "ModelExistsError"
    assert error["hint"] == "Pass force=true to replace it."
    assert "apps/blog/models.py" in str(error["message"])
    assert str(root) not in str(error["message"])
    assert result.text.startswith("ModelExistsError: ")


def test_a_failing_preview_gives_the_same_error_as_a_failing_real_call(
    config: McpConfig,
) -> None:
    preview = _call(config, "add_model", app="blog", model="Post")
    real = _call(config, "add_model", app="blog", model="Post", dry_run=False)

    assert preview.data == real.data


def test_a_plain_value_error_is_an_expected_failure_coded_by_its_type(
    config: McpConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise ValueError("a user mistake")

    monkeypatch.setattr("django_octave.actions.add_model.write_model", refuse)

    result = _call(config, "add_model", app="blog", model="Comment", dry_run=False)

    assert _error(result) == {"code": "ValueError", "message": "a user mistake"}


def test_an_unexpected_exception_is_reduced_to_a_generic_error_and_logged(
    config: McpConfig,
    root: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def broken(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError(f"secret detail in {root}/proj")

    monkeypatch.setattr("django_octave.actions.add_model.write_model", broken)

    with caplog.at_level(logging.ERROR, logger="django_octave.mcp"):
        result = _call(config, "add_model", app="blog", model="Comment", dry_run=False)

    error = _error(result)
    assert error == {
        "code": "InternalError",
        "message": "Internal error; see the server log.",
    }
    assert "secret detail" not in json.dumps(result.data)
    assert "secret detail" not in result.text
    assert any("secret detail" in (r.exc_text or "") for r in caplog.records)


def test_a_failure_after_work_was_kept_is_an_error_result_with_the_partial_files(
    config: McpConfig, root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing(*_args: object, **_kwargs: object) -> None:
        raise ValueError("no viewsets")

    monkeypatch.setattr("django_octave.actions.add_frontend.generate_crud_all", failing)

    result = _call(config, "add_frontend", register=True, crud=True, dry_run=False)

    assert result.is_error is True
    assert result.data["ok"] is False
    assert result.data["failure"] == "CRUD generation failed: no viewsets"
    assert (root / "proj" / "frontend").is_dir()
    assert result.text.endswith("CRUD generation failed: no viewsets")


# --- the read-only tools -----------------------------------------------------------


def test_inspect_project_describes_the_project_and_changes_nothing(
    config: McpConfig, root: Path, tree: Tree
) -> None:
    before = tree(root)

    result = call_tool("inspect_project", {"path": "proj"}, config)

    assert result.is_error is False
    data = result.data
    assert data["ok"] is True
    assert data["multitenancy"] is False
    assert data["has_frontend"] is False
    assert data["has_celery"] is False
    assert data["marker"]["generator_version"]  # type: ignore[index]
    apps = {a["name"]: a for a in data["apps"]}  # type: ignore[union-attr]
    assert {"blog", "core"} <= set(apps)
    post = next(m for m in apps["blog"]["models"] if m["name"] == "Post")
    assert post["fields"]["title"] == "CharField"
    assert tree(root) == before
    assert str(root) not in json.dumps(data)


def test_inspect_project_reports_relations(config: McpConfig, root: Path) -> None:
    _call(config, "add_model", app="blog", model="Comment",
          fields=["post:fk:to=Post"], dry_run=False)  # fmt: skip

    data = call_tool("inspect_project", {"path": "proj"}, config).data

    blog = next(a for a in data["apps"] if a["name"] == "blog")  # type: ignore[union-attr]
    comment = next(m for m in blog["models"] if m["name"] == "Comment")
    assert comment["relations"]["post"] == {"kind": "fk", "to": "Post"}


def test_inspect_project_reports_an_unparsable_models_file_without_failing(
    config: McpConfig, root: Path
) -> None:
    (root / "proj" / "apps" / "blog" / "models.py").write_text(
        "class (:\n", encoding="utf-8"
    )

    data = call_tool("inspect_project", {"path": "proj"}, config).data

    blog = next(a for a in data["apps"] if a["name"] == "blog")  # type: ignore[union-attr]
    assert blog["models"] == []
    assert "could not parse" in blog["error"].lower()
    assert any(a["name"] == "core" for a in data["apps"])  # type: ignore[union-attr]


def test_inspect_project_on_a_directory_that_is_not_a_project_names_the_problem(
    config: McpConfig, root: Path
) -> None:
    (root / "plain").mkdir()

    result = call_tool("inspect_project", {"path": "plain"}, config)

    error = _error(result)
    assert error["code"] == "NotOctaveProjectError"
    assert "plain" in str(error["message"])
    assert str(root) not in str(error["message"])


def test_list_field_types_describes_every_field_type(config: McpConfig) -> None:
    result = call_tool("list_field_types", {}, config)

    assert result.is_error is False
    data = result.data
    names = [t["type"] for t in data["types"]]  # type: ignore[union-attr]
    assert "char" in names and "fk" in names and len(names) == 14
    assert "name:type" in str(data["syntax"])
    assert set(data["common_options"]) == {"null", "blank", "unique", "default"}  # type: ignore[arg-type]
    fk = next(t for t in data["types"] if t["type"] == "fk")  # type: ignore[union-attr]
    assert fk["required_options"] == ["to"]
    json.dumps(data)


def test_list_field_types_needs_no_project_and_takes_no_arguments(
    config: McpConfig,
) -> None:
    assert call_tool("list_field_types", None, config).is_error is False
    assert _error(call_tool("list_field_types", {"path": "proj"}, config))["code"] == (
        "InvalidArgumentError"
    )


# --- structure ---------------------------------------------------------------------


def test_the_tool_layer_does_not_import_the_mcp_sdk_or_the_cli_libraries() -> None:
    script = (
        "import sys; import django_octave.mcp.tools; "
        "banned = [m for m in ('mcp', 'typer', 'rich') if m in sys.modules]; "
        "print(banned)"
    )

    out = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, check=True
    ).stdout

    assert out.strip() == "[]"


def test_new_project_sets_up_agents_inside_the_root(
    config: McpConfig, root: Path
) -> None:
    result = call_tool(
        "new_project",
        {
            "name": "demo",
            "agents": ["claude", "windsurf"],
            "agent_server_command": "uvx --from ./local django-octave-mcp",
            "dry_run": False,
        },
        config,
    )

    assert result.is_error is False
    assert (root / "demo" / ".mcp.json").is_file()
    assert (root / "demo" / ".devin" / "mcp_config.json").is_file()
    assert str(root) not in json.dumps(result.data)


def test_new_project_refuses_an_unknown_agent_before_writing(
    config: McpConfig, root: Path
) -> None:
    result = call_tool(
        "new_project", {"name": "demo", "agents": ["emacs"], "dry_run": False}, config
    )

    assert result.is_error is True
    assert not (root / "demo").exists()


def test_check_project_reports_findings_and_changes_nothing(
    config: McpConfig, root: Path, tree
) -> None:
    (root / "proj" / ".octave.toml").unlink()
    before = tree(root)

    result = call_tool("check_project", {"path": "proj"}, config)

    assert result.is_error is False
    assert result.data["ok"] is True  # type: ignore[index]
    assert [f["code"] for f in result.data["findings"]] == ["marker.missing"]  # type: ignore[index]
    assert tree(root) == before
    assert str(root) not in json.dumps(result.data)


def test_check_project_is_confined_to_the_root(config: McpConfig, root: Path) -> None:
    result = call_tool("check_project", {"path": "../elsewhere"}, config)

    assert result.is_error is True


def test_check_project_strict_makes_a_warning_fail(
    config: McpConfig, root: Path
) -> None:
    (root / "proj" / ".octave.toml").unlink()

    result = call_tool("check_project", {"path": "proj", "strict": True}, config)

    assert result.data["ok"] is False  # type: ignore[index]
