"""The action registry and the JSON Schema built from each action's arguments."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pytest

from django_octave.actions.base import Action, ActionOutcome, arg_field
from django_octave.actions.registry import (
    ACTIONS,
    DRY_RUN_FIELD,
    HELPER_MODULES,
    QUERIES,
    TOOLS,
    UnknownActionError,
    all_actions,
    all_tools,
    get_action,
    get_tool,
    input_schema,
    tool_description,
)

EXPECTED_NAMES = [
    "add_action",
    "add_admin",
    "add_app",
    "add_celery",
    "add_frontend",
    "add_frontend_crud",
    "add_model",
    "add_permission",
    "add_serializer",
    "add_task",
    "add_test",
    "add_viewset",
    "new_project",
]


def _noop(_args: object) -> ActionOutcome:
    return ActionOutcome()


def _action(args: type, *, writes: bool = True) -> Action:
    return Action(name="probe", summary="Probe.", args=args, run=_noop, writes=writes)


def test_registry_lists_the_thirteen_actions_sorted_by_name() -> None:
    assert list(ACTIONS) == EXPECTED_NAMES
    assert [a.name for a in all_actions()] == EXPECTED_NAMES


def test_registry_command_names_are_unique_and_match_the_cli() -> None:
    commands = [a.cli_name for a in all_actions()]

    assert len(set(commands)) == 13
    assert "new" in commands
    assert "add" in commands
    assert "add-model" in commands


def test_get_action_returns_the_registered_action() -> None:
    assert get_action("add_model") is ACTIONS["add_model"]


def test_get_action_unknown_name_lists_the_known_ones() -> None:
    with pytest.raises(UnknownActionError) as info:
        get_action("add_nothing")

    assert "add_model" in str(info.value)
    assert info.value.code == "UnknownActionError"


@pytest.mark.parametrize("name", EXPECTED_NAMES)
def test_every_schema_is_a_json_serialisable_object_schema(name: str) -> None:
    schema = input_schema(ACTIONS[name])

    assert json.loads(json.dumps(schema)) == schema
    assert schema["type"] == "object"
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) <= set(schema["properties"])


@pytest.mark.parametrize("name", EXPECTED_NAMES)
def test_every_property_has_a_type_and_a_description(name: str) -> None:
    properties = input_schema(ACTIONS[name])["properties"]

    for key, prop in properties.items():
        assert prop["type"] in {"string", "boolean", "integer", "number", "array"}, key
        assert prop["description"].strip(), key


@pytest.mark.parametrize(
    ("name", "required"),
    [
        ("add_model", ["app", "model"]),
        ("add_serializer", ["app", "model"]),
        ("add_action", ["app", "viewset", "action_name"]),
        ("add_permission", ["app", "class_name"]),
        ("add_task", ["app", "task_name"]),
        ("add_app", ["name"]),
        ("new_project", ["name"]),
        ("add_celery", []),
        ("add_frontend", []),
        ("add_frontend_crud", ["app", "model"]),
    ],
)
def test_required_lists_the_arguments_without_defaults(
    name: str, required: list[str]
) -> None:
    assert input_schema(ACTIONS[name])["required"] == required


def test_path_stays_in_the_schema_as_an_optional_string() -> None:
    schema = input_schema(ACTIONS["add_model"])

    assert schema["properties"]["path"]["type"] == "string"
    assert schema["properties"]["path"]["default"] == "."
    assert "path" not in schema["required"]
    assert "runs in" in schema["properties"]["path"]["description"]


@pytest.mark.parametrize("name", EXPECTED_NAMES)
def test_every_writing_action_gets_a_dry_run_property_that_defaults_to_true(
    name: str,
) -> None:
    prop = input_schema(ACTIONS[name])["properties"][DRY_RUN_FIELD]

    assert prop["type"] == "boolean"
    assert prop["default"] is True
    assert DRY_RUN_FIELD not in input_schema(ACTIONS[name])["required"]


def test_a_read_only_action_has_no_dry_run_property() -> None:
    @dataclass(frozen=True, slots=True)
    class Args:
        path: Path = arg_field("Where.", default=Path("."))

    schema = input_schema(_action(Args, writes=False))

    assert DRY_RUN_FIELD not in schema["properties"]


def test_enums_list_their_values_and_default_to_a_value() -> None:
    prop = input_schema(ACTIONS["new_project"])["properties"]["database"]

    assert prop["type"] == "string"
    assert prop["enum"] == ["sqlite", "postgres", "mariadb"]
    assert prop["default"] == "sqlite"


def test_lists_become_arrays_and_optional_lists_are_not_required() -> None:
    model = input_schema(ACTIONS["add_model"])["properties"]["fields"]
    serializer = input_schema(ACTIONS["add_serializer"])

    assert model == {
        "type": "array",
        "items": {"type": "string"},
        "description": model["description"],
        "default": [],
    }
    assert serializer["properties"]["fields"]["type"] == "array"
    assert "default" not in serializer["properties"]["fields"]  # default is None
    assert "fields" not in serializer["required"]


def test_floats_and_bools_map_to_number_and_boolean_with_their_defaults() -> None:
    task = input_schema(ACTIONS["add_task"])["properties"]

    assert task["every"]["type"] == "number"
    assert "default" not in task["every"]
    assert task["bind"] == {
        "type": "boolean",
        "description": task["bind"]["description"],
        "default": False,
    }


def test_input_schema_returns_an_independent_copy() -> None:
    first = input_schema(ACTIONS["add_model"])
    first["properties"]["app"]["description"] = "changed"
    first["required"].append("bogus")

    second = input_schema(ACTIONS["add_model"])

    assert second["properties"]["app"]["description"] != "changed"
    assert "bogus" not in second["required"]


def test_an_argument_type_that_cannot_be_described_is_refused() -> None:
    @dataclass(frozen=True, slots=True)
    class Args:
        mapping: dict[str, int] = arg_field("A mapping.", default_factory=dict)

    with pytest.raises(TypeError, match=r"Args\.mapping.*cannot be described"):
        input_schema(_action(Args))


def test_a_union_of_several_types_is_refused() -> None:
    @dataclass(frozen=True, slots=True)
    class Args:
        either: int | str = arg_field("Either.", default=1)

    with pytest.raises(TypeError, match="unions of several types"):
        input_schema(_action(Args))


def test_an_argument_without_a_description_is_refused() -> None:
    @dataclass(frozen=True, slots=True)
    class Args:
        name: str = ""

    with pytest.raises(
        TypeError, match=r"Args\.name: every argument needs a description"
    ):
        input_schema(_action(Args))


def test_tool_description_of_a_writing_action_explains_the_preview_default() -> None:
    action = ACTIONS["add_model"]

    text = tool_description(action)

    assert text.startswith(action.summary)
    assert "dry_run" in text
    assert "dry_run=false" in text


def test_tool_description_of_a_read_only_action_is_just_its_summary() -> None:
    @dataclass(frozen=True, slots=True)
    class Args:
        path: Path = arg_field("Where.", default=Path("."))

    action = _action(Args, writes=False)

    assert tool_description(action) == action.summary


# --- queries ------------------------------------------------------------------------


def test_the_registry_has_three_read_only_queries_next_to_the_actions() -> None:
    assert sorted(QUERIES) == ["check_project", "inspect_project", "list_field_types"]
    assert sorted(TOOLS) == sorted([*ACTIONS, *QUERIES])
    assert [t.name for t in all_tools()] == sorted(TOOLS)
    assert not set(ACTIONS) & set(QUERIES)


def test_get_tool_finds_actions_and_queries_and_names_the_known_tools_otherwise() -> (
    None
):
    assert get_tool("add_model") is ACTIONS["add_model"]
    assert get_tool("inspect_project") is QUERIES["inspect_project"]
    with pytest.raises(UnknownActionError, match="Known tools: .*inspect_project"):
        get_tool("nothing")


def test_get_action_does_not_return_a_query() -> None:
    with pytest.raises(UnknownActionError):
        get_action("inspect_project")


def test_a_query_schema_has_no_dry_run_and_its_path_is_optional() -> None:
    schema = input_schema(QUERIES["inspect_project"])

    assert DRY_RUN_FIELD not in schema["properties"]
    assert schema["required"] == []
    assert schema["properties"]["path"]["default"] == "."


def test_a_query_without_arguments_has_an_empty_schema() -> None:
    schema = input_schema(QUERIES["list_field_types"])

    assert schema["properties"] == {}
    assert schema["required"] == []
    assert schema["additionalProperties"] is False


def test_a_query_description_is_its_summary() -> None:
    query = QUERIES["inspect_project"]

    assert tool_description(query) == query.summary
    assert "dry_run" not in tool_description(query)


# --- discovery ----------------------------------------------------------------------


def test_the_helper_modules_are_real_modules_without_a_tool() -> None:
    import importlib

    for name in sorted(HELPER_MODULES):
        module = importlib.import_module(f"django_octave.actions.{name}")
        assert not hasattr(module, "ACTION") and not hasattr(module, "QUERY"), name


def test_every_other_module_of_the_package_defines_a_tool() -> None:
    import pkgutil

    import django_octave.actions as package

    modules = {m.name for m in pkgutil.iter_modules(package.__path__)}
    tool_modules = modules - HELPER_MODULES

    assert len(tool_modules) == len(TOOLS) == 16
    assert HELPER_MODULES <= modules


def test_a_module_that_defines_no_tool_and_is_not_a_helper_fails_discovery(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import django_octave.actions as package
    from django_octave.actions import registry

    (tmp_path / "stray.py").write_text("X = 1\n", encoding="utf-8")
    monkeypatch.setattr(package, "__path__", [*package.__path__, str(tmp_path)])

    with pytest.raises(ValueError, match="defines neither ACTION nor QUERY"):
        registry._discover()
