# Claude Code

Sets up [Claude Code](https://code.claude.com/docs) with the skill and the MCP server.

```bash
django-octave agent-install --target claude --dry-run
django-octave agent-install --target claude
```

## What it writes

| File | Content |
|---|---|
| `.claude/skills/django-octave/` | The skill (`SKILL.md` and `references/`) |
| `.mcp.json` | A `django-octave` server entry; other servers in the file are kept |

The server is started with `--root ${CLAUDE_PROJECT_DIR:-.}`, Claude Code's variable for the project directory, so it works in your project wherever Claude was launched. Claude Code asks you to approve a project server the first time (run `claude` in the project).

No `CLAUDE.md` is written, on purpose: Claude Code reads a project `AGENTS.md` only when there is no `CLAUDE.md`, so creating one would hide an `AGENTS.md` you already have.

## Or install the plugin

This repository is also a Claude Code plugin marketplace, so you can install the skill and server without running `agent-install`:

```text
/plugin marketplace add blindpenguin/django-octave
/plugin install django-octave@django-octave
```

On Claude Code 2.1.275 or later it is one step: `/plugin install django-octave --marketplace blindpenguin/django-octave`. The plugin version follows the django-octave release.

## What the vendor documentation does not say

The exact syntax of `claude --plugin-dir` and the end of the MCP documentation page were not covered by the pages read; nothing here depends on them.


## Checked against

code.claude.com/docs/en: plugins, plugin manifest reference, plugin marketplaces, skills, MCP, memory. `claude plugin validate` accepts the plugin and the marketplace file. (checked 2026-11-27).
