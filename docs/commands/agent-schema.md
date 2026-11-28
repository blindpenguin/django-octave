# agent-schema

Print every django-octave tool as a JSON definition, for function-calling APIs and for agents without MCP support. These are the same 15 tools the [MCP server](../agents/index.md#the-mcp-server) offers.

## Examples

```bash
uv run django-octave agent-schema
uv run django-octave agent-schema --format openai > tools.json
```

## Options

| Option | Default / notes |
|---|---|
| `--format` | `json-schema` (default), `openai` or `anthropic` |

| Format | Shape of each tool |
|---|---|
| `json-schema` | `{"name", "description", "input_schema"}` |
| `anthropic` | `{"name", "description", "input_schema"}` (the Messages API tool shape) |
| `openai` | `{"type": "function", "function": {"name", "description", "parameters"}}` (the chat-completions tool shape) |

Only JSON is printed on stdout. Every writing tool has a `dry_run` argument that defaults to `true`. The definitions say what to send; running a call is up to you.
