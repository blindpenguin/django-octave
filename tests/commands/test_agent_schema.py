"""``django-octave agent-schema``: the registry as function-calling tool definitions."""

from __future__ import annotations

import json
import re

import pytest
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError
from typer.testing import CliRunner

from django_octave.actions.registry import ACTIONS, QUERIES, TOOLS
from django_octave.cli import app

runner = CliRunner()
FORMATS = ["json-schema", "openai", "anthropic"]
# The naming rule of OpenAI function tools; the other providers are looser.
TOOL_NAME = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")


def _tools(*args: str) -> list[dict]:
    result = runner.invoke(app, ["agent-schema", *args])
    assert result.exit_code == 0, result.output
    return json.loads(result.stdout)


def _name(tool: dict) -> str:
    return tool["function"]["name"] if tool.get("type") == "function" else tool["name"]


def _schema(tool: dict) -> dict:
    if tool.get("type") == "function":
        return tool["function"]["parameters"]
    return tool["input_schema"]


def test_agent_schema_defaults_to_the_json_schema_format() -> None:
    assert _tools() == _tools("--format", "json-schema")


@pytest.mark.parametrize("schema_format", FORMATS)
def test_agent_schema_prints_only_json_on_stdout(schema_format: str) -> None:
    result = runner.invoke(app, ["agent-schema", "--format", schema_format])

    assert result.exit_code == 0
    assert result.stdout.startswith("[")
    json.loads(result.stdout)  # the whole of stdout is one JSON document
    assert result.stderr == ""


@pytest.mark.parametrize("schema_format", FORMATS)
def test_agent_schema_tool_names_equal_the_registry(schema_format: str) -> None:
    tools = _tools("--format", schema_format)

    assert [_name(t) for t in tools] == sorted(TOOLS)
    assert len(tools) == len(ACTIONS) + len(QUERIES) == 16
    assert all(TOOL_NAME.match(_name(t)) for t in tools)


@pytest.mark.parametrize("schema_format", ["json-schema", "anthropic"])
def test_agent_schema_flat_formats_have_name_description_and_input_schema(
    schema_format: str,
) -> None:
    for tool in _tools("--format", schema_format):
        assert set(tool) == {"name", "description", "input_schema"}
        assert tool["description"].strip()


def test_agent_schema_openai_format_wraps_each_tool_as_a_function() -> None:
    for tool in _tools("--format", "openai"):
        assert set(tool) == {"type", "function"}
        assert tool["type"] == "function"
        assert set(tool["function"]) == {"name", "description", "parameters"}
        assert tool["function"]["description"].strip()


@pytest.mark.parametrize("schema_format", FORMATS)
def test_agent_schema_every_input_schema_is_valid_json_schema(
    schema_format: str,
) -> None:
    for tool in _tools("--format", schema_format):
        Draft202012Validator.check_schema(_schema(tool))


@pytest.mark.parametrize("schema_format", FORMATS)
def test_agent_schema_formats_carry_the_same_schemas(schema_format: str) -> None:
    reference = {_name(t): _schema(t) for t in _tools("--format", "json-schema")}

    assert {
        _name(t): _schema(t) for t in _tools("--format", schema_format)
    } == reference


def test_agent_schema_schemas_accept_good_arguments_and_reject_bad_ones() -> None:
    schemas = {_name(t): _schema(t) for t in _tools()}
    validator = Draft202012Validator(schemas["add_model"])

    validator.validate({"app": "blog", "model": "Post"})
    validator.validate(
        {"app": "blog", "model": "Post", "fields": ["title:char"], "dry_run": False}
    )
    for bad in (
        {},  # required app and model are missing
        {"app": "blog"},
        {"app": "blog", "model": "Post", "fields": "title:char"},  # a list is expected
        {"app": "blog", "model": "Post", "force": "yes"},  # a boolean is expected
        {"app": "blog", "model": "Post", "unknown": 1},  # no extra properties
    ):
        with pytest.raises(ValidationError):
            validator.validate(bad)


def test_agent_schema_enum_and_number_types_are_enforced() -> None:
    schemas = {_name(t): _schema(t) for t in _tools()}

    Draft202012Validator(schemas["new_project"]).validate(
        {"name": "demo", "database": "postgres"}
    )
    with pytest.raises(ValidationError):
        Draft202012Validator(schemas["new_project"]).validate(
            {"name": "demo", "database": "oracle"}
        )
    Draft202012Validator(schemas["add_task"]).validate(
        {"app": "blog", "task_name": "t", "every": 2.5}
    )
    with pytest.raises(ValidationError):
        Draft202012Validator(schemas["add_task"]).validate(
            {"app": "blog", "task_name": "t", "every": "soon"}
        )


def test_agent_schema_writing_tools_say_they_preview_first_and_queries_have_no_dry_run() -> (
    None
):
    for tool in _tools():
        properties = _schema(tool)["properties"]
        if _name(tool) in ACTIONS:
            assert "dry_run" in tool["description"]
            assert properties["dry_run"]["default"] is True
        else:
            assert _name(tool) in QUERIES
            assert "dry_run" not in properties
            assert "dry_run" not in tool["description"]


def test_agent_schema_lists_the_read_only_tools_next_to_the_generators() -> None:
    names = [_name(t) for t in _tools()]

    assert "inspect_project" in names
    assert "list_field_types" in names


def test_agent_schema_unknown_format_is_a_usage_error_with_no_json() -> None:
    result = runner.invoke(app, ["agent-schema", "--format", "gemini"])

    assert result.exit_code == 2
    assert not result.stdout.lstrip().startswith("[")
    assert "json-schema" in result.output
    assert "openai" in result.output
    assert "anthropic" in result.output


def test_agent_schema_format_name_is_case_insensitive() -> None:
    assert _tools("--format", "OpenAI") == _tools("--format", "openai")
