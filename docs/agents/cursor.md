# Cursor

Sets up [Cursor](https://cursor.com/docs) with the MCP server and a rule. There is no skill for Cursor.

```bash
django-octave agent-install --target cursor --dry-run
django-octave agent-install --target cursor
```

## What it writes

| File | Content |
|---|---|
| `.cursor/mcp.json` | A `django-octave` server entry (`type: "stdio"`, `--root ${workspaceFolder}`); other servers are kept |
| `.cursor/rules/django-octave.mdc` | A rule with the tool table and field syntax; frontmatter `description`, `globs` (`apps/**/*.py,config/**/*.py`) and `alwaysApply: false` |
| `AGENTS.md` | A marked block pointing at the rule |

Rules must be `.mdc` files: a plain `.md` in `.cursor/rules` is ignored by Cursor. With `--user-config ~/.cursor/mcp.json` the same entry is written to your global file (`${workspaceFolder}` resolves per project).

No skill is installed because Cursor's skills documentation could not be read (its pages answered 404); the rule carries the guidance on its own.

## What the vendor documentation does not say

- Whether a rule with both a `description` and `globs` is attached automatically, offered to the agent, or both.
- Whether Cursor asks you to enable a project server.


## Checked against

cursor.com/docs/context/mcp and cursor.com/docs/rules. (checked 2026-11-27).
