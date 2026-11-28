"""The MCP server: tool definitions and behaviour (SDK-free) and the server adapter.

Everything except ``server.py`` is free of the ``mcp`` SDK, so it is testable without
the optional ``mcp`` extra. ``server.py`` is the only module that imports the SDK.
"""
