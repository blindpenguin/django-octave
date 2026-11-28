"""The registry as tool definitions for function-calling APIs.

One small function per provider shape. The MCP server builds its tools from the same
registry, so these definitions and the MCP tool list cannot disagree.
"""

from __future__ import annotations

from collections.abc import Callable
from enum import StrEnum

from django_octave.actions.registry import (
    JsonSchema,
    Tool,
    all_tools,
    input_schema,
    tool_description,
)


class SchemaFormat(StrEnum):
    JSON_SCHEMA = "json-schema"
    OPENAI = "openai"
    ANTHROPIC = "anthropic"


def _json_schema(action: Tool) -> JsonSchema:
    """Plain definition: name, description and the JSON Schema of the arguments."""
    return {
        "name": action.name,
        "description": tool_description(action),
        "input_schema": input_schema(action),
    }


def _openai(action: Tool) -> JsonSchema:
    """The chat-completions function tool shape."""
    return {
        "type": "function",
        "function": {
            "name": action.name,
            "description": tool_description(action),
            "parameters": input_schema(action),
        },
    }


def _anthropic(action: Tool) -> JsonSchema:
    """The Messages API tool shape."""
    return {
        "name": action.name,
        "description": tool_description(action),
        "input_schema": input_schema(action),
    }


_BUILDERS: dict[SchemaFormat, Callable[[Tool], JsonSchema]] = {
    SchemaFormat.JSON_SCHEMA: _json_schema,
    SchemaFormat.OPENAI: _openai,
    SchemaFormat.ANTHROPIC: _anthropic,
}


def export_tools(schema_format: SchemaFormat) -> list[JsonSchema]:
    """Every tool (actions and queries) as a definition in the requested shape, by name."""
    build = _BUILDERS[schema_format]
    return [build(tool) for tool in all_tools()]
