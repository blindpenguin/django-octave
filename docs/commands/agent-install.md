# agent-install

Set up an AI coding agent to use django-octave: install the skill and register the MCP server in the agent's own configuration. The [agents overview](../agents/index.md) explains the pieces.

## Examples

```bash
uv run django-octave agent-install --target claude --dry-run
uv run django-octave agent-install --target claude
uv run django-octave agent-install --target codex --path ~/projects/shop
uv run django-octave agent-install --target vibe --user-config ~/.vibe/config.toml
uv run django-octave agent-install --target lmstudio
```

## Options

| Option | Default / notes |
|---|---|
| `--target` | Required: `agents-md`, `claude`, `codex`, `copilot`, `cursor`, `devin`, `lmstudio` or `vibe` (`windsurf` is accepted for `devin`) |
| `--path` | Project root (default: `.`). It does not have to be a django-octave project |
| `--user-config` | A user-level config file to write too, for the agents that have one. **Nothing outside the project is written without it** |
| `--server-command` | The command that starts the server (default: `uvx --from 'django-octave[mcp]' django-octave-mcp`) |
| `--force` | Replace files that were edited since django-octave wrote them, or that it did not write |
| `--dry-run` | Show what would change and write nothing |

## How it edits your files

- A file it owns completely (a rule, the skill) ends with a hash line. It is replaced silently only when it is new, identical, or unchanged since django-octave wrote it; otherwise the command stops and says to use `--force`.
- A file you also edit (`AGENTS.md`, `.codex/config.toml`) gets one marked block. Only the text between the markers changes; everything else stays byte for byte.
- A JSON config gets one `django-octave` entry; other servers and keys, their order and the indentation are kept.
- A file that cannot be parsed (invalid JSON or TOML, unbalanced markers) is refused and left alone, and when any file is refused **nothing** is written. If a write fails part-way, the files already written are put back.
- Running the command again changes nothing.
- In a project with an `.octave.toml`, the target is added to its `[agents]` record; a project without one is left without. [`new --agent`](new.md#agents-from-the-start) does the same set-up while creating a project.

Each target writes different files; see its page under [Agents](../agents/index.md#set-up-an-agent).
