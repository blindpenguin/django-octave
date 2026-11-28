# Requirements Document

## Introduction

django-octave is a CLI today: a human (or an agent that can run a shell) types `django-octave add-model …`. This spec makes the generator usable from **AI coding agents of any provider**, in two complementary forms:

1. **An agent skill** — a provider-neutral instruction pack (`SKILL.md` + references) that teaches an agent *when* to use each generator command, which flags to pass and what to do afterwards (migrations, tests).
2. **An MCP server** — `django-octave-mcp`, exposing each generator as a typed tool with structured input and output, for agents that have no shell or that benefit from validated arguments and previews.

Neither form may be tied to one vendor. MCP (Model Context Protocol) is the open, multi-vendor transport, and the skill content is plain Markdown with a documented per-tool install path (Claude Code plugin, `AGENTS.md`-style tools, Cursor rules, Copilot instructions, and so on). The generator logic itself stays in one place; the CLI, the MCP server and the skill are three thin entry points over it.

Findings from the current code that shape the requirements:

- Command logic lives inside the Typer command functions (`src/django_octave/commands/*.py`). An MCP tool cannot call it without going through Typer, console output and `typer.Exit`.
- Commands prompt interactively (`src/django_octave/prompts/`) when arguments are omitted. An agent must never hit a prompt.
- There is no preview / dry-run mode, so an agent cannot show a plan before it writes files.
- Domain failures are already modelled as exceptions (`OctaveError` from the `dry-command-layer` spec), which maps cleanly to structured tool errors.

## Alignment with Product Vision

django-octave is an opinionated generator that keeps API stubs, serializers, viewsets, admin, tests and frontend pages in sync. Agents are a growing way to drive such a tool, and an agent that guesses flags or hand-writes boilerplate defeats the point of an opinionated generator. Giving agents a supported, validated route keeps their output identical to what a human gets from the CLI. The package must stay small: the MCP dependency is optional and the skill is documentation only.

## Requirements

### Requirement 1 — Callable generator core (no CLI coupling)

**User Story:** As a maintainer, I want each generator to be a plain Python function that returns a result object, so that the CLI, the MCP server and tests all call the same code.

#### Acceptance Criteria

1. WHEN a generator command is invoked from any entry point THEN the work SHALL be done by a function in a Typer-free, console-free module that takes explicit, already-resolved arguments and returns a result object listing files created, files patched and files unchanged.
2. WHEN that function needs a value that the CLI would prompt for THEN it SHALL raise an `OctaveError` naming the missing argument instead of prompting.
3. WHEN the CLI commands are refactored onto this core THEN `django-octave --help`, every command's output and every generated file SHALL stay byte-identical to today's, and the existing test suite SHALL pass unchanged.
4. WHEN a generator fails with an expected error THEN the core SHALL raise an `OctaveError` subclass and SHALL NOT print or call `sys.exit`.

### Requirement 2 — Preview without writing (dry run)

**User Story:** As an agent user, I want to see what a generator would change before it changes anything, so that I can approve the plan.

#### Acceptance Criteria

1. WHEN a generator core function is called with `dry_run=True` THEN it SHALL NOT create, modify or delete any file and SHALL return the same result object it would return for a real run, including a unified diff per changed file.
2. WHEN the CLI gains `--dry-run` on the `new` and `add*` commands THEN it SHALL print that plan and exit 0 without touching the project.
3. IF a real run would fail (for example the model already exists and `--force` is not set) THEN the dry run SHALL fail with the same error.
4. WHEN a real run and a dry run are given the same arguments on the same project THEN the file list and diffs of the dry run SHALL match what the real run writes.

### Requirement 3 — MCP server exposing the generators as tools

**User Story:** As a user of any MCP-capable agent, I want django-octave available as tools, so that the agent can scaffold and extend my project with validated arguments.

#### Acceptance Criteria

