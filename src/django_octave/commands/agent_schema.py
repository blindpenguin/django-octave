"""``django-octave agent-schema`` — the generators as function-calling tool definitions."""

from __future__ import annotations

import json
from typing import Annotated

import typer

from django_octave.actions.schema_export import SchemaFormat, export_tools
from django_octave.cli import app


@app.command("agent-schema")
def agent_schema_cmd(
    schema_format: Annotated[
        SchemaFormat,
        typer.Option(
            "--format",
            help="Shape of the definitions: json-schema, openai or anthropic.",
            case_sensitive=False,
        ),
    ] = SchemaFormat.JSON_SCHEMA,
) -> None:
    """Print every generator as a tool definition (JSON) for function-calling APIs."""
    typer.echo(json.dumps(export_tools(schema_format), indent=2, ensure_ascii=False))
