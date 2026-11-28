# Mistral Vibe

Sets up [Mistral Vibe](https://docs.mistral.ai/vibe/code/cli/) with the MCP server, the skill and `AGENTS.md`.

```bash
django-octave agent-install --target vibe --dry-run
django-octave agent-install --target vibe
```

## What it writes

| File | Content |
|---|---|
| `.vibe/config.toml` | A marked block with a `[[mcp_servers]]` entry (`name = "django_octave"`, `transport = "stdio"`, `command`, `args`); your own entries and settings are kept |
| `.agents/skills/django-octave/` | The skill |
| `AGENTS.md` | A marked block pointing at the skill |

With `--user-config ~/.vibe/config.toml` the entry is also written to your user config, with `--root` set to the project. If an entry named `django_octave` already exists outside the django-octave block, the command stops instead of adding a second one.

!!! warning "Trusted folders"
    Vibe loads project configuration, `.agents/skills` and `AGENTS.md` only from a trusted folder. It asks the first time you start `vibe` there; `vibe --trust` trusts it for one run, and programmatic mode never prompts. Until then Vibe prints a warning and ignores them. `vibe mcp add` writes only your user config, which is why this target writes the project file itself. If `enable_mcp` is false (an administrator can set it), Vibe blocks all MCP servers.

!!! note "Tool names and approval"
    Vibe lists the tools as `mcp_django_octave.<tool>` (checked on Vibe 3.1.4). An interactive session asks you to approve each tool call; a headless run (`vibe -p`) denies calls that need approval unless you pass `--auto-approve`, so keep `dry_run` on.

## What the vendor documentation does not say

- Which directory a stdio server starts in (so the project entry has no `--root`).
- The exact `--env` syntax of `vibe mcp add`.
- The administrator configuration page.


## Checked against

docs.mistral.ai/vibe/code/cli: MCP servers, configuration, configuration reference, skills, agents, plugins, and safety, approvals and permissions (read as page text). (checked 2026-11-27).
