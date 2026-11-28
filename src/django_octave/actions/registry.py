"""The list of actions, and the JSON Schema of each one's arguments.

Every entry point that is generated from the actions (the MCP server, ``agent-schema``)
reads this module, so a new action module with an ``ACTION`` constant shows up in all of
them without further registration. The schemas are built when the module is imported:
an action with an argument type that cannot be described, or a field without a
description, fails there instead of producing a quietly wrong tool.
"""

from __future__ import annotations

import copy
import dataclasses
import enum
import importlib
import pkgutil
import types
import typing
from pathlib import Path
from typing import Any, Union

import django_octave.actions as actions_package
from django_octave.actions.base import Action, Query
from django_octave.errors import OctaveError

JsonSchema = dict[str, Any]  # JSON Schema is open-ended; this alias names it
"""A JSON Schema document as plain dicts, lists and scalars."""

DRY_RUN_FIELD = "dry_run"
"""The property added to the schema of every writing action."""

_SCALARS: dict[type, str] = {
    str: "string",
    bool: "boolean",
    int: "integer",
    float: "number",
    Path: "string",
}


Tool = Action | Query
"""Anything that is offered as a tool: a generator action or a read-only query."""


class UnknownActionError(OctaveError, ValueError):
    """Raised when a tool name is not in the registry."""


HELPER_MODULES = frozenset(
    {"base", "registry", "runner", "sandbox", "schema_export", "tree"}
)
"""Modules of this package that are machinery, not tools; discovery does not import them.

Importing them would be harmful (``schema_export`` imports this module), and any other
module in the package must define an ``ACTION`` or a ``QUERY``.
"""


def _discover() -> tuple[dict[str, Action], dict[str, Query]]:
    actions: dict[str, Action] = {}
    queries: dict[str, Query] = {}
    for info in pkgutil.iter_modules(actions_package.__path__):
        if info.name.startswith("_") or info.name in HELPER_MODULES:
            continue
        module = importlib.import_module(f"{actions_package.__name__}.{info.name}")
        if not any(
            isinstance(getattr(module, a, None), (Action, Query))
            for a in ("ACTION", "QUERY")
        ):
            msg = (
                f"{module.__name__} defines neither ACTION nor QUERY; "
                "add it to HELPER_MODULES if it is not a tool"
            )
            raise ValueError(msg)
        for attribute, expected, found in (
            ("ACTION", Action, actions),
            ("QUERY", Query, queries),
        ):
            tool = getattr(module, attribute, None)
            if isinstance(tool, expected):
                if tool.name in actions or tool.name in queries:
                    msg = f"Two tool modules define the tool {tool.name!r}"
                    raise ValueError(msg)
                found[tool.name] = tool
    return dict(sorted(actions.items())), dict(sorted(queries.items()))


def _json_type(annotation: object, where: str) -> JsonSchema:
    """Describe one argument type; an optional type is the same as its inner type.

    ``X | None`` is not nullable in the schema: a caller leaves the property out, which
    keeps the schema usable by providers that reject union types.
    """
    origin = typing.get_origin(annotation)
    args = typing.get_args(annotation)
    if origin in (Union, types.UnionType):
        inner = [arg for arg in args if arg is not type(None)]
        if len(inner) == 1:
            return _json_type(inner[0], where)
        msg = f"{where}: unions of several types cannot be described ({annotation})"
        raise TypeError(msg)
    if origin is list and len(args) == 1 and args[0] in _SCALARS:
        return {"type": "array", "items": {"type": _SCALARS[args[0]]}}
    if isinstance(annotation, type) and issubclass(annotation, enum.Enum):
        return {"type": "string", "enum": [member.value for member in annotation]}
    if annotation in _SCALARS:
        return {"type": _SCALARS[annotation]}
    msg = f"{where}: the type {annotation!r} cannot be described in a tool schema"
    raise TypeError(msg)


def _default(field: dataclasses.Field[Any]) -> object:
    """The JSON value of a field's default, or ``dataclasses.MISSING`` for none."""
    if field.default is not dataclasses.MISSING:
        value = field.default
    elif field.default_factory is not dataclasses.MISSING:
        value = field.default_factory()
    else:
        return dataclasses.MISSING
    if isinstance(value, enum.Enum):
        return value.value
    if isinstance(value, Path):
        return str(value)
    return value


def _build_schema(action: Tool) -> JsonSchema:
    hints = typing.get_type_hints(action.args)
    properties: dict[str, JsonSchema] = {}
    required: list[str] = []
    for field in dataclasses.fields(action.args):
        where = f"{action.args.__name__}.{field.name}"
        description = field.metadata.get("description")
        if not description:
            msg = f"{where}: every argument needs a description (use arg_field)"
            raise TypeError(msg)
        schema = _json_type(hints[field.name], where)
        schema["description"] = description
        default = _default(field)
        if default is dataclasses.MISSING:
            required.append(field.name)
        elif default is not None:
            schema["default"] = default
        properties[field.name] = schema
    if action.writes:
        properties[DRY_RUN_FIELD] = {
            "type": "boolean",
            "default": True,
            "description": (
                "Preview only: report what would change without writing anything "
                "(default true). Pass false to write the files."
            ),
        }
    return {
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }


ACTIONS, QUERIES = _discover()
"""Every generator action and every read-only query by tool name, sorted by name."""

TOOLS: dict[str, Tool] = dict(sorted({**ACTIONS, **QUERIES}.items()))
"""Actions and queries together, sorted by name: the list a client is offered."""

_SCHEMAS: dict[str, JsonSchema] = {
    name: _build_schema(tool) for name, tool in TOOLS.items()
}


def all_actions() -> list[Action]:
    """Every registered action, sorted by name."""
    return list(ACTIONS.values())


def all_tools() -> list[Tool]:
    """Every registered tool (actions and queries), sorted by name."""
    return list(TOOLS.values())


def get_action(name: str) -> Action:
    """The action called ``name``; raises :class:`UnknownActionError` if there is none."""
    try:
        return ACTIONS[name]
    except KeyError:
        known = ", ".join(ACTIONS)
        msg = f"Unknown action {name!r}. Known actions: {known}"
        raise UnknownActionError(msg) from None


def get_tool(name: str) -> Tool:
    """The tool called ``name``; raises :class:`UnknownActionError` if there is none."""
    try:
        return TOOLS[name]
    except KeyError:
        known = ", ".join(TOOLS)
        msg = f"Unknown tool {name!r}. Known tools: {known}"
        raise UnknownActionError(msg) from None


def input_schema(tool: Tool) -> JsonSchema:
    """The JSON Schema of the arguments ``tool`` takes, as a fresh copy.

    Writing actions also get a ``dry_run`` property (default true). ``path`` stays in
    the schema: it names the project directory, relative to the root the tool runs in.
    """
    schema = _SCHEMAS.get(tool.name)
    if schema is None or TOOLS.get(tool.name) is not tool:
        schema = _build_schema(tool)  # a tool that is not registered (tests)
    return copy.deepcopy(schema)


def tool_description(tool: Tool) -> str:
    """The description a tool shows to a model: the summary, plus how writing works."""
    if not tool.writes:
        return tool.summary
    return (
        f"{tool.summary} Previews by default (dry_run is true): "
        "pass dry_run=false to write the files."
    )
