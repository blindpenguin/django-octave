"""The MCP server entry that an agent's config file holds, built from the start command."""

from __future__ import annotations

import json
from collections.abc import Sequence


def stdio_entry(
    command: Sequence[str], root: str | None = None, *, with_type: bool = True
) -> dict[str, object]:
    """``{"type": "stdio", "command": ..., "args": [...]}`` for ``command``.

    ``root`` is appended as ``--root <root>`` so the server works in the project and not
    wherever the agent happened to start it; a command that already names a ``--root`` is
    left as the user wrote it.
    """
    program, *args = command
    if root is not None and "--root" not in args:
        args += ["--root", root]
    entry: dict[str, object] = {"command": program, "args": args}
    return {"type": "stdio", **entry} if with_type else entry


def toml_string(value: str) -> str:
    """``value`` as a TOML basic string (JSON escapes are valid TOML escapes)."""
    return json.dumps(value, ensure_ascii=False)


def toml_array(values: Sequence[str]) -> str:
    """``values`` as a one-line TOML array of strings."""
    return "[" + ", ".join(toml_string(v) for v in values) + "]"
