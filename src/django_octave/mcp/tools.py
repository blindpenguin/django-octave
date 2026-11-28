"""What each MCP tool does, with no dependency on the ``mcp`` SDK.

``tool_specs`` lists the tools (name, description, JSON Schema, hints) for the server to
advertise. ``call_tool`` runs one: it validates the arguments itself (the SDK does not),
confines the path to the allowed root, runs the action or query, and turns every outcome
into a :class:`ToolResult` that is safe to send to a client: paths are relative to the
root, expected failures carry a stable code, and unexpected ones are reduced to a
generic message with the details only in the log.
"""

from __future__ import annotations

import dataclasses
import enum
import logging
import os
import types
import typing
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Union

from django_octave.actions.base import Action, ActionResult, Query
from django_octave.actions.registry import (
    DRY_RUN_FIELD,
    JsonSchema,
    Tool,
    all_tools,
    get_tool,
    input_schema,
    tool_description,
)
from django_octave.actions.runner import run_action
from django_octave.actions.sandbox import check_no_escaping_symlinks, resolve_inside
from django_octave.errors import EXPECTED_ERRORS, MissingArgumentError, OctaveError
from django_octave.mcp.config import McpConfig

logger = logging.getLogger("django_octave.mcp")

INTERNAL_ERROR = "Internal error; see the server log."


class InvalidArgumentError(OctaveError, ValueError):
    """Raised when a tool is called with an unknown argument or a value of the wrong type."""


@dataclass(frozen=True, slots=True)
class ToolSpec:
    """One tool as the server advertises it."""

    name: str
    description: str
    input_schema: JsonSchema
    read_only: bool
    """The tool never writes (queries). Writing tools can write once ``dry_run`` is false."""
    destructive: bool
    """The tool can overwrite files (it has a ``force`` argument)."""
    open_world: bool = False
    """The tool reaches outside the project (never: no network, no commands)."""


@dataclass(frozen=True, slots=True)
class ToolResult:
    """The outcome of a tool call."""

    is_error: bool
    data: Mapping[str, object]
    """Structured content: the result, or ``{"ok": false, "error": {...}}``."""
    text: str
    """A one-line summary for clients that show text only."""


def tool_specs() -> list[ToolSpec]:
    """Every tool, sorted by name, with its schema and hints."""
    return [
        ToolSpec(
            name=tool.name,
            description=tool_description(tool),
            input_schema=input_schema(tool),
            read_only=isinstance(tool, Query),
            destructive=isinstance(tool, Action) and tool.force_field is not None,
        )
        for tool in all_tools()
    ]


# --- arguments ---------------------------------------------------------------------


def _unwrap(hint: object) -> object:
    """``X | None`` is ``X``: an argument may always be left out."""
    if typing.get_origin(hint) in (Union, types.UnionType):
        inner = [a for a in typing.get_args(hint) if a is not type(None)]
        return _unwrap(inner[0])
    return hint


def _convert(value: object, hint: object, where: str) -> object:
    """Check ``value`` against an argument type, strictly, and turn it into that type."""
    hint = _unwrap(hint)
    if typing.get_origin(hint) is list:
        (item,) = typing.get_args(hint)
        if not isinstance(value, list):
            msg = f"{where} must be a list"
            raise InvalidArgumentError(msg)
        return [_convert(v, item, f"{where}[{i}]") for i, v in enumerate(value)]
    if hint is bool:
        ok = isinstance(value, bool)
    elif hint is int:
        ok = isinstance(value, int) and not isinstance(value, bool)
    elif hint is float:
        ok = isinstance(value, int | float) and not isinstance(value, bool)
        value = float(value) if ok else value  # type: ignore[arg-type]
    elif hint is str or hint is Path:
        ok = isinstance(value, str)
    elif isinstance(hint, type) and issubclass(hint, enum.Enum):
        allowed = [member.value for member in hint]
        if value not in allowed:
            msg = f"{where} must be one of: {', '.join(map(str, allowed))}"
            raise InvalidArgumentError(msg)
        return hint(value)
    else:  # the registry refuses other types, so this is a bug if it happens
        msg = f"{where}: unsupported argument type {hint!r}"
        raise TypeError(msg)
    if not ok:
        expected = getattr(hint, "__name__", str(hint))
        msg = f"{where} must be a {expected}, not {type(value).__name__}"
        raise InvalidArgumentError(msg)
    return Path(value) if hint is Path else value  # type: ignore[arg-type]


