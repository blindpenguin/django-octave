# Any other agent

For an agent without its own target, `agents-md` writes what many agents read:

```bash
django-octave agent-install --target agents-md
```

| File | Content |
|---|---|
| `AGENTS.md` | A marked block with short instructions that point at the skill; your own text is kept |
| `.agents/skills/django-octave/` | The skill (`SKILL.md` and `references/`) in the shared skills directory |

The block is replaced in place when you run the command again, and nothing else in `AGENTS.md` is touched. The skill is installed once and shared with the targets that read the same directory (`codex`, `devin`, `vibe`).

The MCP server is not configured by this target, because the file format depends on the agent. Start it with `uvx --from 'django-octave[mcp]' django-octave-mcp --root .` and register it the way your agent documents, or use `django-octave agent-schema` for a function-calling API (see [the overview](index.md)).
