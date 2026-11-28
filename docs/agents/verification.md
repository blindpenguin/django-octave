# Verification

Everything the targets write is covered by automated tests that run on every change: the generated files are parsed (JSON, TOML and YAML where they must be valid), existing user content is checked to survive, and every target is run twice to prove the second run changes nothing.

What automated tests cannot show is that a real agent product accepts the result. This page records what was tried in a real client.

| Client | Version | Date | Config used | Result |
|---|---|---|---|---|
| Claude Code | — | 2026-11-27 | the generated plugin and marketplace | `claude plugin validate` passed for both (the plugin lists the MCP server and the skill) |
| LM Studio (MCP server) | 0.4.26 (build 4) | 2026-11-28 | local `command`/`args` entry (`uv run … django-octave-mcp --root <project>`) in `~/.lmstudio/mcp.json`; `POST /api/v1/chat` with `integrations: ["mcp/django-octave"]`, model `mistralai/ministral-3-3b`, an API token and the setting "Allow calling servers from mcp.json" on | **works**: the server started, the model called `inspect_project` through it and named the project's apps. The first attempt showed that LM Studio passes only the text blocks to the model, so the server now sends the structured result as JSON text too. Not checked: the `uvx` form of the command (tried only in Vibe) |
| LM Studio (OpenAI-compatible API) | 0.4.26 (build 4) | 2026-11-28 | `django-octave agent-schema --format openai` (two tools) sent as `tools` to `http://localhost:1234/v1/chat/completions` with `mistralai/ministral-3-3b`; the call was run with the MCP server's `call_tool` | **works**: the model called `inspect_project` with `{"path": "."}` and described the project's apps from the result |
| Mistral Vibe | 3.1.4 | 2026-11-27 | `.vibe/config.toml` block in a freshly generated project, started with `vibe --trust --workdir <project>` | **works**: headless `vibe -p` called `inspect_project` and reported the project's apps and options. The tool shows up as `mcp_django_octave.inspect_project`. Without `--auto-approve` the headless run denies the call ("needs approval, which a headless run cannot give"). Also run with `uvx --from <local checkout>[mcp] django-octave-mcp` as the server command (`--server-command`): the same call worked. Not checked: whether Vibe loaded the skill and `AGENTS.md`, and the user-level `--user-config` entry |
| Codex CLI | not yet tried | | `.codex/config.toml` block | open |

With the setting off, the `integrations` route answers "Permission denied to use plugin 'mcp/django-octave'"; with it on, LM Studio also asks for an API token.

Anything not listed here has not been tried in the real product.
