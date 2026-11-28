# Using django-octave with AI coding agents

django-octave can be driven by an AI coding agent instead of (or next to) a person at a terminal. Three pieces make that work, and they all use the same generators, so an agent gets exactly the files you would get from the command line.

| Piece | What it is | Use it when |
|---|---|---|
| **Skill** | A short guide (`SKILL.md` plus reference files) that tells an agent which generator to use, in what order, and what to run afterwards | Your agent reads skills or `AGENTS.md` |
| **MCP server** | `django-octave-mcp`: every generator as a tool with a typed schema, and three read-only tools to look around | Your agent speaks the Model Context Protocol |
| **Tool definitions** | `django-octave agent-schema` prints the same tools as JSON for function-calling APIs | You call a model API yourself, or the agent has no MCP support |

[`agent-install`](../commands/agent-install.md) sets up the first two for a specific agent. The skill is plain Markdown and the server is an open protocol, so nothing here is tied to one vendor.

## Preview first

Every tool that writes files **previews by default**: it returns the files it would create or change, with a diff for each changed file, and writes nothing until it is called again with `dry_run=false`. On the command line the same thing is `--dry-run` (see [Previewing changes](../concepts/dry-run.md)). The skill tells agents to preview, read, then write.

## The MCP server

!!! warning "Not on PyPI yet"
    The default command below installs `django-octave[mcp]` from PyPI, where the package is not published yet (checked 2026-11-28), so it cannot start for anyone else. Until it is, pass your own command with `agent-install --server-command`, for example `uvx --from /path/to/django-octave[mcp] django-octave-mcp` for a local checkout.

```bash
uvx --from 'django-octave[mcp]' django-octave-mcp --root .
```

The `mcp` extra is optional; without it the rest of django-octave does not depend on the MCP SDK. Options:

| Option | Meaning |
|---|---|
| `--root DIR` | The only directory the tools may work in. Default: `$DJANGO_OCTAVE_MCP_ROOT`, else the working directory |
| `--log-level` | `debug`, `info`, `warning` (default) or `error`; logs go to stderr, stdout carries only the protocol |

There are 16 tools: the 13 generators (`new_project`, `add_app`, `add_model`, `add_serializer`, `add_viewset`, `add_permission`, `add_action`, `add_admin`, `add_test`, `add_celery`, `add_task`, `add_frontend`, `add_frontend_crud`) and three that change nothing: `inspect_project` (version and options from `.octave.toml`, apps, models, fields), `list_field_types` (the field syntax) and `check_project` (the [doctor](../commands/doctor.md): findings about the project's structure). `django-octave agent-schema` lists them all with their arguments.

### What the server will and will not do

- Every call is confined to the `--root` directory. A path that leaves it, directly or through a symlink, is refused and nothing is written.
- Results and errors never contain the root's absolute path.
- It never runs `uv`, `pip`, migrations or tests, and never opens a network connection. Follow-up steps come back as text (`next_steps`) for the agent or you to run.
- `force=true` replaces what exists. It is never on by default and the tools are marked as able to overwrite.
- Every result is sent twice: as structured data and as JSON text, because some clients (LM Studio, for one) pass only the text to the model.
- Failures you can cause (a model that already exists, a bad name) come back as tool errors with a code and a hint. Anything unexpected is logged on stderr and reported only as a generic internal error.

## Set up an agent

```bash
django-octave agent-install --target claude --dry-run   # see what would be written
django-octave agent-install --target claude
```

You can also do this while creating the project: `django-octave new myapi --agent claude` (see [Agents from the start](../commands/new.md#agents-from-the-start)).

It writes only files inside your project, edits only its own marked blocks in files you also edit, refuses a file it cannot parse, and changes nothing when run twice. See [`agent-install`](../commands/agent-install.md) for the options.

| Target | What it sets up | Page |
|---|---|---|
| `claude` | Skill in `.claude/skills`, server in `.mcp.json`; also a ready-made plugin | [Claude Code](claude.md) |
| `codex` | Server in `.codex/config.toml`, skill in `.agents/skills`, `AGENTS.md` | [Codex CLI](codex.md) |
| `cursor` | Server in `.cursor/mcp.json`, a rule in `.cursor/rules`, `AGENTS.md` (no skill) | [Cursor](cursor.md) |
| `copilot` | Server in `.mcp.json`, skill in `.github/skills`, `.github/copilot-instructions.md` | [GitHub Copilot in VS Code](copilot.md) |
| `devin` (also `windsurf`) | Server in `.devin/mcp_config.json`, skill in `.agents/skills`, `AGENTS.md` | [Devin / Windsurf](devin.md) |
| `vibe` | Server in `.vibe/config.toml`, skill in `.agents/skills`, `AGENTS.md` | [Mistral Vibe](vibe.md) |
| `lmstudio` | A snippet and a one-click link for LM Studio's `mcp.json` | [LM Studio](lmstudio.md) |
| `agents-md` | `AGENTS.md` and the skill in `.agents/skills`, for any other agent | [Any other agent](agents-md.md) |

Each page says which vendor documentation it was checked against and on which date. Agent products change quickly: where a vendor's documentation does not say something, the page says so instead of guessing.

## Models you run yourself

[LM Studio](lmstudio.md) has its own target. Any other server that offers an OpenAI-compatible tool-calling API can use the same tools through `django-octave agent-schema --format openai`. There is no dedicated target for other local runners; an MCP-capable client of your choice can use the server above. How well tool calling works depends on the model and its chat template, and smaller models can return malformed calls, so keep the preview step on.

## Verification

The targets are generated from each vendor's documentation and covered by automated tests. What has been tried in a real client is recorded on [Verification](verification.md).
