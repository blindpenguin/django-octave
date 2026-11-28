# Devin (formerly Windsurf)

Sets up Devin with the MCP server, the skill and `AGENTS.md`. Windsurf's documentation now lives at docs.devin.ai, so the target is called `devin`; `--target windsurf` still works and says so.

```bash
django-octave agent-install --target devin --dry-run
django-octave agent-install --target devin
```

## What it writes

| File | Content |
|---|---|
| `.devin/mcp_config.json` | A `django-octave` server entry under `mcpServers` (`command`, `args`); other servers are kept |
| `.agents/skills/django-octave/` | The skill |
| `AGENTS.md` | A marked block pointing at the skill |

With `--user-config ~/.config/devin/mcp_config.json` the entry is also written to your user config, with `--root` set to the project. Nothing is written to the legacy `.windsurf/` folders.

Devin asks for approval before running an MCP tool by default.

## What the vendor documentation does not say

- A `type` field for stdio servers (so none is written).
- A project-directory variable, and the directory a stdio server starts in (so the project file has no `--root`).
- Any trust step for project MCP config.


## Checked against

docs.devin.ai: MCP configuration, Devin Local customizations, rules and `AGENTS.md`, skills overview. (checked 2026-11-27).
