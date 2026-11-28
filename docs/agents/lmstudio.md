# LM Studio

LM Studio is an app that runs models locally, with no project folder, so `agent-install --target lmstudio` writes **nothing into your project**. It prints what to paste.

```bash
django-octave agent-install --target lmstudio
```

## What it prints

- A server entry for LM Studio's `mcp.json`, to paste **inside** `"mcpServers": { … }` (only the entry, not the braces around it). In the app: Program tab, Install, Edit mcp.json.
- A one-click link, `lmstudio://add_mcp?name=django-octave&config=…`, whose `config` is the same entry, base64-encoded.
- The entry starts the server with `--root` set to the project you ran the command in, because the app has no project of its own.

With `--user-config <path to mcp.json>` the entry is written to that file instead, keeping the other servers in it. LM Studio's announcement post puts the file at `~/.lmstudio/mcp.json` (`%USERPROFILE%/.lmstudio/mcp.json` on Windows); the in-app editor is the safer route.

!!! warning "Unconfirmed"
    LM Studio's documentation shows only remote (`url`) servers. It never shows a local `command`/`args` entry. The entry here follows the Cursor `mcp.json` notation that LM Studio says it uses. A local entry of this shape started in LM Studio on 2026-11-28 and a model called a tool through it. See [Verification](verification.md).

## Good to know

- MCP servers need LM Studio 0.3.17 or newer. Using them from LM Studio's local API needs 0.4.0 or newer and the setting **Allow calling servers from mcp.json**.
- The program the entry starts (`uvx`) must be installed.
- How well tools work depends on the model and its chat template; smaller models can return malformed tool calls. Keep the preview step on.

## Without MCP: the OpenAI-compatible API

LM Studio's local server speaks the OpenAI chat-completions API (`http://localhost:1234/v1`) and accepts tools in the usual `tools` array. The same tool definitions are available as JSON:

```bash
django-octave agent-schema --format openai
```

That route only gives the model the tool *definitions*; your own code has to run the calls (for example with the `call_tool` function the MCP server uses). LM Studio's MCP integration through its API (`/api/v1/chat` with `integrations`) is a separate route and needs the setting above.

## Checked against

lmstudio.ai/docs (app MCP, deeplink, developer MCP, remote MCP) and the LM Studio MCP announcement post (checked 2026-11-27).
