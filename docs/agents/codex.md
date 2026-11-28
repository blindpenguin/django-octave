# Codex CLI

Sets up the Codex CLI with the MCP server, the skill and `AGENTS.md`.

```bash
django-octave agent-install --target codex --dry-run
django-octave agent-install --target codex
```

## What it writes

| File | Content |
|---|---|
| `.codex/config.toml` | A marked block with `[mcp_servers.django_octave]` (`command`, `args`); your own settings are kept |
| `.agents/skills/django-octave/` | The skill |
| `AGENTS.md` | A marked block pointing at the skill |

With `--user-config ~/.codex/config.toml` the same table is also written to your user config, with `--root` set to the project (a user-level file belongs to no project). Nothing outside the project is written without that option.

The table is named `django_octave` with an underscore: the Codex documentation shows only underscores in server names and gives no rule for others.

!!! warning "Project config needs a trusted project"
    Codex loads a project's `.codex/config.toml` only when the project is trusted. If the server does not appear, trust the project (the Codex config reference lists `projects.<path>.trust_level`) or write your user config with `--user-config`.

## What the vendor documentation does not say

- Which directory a stdio server starts in. The project-level table therefore has no `--root`; the server works in the directory Codex starts it in.
- How a project first becomes trusted (a prompt or a command): the pages read describe only the `trust_level` setting.
- Whether `codex mcp add` can write project-level config.
- The default tool-approval mode, so none is written.


## Checked against

learn.chatgpt.com/docs (reached from developers.openai.com/codex): MCP, config reference, advanced and basic config, skills, AGENTS.md. Most pages were read through summaries. (checked 2026-11-27).
