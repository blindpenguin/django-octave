"""The MCP server: advertises the tools and serves them over stdio.

This is the only module that uses the ``mcp`` SDK, and it imports it lazily (inside the
functions that need it), so the module itself imports without the optional ``mcp`` extra
and ``main`` can say how to install it instead of failing with a traceback. Nothing here
writes to stdout: stdout is the protocol, and every log line goes to stderr.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Sequence
from typing import TYPE_CHECKING

from django_octave.actions.registry import UnknownActionError
from django_octave.mcp.config import ENV_ROOT, InvalidRootError, McpConfig
from django_octave.mcp.tools import INTERNAL_ERROR, ToolResult, call_tool, tool_specs

if TYPE_CHECKING:
    from mcp.server import Server

logger = logging.getLogger("django_octave.mcp")

SERVER_NAME = "django-octave"
INSTALL_HINT = (
    "django-octave-mcp needs the optional 'mcp' extra. Install it with "
    "pip install 'django-octave[mcp]', or run it with "
    "uvx --from 'django-octave[mcp]' django-octave-mcp"
)
_LOG_LEVELS = ("debug", "info", "warning", "error")


def build_server(config: McpConfig) -> Server:
    """The low-level server with every tool registered; needs the ``mcp`` extra."""
    import anyio
    from mcp.server import Server, ServerRequestContext
    from mcp.types import (
        INVALID_PARAMS,
        CallToolRequestParams,
        CallToolResult,
        ListToolsResult,
        PaginatedRequestParams,
        TextContent,
        Tool,
        ToolAnnotations,
    )

    from django_octave.project.marker import current_version
    from mcp import MCPError

    tools = [
        Tool(
            name=spec.name,
            description=spec.description,
            input_schema=spec.input_schema,
            annotations=ToolAnnotations(
                read_only_hint=spec.read_only,
                destructive_hint=spec.destructive,
                open_world_hint=spec.open_world,
            ),
        )
        for spec in tool_specs()
    ]
    # One tool at a time: two calls on the same project must not interleave their writes.
    lock = anyio.Lock()

    def reply(result: ToolResult) -> CallToolResult:
        return CallToolResult(
            # Clients that pass only the text blocks to the model (LM Studio does) would
            # otherwise see "inspect_project: ok" and none of the data, so the structured
            # result is repeated as JSON text, as the MCP specification recommends.
            content=[
                TextContent(type="text", text=result.text),
                TextContent(type="text", text=json.dumps(result.data, indent=2)),
            ],
            structured_content=dict(result.data),
            is_error=result.is_error,
        )

    async def list_tools(
        ctx: ServerRequestContext, params: PaginatedRequestParams | None
    ) -> ListToolsResult:
        return ListToolsResult(tools=tools)

    async def run_tool(
        ctx: ServerRequestContext, params: CallToolRequestParams
    ) -> CallToolResult:
        logger.info("Tool call: %s", params.name)
        try:
            async with lock:
                result = await anyio.to_thread.run_sync(
                    call_tool, params.name, params.arguments, config
                )
        except UnknownActionError as exc:
            raise MCPError(INVALID_PARAMS, str(exc)) from exc
        except Exception:
            # call_tool reports its own failures; this is a bug in the layer around it.
            logger.exception("Tool call %s failed outside the tool", params.name)
            return CallToolResult(
                content=[TextContent(type="text", text=INTERNAL_ERROR)], is_error=True
            )
        return reply(result)

    return Server(
        SERVER_NAME,
        version=current_version(),
        on_list_tools=list_tools,
        on_call_tool=run_tool,
    )


async def serve(config: McpConfig) -> None:
    """Serve the tools over stdio until the client disconnects."""
    from mcp.server.stdio import stdio_server

    server = build_server(config)
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream, write_stream, server.create_initialization_options()
        )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="django-octave-mcp",
        description=(
            "Serve django-octave's generators as MCP tools over stdio. Every tool call "
            "is confined to one root directory and previews by default."
        ),
    )
    parser.add_argument(
        "--root",
        metavar="DIR",
        help=f"Directory the tools may work in (default: ${ENV_ROOT}, else the working directory).",
    )
    parser.add_argument(
        "--log-level",
        choices=_LOG_LEVELS,
        default="warning",
        help="Verbosity of the log on stderr (default: warning).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    """Console-script entry point: parse the options, check the extra, and serve."""
    args = _parser().parse_args(argv)
    logging.basicConfig(
        stream=sys.stderr,
        level=getattr(logging, args.log_level.upper()),
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )
    try:
        config = McpConfig.resolve(args.root)
    except InvalidRootError as exc:
        print(f"django-octave-mcp: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    try:
        import anyio

        import mcp  # noqa: F401 - checked here so a missing extra gives a hint
    except ImportError as exc:
        print(INSTALL_HINT, file=sys.stderr)
        raise SystemExit(1) from exc
    logger.info("Serving django-octave tools inside %s", config.root)
    anyio.run(serve, config)
