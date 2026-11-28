"""Generator actions: the logic of each command, free of Typer, Rich and MCP.

Every entry point (the CLI, the MCP server, the schema export) calls the same
functions through :func:`django_octave.actions.runner.run_action`.
"""
