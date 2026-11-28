"""``lmstudio``: a snippet to paste into LM Studio's ``mcp.json`` and a one-click deeplink.

LM Studio is an app, not a project tool, so nothing is written into the project. The
user's own ``mcp.json`` is written only with ``--user-config``.

Facts from the LM Studio documentation (lmstudio.ai/docs/app/mcp, /app/mcp/deeplink,
/developer/core/mcp and the announcement post, read 2026-11-27) that shape this target:

* LM Studio is an MCP host since 0.3.17 and "follows Cursor's ``mcp.json`` notation",
  top-level key ``mcpServers``; opening it: Program tab, Install, Edit mcp.json. When
  pasting by hand, "copy only the content after ``"mcpServers": {`` and before the
  closing ``}``".
* The deeplink is ``lmstudio://add_mcp?name=<name>&config=<base64 JSON>``; the docs'
  own example decodes to a bare server object (no name, no ``mcpServers`` wrapper).
* Using the servers from the local API needs 0.4.0 or newer and the setting "Allow
  calling servers from mcp.json".
* NOT DOCUMENTED: any local (``command`` / ``args`` / ``env``) entry. Every example shown
  is a remote ``url`` entry. The entry here follows the Cursor notation the docs point to
  and is flagged as unconfirmed in the output.
"""

from __future__ import annotations

import base64
import json
from urllib.parse import quote

from django_octave.agent_install.base import (
    SERVER_NAME,
    InstallOptions,
    InstallPlan,
    JsonKey,
    PlannedFile,
    Target,
)
from django_octave.agent_install.targets.server_entry import stdio_entry

NOTES = (
    "UNCONFIRMED: LM Studio's documentation shows only remote (`url`) servers, never a "
    "local `command`/`args` entry. This entry follows the Cursor notation LM Studio says "
    "it uses; check that the server starts in LM Studio before relying on it.",
    "To add it by hand: Program tab in the right sidebar, Install, Edit mcp.json, then "
    'paste the lines below inside `"mcpServers": { … }` (only the entry, not the '
    "braces around it). LM Studio's announcement post puts the file at "
    "`~/.lmstudio/mcp.json` (`%USERPROFILE%/.lmstudio/mcp.json` on Windows); use the "
    "in-app editor to be safe.",
    "MCP servers need LM Studio 0.3.17 or newer. Using them from LM Studio's local API "
    'needs 0.4.0 or newer and the setting "Allow calling servers from mcp.json".',
    "The program the entry starts (`uvx`) must be installed on your machine.",
    "How well tools work depends on the model and its chat template; smaller models can "
    "return malformed tool calls.",
)


def deeplink(entry: dict[str, object]) -> str:
    """``lmstudio://add_mcp`` link that installs ``entry`` (a bare server object)."""
    config = base64.b64encode(
        json.dumps(entry, separators=(",", ":")).encode()
    ).decode()
    return f"lmstudio://add_mcp?name={quote(SERVER_NAME, safe='')}&config={quote(config, safe='')}"


def snippet(entry: dict[str, object]) -> str:
    """The entry to paste inside ``"mcpServers": { … }``, without the wrapping braces."""
    body = json.dumps({SERVER_NAME: entry}, indent=2)
    return "\n".join(body.splitlines()[1:-1])  # drop the outer { and }


def _plan(options: InstallOptions) -> InstallPlan:
    # The app has no project, so the server is told which project to work in.
    entry = stdio_entry(options.server_command, str(options.root), with_type=False)
    files = []
    if options.user_path is not None:
        key = JsonKey(("mcpServers", SERVER_NAME), entry)
        files.append(PlannedFile(options.user_path, key, user_level=True))
    section = "\n".join(
        [
            "## Paste into mcp.json",
            "",
            "```json",
            snippet(entry),
            "```",
            "",
            "## Or install with one click",
            "",
            f"`{deeplink(entry)}`",
        ]
    )
    return InstallPlan(files=tuple(files), notes=NOTES, sections=(section,))


TARGET = Target(
    name="lmstudio",
    summary="A snippet and a deeplink for LM Studio's mcp.json (a file only with --user-config).",
    plan=_plan,
)