1. WHEN the user installs `django-octave[mcp]` THEN a console script `django-octave-mcp` SHALL start an MCP server over **stdio**, and the base `django-octave` install SHALL NOT depend on the MCP SDK.
2. WHEN the server starts THEN it SHALL expose one tool per generator command (`new_project`, `add_app`, `add_model`, `add_serializer`, `add_viewset`, `add_admin`, `add_permission`, `add_action`, `add_task`, `add_celery`, `add_test`, `add_frontend`, `add_frontend_crud`), each with a JSON Schema derived from the same argument definitions the core uses.
3. WHEN a tool is called THEN it SHALL run the core function with `dry_run` defaulting to `true` for tools that write, and SHALL return structured content: `ok`, files created / patched / unchanged, diffs for a dry run, and `next_steps` (for example "run `makemigrations`").
4. WHEN a tool call fails with an `OctaveError` THEN the server SHALL return a tool error (`isError`) carrying the message and a stable error code, and SHALL NOT crash or print a traceback to stdout.
5. WHEN a tool needs a project directory THEN it SHALL take an explicit `path` argument and resolve it against a configured allowed root; the server SHALL refuse paths outside that root (default: the server's working directory).
6. WHEN the server runs THEN it SHALL write nothing but protocol messages to stdout and SHALL send its logs to stderr.
7. WHEN a read-only helper is useful THEN the server SHALL provide `inspect_project` (detected project, apps, models, `.octave.toml` contents) and `list_field_types` (the supported `name:type:options` syntax), both with no side effects.
8. WHEN a tool is read-only THEN it SHALL be annotated `readOnlyHint: true`; WHEN it writes THEN it SHALL be annotated as non-read-only and `destructiveHint: true` only for the calls with `force`.

### Requirement 4 — Provider-neutral agent skill

**User Story:** As a user of any coding agent, I want a skill that tells my agent how to use django-octave well, so that it picks the right command and finishes the job.

#### Acceptance Criteria

1. WHEN the repository ships the skill THEN it SHALL contain a `SKILL.md` (YAML frontmatter with `name` and `description`, Markdown body) plus referenced files for per-command details, so that it follows the open Agent Skills layout.
2. WHEN an agent reads the skill THEN it SHALL find: which command fits which request, the field-spec syntax, the `--force` and `.octave.toml` semantics, the dry-run-first workflow, and the follow-up steps (`makemigrations`, `migrate`, tests, Ruff).
3. WHEN the MCP server is installed THEN the skill SHALL tell the agent to prefer the MCP tools; WHEN it is not THEN the skill SHALL give the equivalent CLI invocations (`uvx django-octave …`) so the skill works with any agent that can run a shell.
4. WHEN the skill refers to commands, flags or field types THEN those SHALL be checked against the real CLI by a test, so the skill cannot drift from the code.
5. WHEN the skill content is written THEN it SHALL NOT use vendor-specific tool names or syntax in its body; vendor-specific bits SHALL live only in the packaging layer (Requirement 5).

### Requirement 5 — Packaging and install paths per provider

**User Story:** As a user of a given agent, I want a documented, copy-paste way to install django-octave support, so that I am not left to adapt Claude-only instructions.

#### Acceptance Criteria

1. WHEN the repository is released THEN it SHALL provide an installable **Claude Code plugin** (`.claude-plugin/plugin.json`) bundling the skill and an `.mcp.json` entry for `django-octave-mcp`.
2. WHEN a user uses another agent THEN the docs SHALL give, for each of **Codex CLI, Cursor, VS Code / GitHub Copilot, Devin (formerly Windsurf), Mistral Vibe and LM Studio**, the MCP server configuration snippet and where to place the skill content (native skills directory where supported, otherwise a generated `AGENTS.md` / rules / instructions file).
3. WHEN a user runs `django-octave agent-install --target <claude|codex|cursor|copilot|devin|vibe|lmstudio|agents-md> [--path DIR] [--dry-run]` THEN the command SHALL write the skill content and MCP config in that target's format into the project, using the same safe-write and `--force` rules as the other generators.
4. WHEN `agent-install` regenerates files THEN it SHALL touch only the blocks it owns (marked section in shared files such as `AGENTS.md`) and SHALL leave the user's own content intact.
5. WHEN the supported target list or a vendor's file format is documented THEN each entry SHALL state the version of the vendor docs it was checked against, so staleness is visible.
6. WHEN `agent-install` installs the skill for a target whose official docs list `.agents/skills/` as a skill location (per the 2026-11-27 research: Codex, Copilot, Devin, Vibe) THEN it SHALL write the skill once to `.agents/skills/django-octave/` and SHALL NOT duplicate it per target; targets with a different location (Claude: `.claude/skills/`) SHALL use their own.
7. WHEN `agent-install --target cursor` runs THEN it SHALL write the MCP entry to `.cursor/mcp.json` (key `mcpServers`, `type: "stdio"`), a rule file `.cursor/rules/django-octave.mdc` with `description` / `globs` / `alwaysApply` frontmatter, and an `AGENTS.md` block; it SHALL NOT install a `SKILL.md` for Cursor, because Cursor's skills support could not be verified from its official docs.
8. WHEN `agent-install --target copilot` runs THEN it SHALL write the MCP entry to the current Copilot location documented by VS Code (workspace `.mcp.json` or `~/.copilot/mcp-config.json`, key `mcpServers`) and SHALL NOT write the deprecated `.vscode/mcp.json` `servers` format; it SHALL print that the workspace `.mcp.json` may require an experimental VS Code setting.
9. WHEN `agent-install --target devin` runs THEN it SHALL write the MCP entry to `.devin/mcp_config.json` (key `mcpServers`), and the docs SHALL note that Devin still reads the legacy `.windsurf/` rules and skills paths and that `windsurf` is accepted as an alias for `--target devin`.
10. WHEN `agent-install --target codex` runs THEN it SHALL write a `[mcp_servers.django-octave]` table to the project `.codex/config.toml` only after telling the user that Codex loads project config for trusted projects only; the user-level `~/.codex/config.toml` SHALL be touched only with an explicit `--path`.

### Requirement 6 — Function-calling schema export (non-MCP providers)

**User Story:** As a developer building on an API without MCP support, I want the tool definitions as plain JSON Schema, so that I can register them as function tools with my provider.

#### Acceptance Criteria

1. WHEN the user runs `django-octave agent-schema [--format json-schema|openai|anthropic]` THEN it SHALL print the same tool list as the MCP server, in that provider's function-declaration shape.
2. WHEN a tool definition changes THEN the MCP server and the exported schemas SHALL change together, because both are generated from one definition list.
3. WHEN the schemas are exported THEN a test SHALL validate that every schema is valid JSON Schema and that the tool names match the MCP server's.

### Requirement 7 — Documentation

**User Story:** As a new user, I want one docs page that explains the agent options, so that I can choose and set up the right one in a few minutes.

#### Acceptance Criteria

1. WHEN the docs are built THEN a page `docs/agents/` SHALL explain skill vs. MCP vs. schema export, the dry-run-first workflow, the security model (allowed root, `force`), and one setup section per supported provider.
2. WHEN a new command is added to the CLI THEN the docs SHALL state that the tool list is generated, so no manual MCP edit is needed (see Requirement 8).
3. WHEN the README is updated THEN it SHALL link to this page in one line.

### Requirement 8 — No drift between CLI, MCP and skill

**User Story:** As a maintainer, I want a new command to appear in all three entry points automatically, so that they cannot fall out of sync.

#### Acceptance Criteria

1. WHEN a command is added to the core registry THEN it SHALL be exposed by the CLI, the MCP server and `agent-schema` without further registration code.
2. WHEN a CLI command exists that has no core definition (or the reverse) THEN a test SHALL fail.
3. WHEN the skill's command table is out of date THEN a test SHALL fail (see Requirement 4.4).

### Requirement 9 — Mistral Vibe support

**User Story:** As a Mistral Vibe user, I want to install django-octave's MCP server and skill into Vibe, so that Vibe can scaffold my project like any other supported agent.

#### Acceptance Criteria

1. WHEN `agent-install --target vibe` runs THEN it SHALL write a `[[mcp_servers]]` entry with `name`, `transport = "stdio"`, `command` and `args` to a Vibe `config.toml`, and SHALL print which file it wrote. The default SHALL be the user file `~/.vibe/config.toml` (or `$VIBE_HOME`), shown as a snippet unless the user passes an explicit `--path`, because the Vibe docs do not state that a project `.vibe/config.toml` may define `mcp_servers`.
2. WHEN the skill is installed for Vibe THEN it SHALL go to `.agents/skills/django-octave/` (a documented Vibe project skill location, loaded when the folder is trusted), and an `AGENTS.md` block SHALL be offered.
3. IF Vibe's `enable_mcp` setting or an admin-managed config blocks MCP servers THEN the docs SHALL say so and the skill SHALL fall back to the CLI invocation.
4. WHEN a Vibe plugin `mcp.json` is generated THEN it SHALL contain `"$schema": "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json"` and only `mcpServers` besides it, and the docs SHALL state that a Claude Code `.mcp.json` cannot be copied as is, because Vibe loads none of a file's servers if either rule fails.
5. WHEN the MCP transport is documented for Vibe THEN the docs SHALL state that only `stdio`, `http` and `streamable-http` are supported (no SSE), and that `django-octave-mcp` uses stdio.

### Requirement 10 — Local models: LM Studio and OpenAI-compatible servers

**User Story:** As a user running models locally, I want to drive django-octave from LM Studio or any OpenAI-compatible server, so that I can use it without a cloud provider.

#### Acceptance Criteria

1. WHEN `agent-schema --format openai` runs THEN it SHALL print tool definitions in the OpenAI chat-completions function-tool shape, so any server that implements that API can register them; the docs SHALL NOT claim support for a specific runner beyond LM Studio.
2. WHEN `agent-install --target lmstudio` runs THEN it SHALL print the `mcp.json` entry for `django-octave-mcp` (LM Studio follows Cursor's `mcp.json` notation, top-level `mcpServers`) and the in-app route to paste it (Program tab, Install, Edit mcp.json), and SHALL NOT write LM Studio's own config file, because the official docs give no file path; it MAY write that file only when the user passes an explicit `--path`. The printed snippet SHALL be only the server entries, as the docs tell users to paste only the content inside `"mcpServers": { … }`.
3. WHEN the docs describe LM Studio THEN they SHALL state: MCP host support starts at 0.3.17; MCP via the local API needs 0.4.0 or newer; "Allow calling servers from mcp.json" must be on and requires "Require Authentication"; and tool-calling quality depends on the model, with small models sometimes returning malformed calls.
4. WHEN `agent-install --target lmstudio` offers a one-click install THEN it SHALL use the documented `lmstudio://add_mcp?name=<name>&config=<base64 JSON>` deeplink (underscore, bare server object without the `mcpServers` wrapper), generated from the same server definition.
5. WHEN the docs describe LM Studio's OpenAI-compatible endpoint (`http://localhost:1234/v1`, `tools` array on `/v1/chat/completions`) THEN they SHALL state that it is a different route from LM Studio's MCP integration, and that `agent-schema --format openai` serves the former only.
6. WHEN implementation starts THEN the design SHALL record, from the official LM Studio docs, a stdio server example for `mcp.json` (`command`, `args`, `env`): the docs read on 2026-11-27 show only a remote `url` example and say LM Studio follows Cursor's notation, so the stdio form is not documented and SHALL be confirmed against a running LM Studio before it is shipped.
5. WHEN a local model is small THEN the skill SHALL advise preferring the typed MCP tools and dry run over free-form CLI flags; this advice SHALL be marked as a recommendation, not a measured result, until it has been tried.

## Non-Functional Requirements

### Code Architecture and Modularity
- **Single Responsibility Principle**: core (what to generate), CLI adapter, MCP adapter, schema exporter and installer are separate modules under `src/django_octave/`; adapters contain no generation logic.
- **Modular Design**: one tool-definition list is the single source for the CLI options, MCP tools and exported schemas.
- **Dependency Management**: the MCP SDK is an optional extra (`mcp`) imported only by the MCP adapter; the base install, `new` and `add*` do not import it.
- **Clear Interfaces**: the core returns typed result objects (dataclasses); adapters only translate them.

### Performance
- MCP server start-up SHALL be under 1 second on a developer machine and a dry run on a typical project SHALL finish in under 2 seconds, so agents can call it freely.

### Security
- Tools SHALL validate every name with the existing `safe_names` / `naming` validators; no argument is interpolated into a shell command or path unchecked.
- File writes SHALL stay inside the resolved project root (reuse the existing rollback and all-or-nothing writer); path traversal and symlink escapes SHALL be rejected.
- The server SHALL NOT execute generated code, run `pip`/`uv`, or touch the network; follow-up steps are returned as `next_steps` text for the agent or user to run under their own permission model.
- `--force` equivalents SHALL default to off and be clearly flagged in the tool annotations and the skill.
- Tool output SHALL NOT include environment variables or paths outside the project root.

### Reliability
- A failed generation SHALL leave the project unchanged (existing rollback behaviour), in the MCP path as well.
- Repeating a tool call with the same arguments SHALL be idempotent in the same way the CLI is today (same result, or a clear "already exists" error).

### Usability
- Tool names, argument names and descriptions SHALL match the CLI wording so that docs and agent behaviour agree.
- Error messages SHALL name the fix (for example "pass `force=true` to replace the model").
- The skill description SHALL be short and trigger-oriented so that agents load it only for Django REST work with django-octave.

### Compatibility
- Supported Python is 3.14+, as for the package. The MCP server SHALL follow the stable MCP specification revision current at implementation time and be tested against at least one non-Claude client in CI or a documented manual check.
- Vendor-specific file formats are isolated in `agent-install` target definitions so that adding or retiring a provider is a one-file change.

## Out of Scope

- Hosting a remote (HTTP) MCP server or any authentication layer; stdio only in this spec.
- Running migrations, tests or installs on the user's behalf.
- Letting the agent write arbitrary files through the server; only generator output is written.
- Telemetry of any kind.

- Local runners other than LM Studio (Ollama, llama.cpp, vLLM) get no dedicated target in this spec. They are reachable through `agent-schema --format openai` or through an MCP-capable client of the user's choice; dedicated support can be added later as one `agent-install` target file.

## Decisions (resolved during review)

1. **Packaging:** the MCP server ships as the optional extra `django-octave[mcp]`, not a separate distribution.
2. **`agent-install`:** lives in the CLI.
3. **Providers:** Claude Code, Codex CLI, Cursor, VS Code / GitHub Copilot, **Devin** (formerly Windsurf; `windsurf` kept as an alias), plain `AGENTS.md`, **Mistral Vibe** and **LM Studio**; local use otherwise via the OpenAI-compatible schema export.
4. **Gemini CLI dropped.** Its official docs carry a banner saying it was replaced by Antigravity CLI on 2026-06-18; no target is provided.
5. **Cursor** gets MCP, a `.mdc` rule and `AGENTS.md`, but no `SKILL.md`: its official skills pages returned 404 on 2026-11-27.

## Provider research (official docs read on 2026-11-27)

| Target | MCP config | Skills | Instructions |
|---|---|---|---|
| Codex CLI | `[mcp_servers.<name>]` in `~/.codex/config.toml` or trusted-project `.codex/config.toml` | `.agents/skills` (repo, `~/`) | `AGENTS.md` |
| Cursor | `.cursor/mcp.json` or `~/.cursor/mcp.json`, `mcpServers`, `type: "stdio"` | not verified | `.cursor/rules/*.mdc`, `AGENTS.md` |
| Copilot (VS Code) | workspace `.mcp.json` or `~/.copilot/mcp-config.json`, `mcpServers`; `.vscode/mcp.json` (`servers`) deprecated | `.github/skills`, `.agents/skills` | `.github/copilot-instructions.md`, `AGENTS.md` |
| Devin | `.devin/mcp_config.json`, `~/.config/devin/mcp_config.json`, `mcpServers` | `.devin/skills`, `.agents/skills`, legacy `.windsurf/skills` | `AGENTS.md`, `.devin/rules/*.md` |
| Mistral Vibe | `[[mcp_servers]]` in `~/.vibe/config.toml`; plugin `mcp.json` with exact `$schema` | `.vibe/skills`, `.agents/skills` | `AGENTS.md` |
| LM Studio | `mcp.json` (Cursor notation), edited in-app; path undocumented | n/a | n/a |

Docs sources: developers.openai.com/codex (now redirecting to learn.chatgpt.com), cursor.com/docs, code.visualstudio.com/docs, docs.devin.ai (redirected from docs.windsurf.com), docs.mistral.ai/vibe, lmstudio.ai/docs.

## Items still open for the design

Not stated in the official docs read, to be confirmed (against a running tool where possible) before the matching `agent-install` target ships:
- Codex: how a project becomes trusted; whether `codex mcp add` can write project-scoped config; the exact skills directory list (read from a summary, not verbatim).
- Copilot: the date and exact conditions of the `.mcp.json` move; skills frontmatter limits (from a summary, not verbatim).
- Devin: whether the legacy Cascade agent reads the same files.
- Vibe: whether a project `.vibe/config.toml` may define `mcp_servers`; the `--env` syntax of `vibe mcp add`.
- LM Studio: `mcp.json` path per OS, and a stdio example (Requirement 10.6).
- Cursor: whether `SKILL.md` is supported at all (out of scope here).
