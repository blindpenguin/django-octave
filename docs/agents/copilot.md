# GitHub Copilot in VS Code

Sets up GitHub Copilot in VS Code with the MCP server, the skill and instructions.

```bash
django-octave agent-install --target copilot --dry-run
django-octave agent-install --target copilot
```

## What it writes

| File | Content |
|---|---|
| `.mcp.json` | A `django-octave` server entry under `mcpServers` |
| `.github/skills/django-octave/` | The skill |
| `.github/copilot-instructions.md` | A marked block pointing at the skill |

With `--user-config ~/.copilot/mcp-config.json` the entry is also written to your user config (shared with Copilot CLI on the same host), with `--root` set to the project.

`.vscode/mcp.json` is **never written**: VS Code documents it as the format of the deprecated Local harness (removal announced for February 2027) and says to use the native Copilot locations instead.

!!! note "Experimental setting"
    VS Code's "MCP: Add Server" offers the workspace `.mcp.json` only while the experimental setting `chat.mcp.workspaceRootConfig.enabled` is on. A `.mcp.json` that already exists stays available when it is off.

## What the vendor documentation does not say

- The default of that experimental setting.
- How VS Code asks you to trust a server defined in `.mcp.json`.
- Whether `${workspaceFolder}` expands in the portable `.mcp.json` (so the server has no `--root` and works in the directory VS Code starts it in).
- Whether Copilot CLI reads the workspace `.mcp.json`.


## Checked against

code.visualstudio.com/docs: MCP configuration reference, MCP servers, custom instructions and agent skills (pages footed 11/25/2026). (checked 2026-11-27).