def build_arguments(
    tool: Tool, arguments: Mapping[str, object] | None, config: McpConfig
) -> tuple[Any, bool]:
    """Validate ``arguments`` and build the tool's args object; also return ``dry_run``.

    An explicit ``null`` counts as left out. ``path`` is resolved inside the allowed root
    (a relative path is taken relative to it) and refused if it leaves it. Writing tools
    preview unless ``dry_run`` is passed as false.
    """
    given = {
        key: value for key, value in (arguments or {}).items() if value is not None
    }
    allowed = set(input_schema(tool)["properties"])
    unknown = sorted(set(given) - allowed)
    if unknown:
        msg = f"Unknown argument(s): {', '.join(unknown)}. Allowed: {', '.join(sorted(allowed))}"
        raise InvalidArgumentError(msg)

    dry_run = True
    if tool.writes and DRY_RUN_FIELD in given:
        flag = given[DRY_RUN_FIELD]
        if not isinstance(flag, bool):
            msg = f"{DRY_RUN_FIELD} must be a bool, not {type(flag).__name__}"
            raise InvalidArgumentError(msg)
        dry_run = flag

    hints = typing.get_type_hints(tool.args)
    fields = dataclasses.fields(tool.args)
    missing = [
        f.name
        for f in fields
        if f.name not in given
        and f.default is dataclasses.MISSING
        and f.default_factory is dataclasses.MISSING
    ]
    if missing:
        msg = f"Missing required arguments: {', '.join(missing)}"
        raise MissingArgumentError(msg)

    values: dict[str, object] = {}
    for f in fields:
        if f.name == "path":
            raw = given.get("path", ".")
            if not isinstance(raw, str):
                msg = f"path must be a str, not {type(raw).__name__}"
                raise InvalidArgumentError(msg)
            values["path"] = resolve_inside(config.root, raw)
        elif f.name in given:
            values[f.name] = _convert(given[f.name], hints[f.name], f.name)
    return tool.args(**values), dry_run


# --- results -----------------------------------------------------------------------


def _relative(value: object, root: Path) -> Any:  # JSON-shaped data of any depth
    """Replace the allowed root's absolute path with a relative one in every string."""
    prefix = f"{root}{os.sep}"
    if isinstance(value, str):
        return value.replace(prefix, "").replace(str(root), ".")
    if isinstance(value, Mapping):
        return {key: _relative(item, root) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_relative(item, root) for item in value]
    return value


def _hint(tool: Tool, exc: Exception) -> str | None:
    if (
        isinstance(exc, FileExistsError)
        and isinstance(tool, Action)
        and tool.force_field
    ):
        return f"Pass {tool.force_field}=true to replace it."
    return None


def _failure(tool: Tool, exc: Exception, config: McpConfig) -> ToolResult:
    """An expected failure: a stable code, the message and, where there is one, a hint."""
    code = exc.code if isinstance(exc, OctaveError) else type(exc).__name__
    error: dict[str, object] = {
        "code": code,
        "message": _relative(str(exc), config.root),
    }
    hint = _hint(tool, exc)
    if hint:
        error["hint"] = hint
    text = f"{code}: {error['message']}" + (f" {hint}" if hint else "")
    return ToolResult(is_error=True, data={"ok": False, "error": error}, text=text)


def _internal_error() -> ToolResult:
    error = {"code": "InternalError", "message": INTERNAL_ERROR}
    return ToolResult(
        is_error=True, data={"ok": False, "error": error}, text=INTERNAL_ERROR
    )


def _summary(tool: Tool, result: ActionResult) -> str:
    lead = "Preview" if result.dry_run else "Done"
    counts = (
        f"{len(result.created)} created, {len(result.modified)} modified, "
        f"{len(result.unchanged)} rewritten unchanged, {len(result.deleted)} deleted"
    )
    text = f"{lead}: {result.title or tool.name} ({counts})."
    return f"{text} {result.failure}" if result.failure else text


def _project_label(tool: Action, args: Any, root: Path) -> str:
    """The project directory as a path relative to the root, for the next-step text."""
    directory = Path(tool.target(args)).resolve() if tool.target else Path(args.path)
    return directory.relative_to(root).as_posix()


def call_tool(
    name: str, arguments: Mapping[str, object] | None, config: McpConfig
) -> ToolResult:
    """Run the tool ``name``; raises ``UnknownActionError`` if there is no such tool.

    Every other outcome is a :class:`ToolResult`: a failure the caller can cause carries
    a code, message and hint; anything else is logged with its traceback and reported
    only as a generic internal error.
    """
    tool = get_tool(name)
    try:
        args, dry_run = build_arguments(tool, arguments, config)
        if isinstance(tool, Query):
            if isinstance(getattr(args, "path", None), Path) and args.path.is_dir():
                check_no_escaping_symlinks(args.path)
            data = {"ok": True, **tool.run(args)}
            return ToolResult(False, _relative(data, config.root), f"{tool.name}: ok")
        result = run_action(
            tool,
            args,
            dry_run=dry_run,
            root=config.root,
            project_root_label=_project_label(tool, args, config.root),
        )
    except EXPECTED_ERRORS as exc:
        return _failure(tool, exc, config)
    except Exception:
        logger.exception("The tool %s failed unexpectedly", name)
        return _internal_error()
    data = _relative(result.to_dict(), config.root)
    return ToolResult(is_error=not result.ok, data=data, text=_summary(tool, result))
