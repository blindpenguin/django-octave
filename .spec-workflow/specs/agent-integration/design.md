# Design Document

## Overview

This design adds three thin entry points over one new **action layer**:

```
CLI (Typer)  ─┐
MCP server   ─┼─►  actions registry ─► run_action(name, args, dry_run) ─► existing generators
agent-schema ─┘
```

1. **Action layer** (`django_octave/actions/`): one module per generator command with a frozen args dataclass and a pure `run()` function. A single `run_action()` wrapper handles dry runs, change tracking, rollback and path safety.
2. **MCP adapter** (`django_octave/mcp/`): turns the registry into MCP tools. Optional `[mcp]` extra.
3. **Agent assets** (`django_octave/agent_assets/`) and **`agent-install`** (`django_octave/agent_install/`): the skill, the per-provider file writers, and `agent-schema`.

The generators themselves (`models_gen`, `api_parts`, `frontend_gen`, `celery_gen`, `rendering`, `project`) are **not changed**. Only the command bodies move.

## Steering Document Alignment

### Technical Standards (tech.md)
- Python 3.14+, uv, Typer/Rich for the CLI, Ruff and pytest; no Black/isort/flake8.
- The only new runtime dependency is the optional `mcp` extra. The base install stays Typer, Rich, Jinja2 and libcst.
- No new TOML or JSON libraries: reading uses `tomllib`/`json`; writing uses owned text blocks (see Component 7).

### Project Structure (structure.md)
New top-level packages sit next to `commands/`, `prompts/` and `rendering/`. `commands/` stays Typer-only. Commands are still auto-discovered (`import_command_modules`), so `agent-install` and `agent-schema` need no edit to `cli.py`.

## Code Reuse Analysis

### Existing Components to Leverage
- **`errors.OctaveError`** and the domain subclasses: become the structured error source for MCP (`isError` plus a stable code derived from the class name).
- **`rollback.rollback_on_error` / `_snapshot` / `IGNORED_DIRS`**: the snapshot code is promoted to a public `snapshot_tree()` and reused for change tracking and the scratch copy; all-or-nothing behaviour is unchanged.
- **`commands/_common.resolve_target`, `Target`, `ModelTarget`**: reused unchanged by the action functions.
- **`naming.validate_*`, `safe_names`**: validate every MCP argument before any file is touched.
- **`project.detect.detect_project`, `inspect/model_fields.py`, `fields/parser.py`**: back the read-only `inspect_project` and `list_field_types` tools.
- **`commands/*` bodies**: moved, not rewritten, into `actions/*.py`.

### Integration Points
- **Typer commands** keep their signatures and help text; each calls `run_action()` and prints with Rich.
- **`prompts/`** stays CLI-only. Actions never prompt; a missing value is a `MissingArgumentError(OctaveError, ValueError)`.
- **`formatting.format_written_python`** is the only subprocess (`ruff format`) and runs inside the scratch copy for dry runs, so previews match real output when ruff is present.

## Architecture

### Key decision 1: dry run by scratch copy, not by intercepting writes

`write_text` / `shutil` calls are spread over about 30 sites in the generators. Teaching every site a "dry" mode would be invasive and could drift. Instead:

1. Copy the project root into a temp directory (skipping `IGNORED_DIRS`, symlinks not followed).
2. Run the **real** action there, with its `path` argument pointed at the copy.
3. Diff the copy against the original, then delete the copy.

A dry run is therefore the real run on a copy, so Requirement 2.4 (same files and diffs as the real run) holds by construction. A test asserts it for every action. For `new`, the scratch parent starts empty (or holds a copy of the target when `--force` is used).

Costs: copy time grows with project size (IGNORED_DIRS already excludes `.venv`, `node_modules`, `.git`); the 2 s target is measured in a task. Any absolute path inside generated text would differ between the copy and the real run; `next_steps` use a `{project_root}` placeholder that `run_action` fills with the real path, and a test checks that no generated file embeds the scratch path.

### Key decision 2: one registry; CLI parity enforced by a test

Requirement 8.1 says a new registry entry is exposed by the CLI, MCP and schema export "without further registration code". The MCP server and `agent-schema` can be generated from the registry. The **Typer commands cannot**, if their `--help` output must stay byte-identical (Requirement 1.3) and their option help stays hand-written. So:

- MCP tools and `agent-schema` are derived from the registry (no per-tool code).
- Each Typer command remains hand-written, and a parity test (Requirement 8.2) fails if a registry action has no command, a command has no action, or an option's name, type or default differs from the args dataclass.

**This deviates from the literal wording of 8.1 for the CLI side.** The alternative is to generate Typer signatures from the dataclasses, which removes the parity test but changes `--help` text and short flags (`-f`, `-d`) and makes prompts harder. Reviewer: please confirm the test-enforced parity, or ask for generated signatures.

### Key decision 3: `.octave.toml`-free, SDK-isolated MCP adapter

The MCP Python SDK's handler API differs between major versions (decorator style in v1, constructor parameters and a renamed `FastMCP` in v2, per its migration guide). All SDK imports live in one module, `mcp/server.py`; everything else (tool specs, argument validation, result mapping) is SDK-free and unit-testable. The SDK version and the exact registration calls are **fixed in task 1 of the MCP phase by reading the current SDK docs**, and the extra pins a compatible range.

### Modular Design Principles
- **Single File Responsibility:** one module per action; one per agent target; one per concern in `mcp/`.
- **Component Isolation:** `actions/` imports no Typer, Rich or MCP. `mcp/` imports `actions/` only. `commands/` imports `actions/` only.
- **Service Layer Separation:** args and results are dataclasses; adapters translate, never generate.
- **Utility Modularity:** path sandbox, tree diff, schema export and owned-block editing are separate small modules.

```mermaid
graph TD
    CLI[commands/*.py Typer] --> RUN[actions/runner.py run_action]
    MCP[mcp/server.py] --> RUN
    SCHEMA[commands/agent_schema.py] --> REG[actions/registry.py]
    MCP --> REG
    RUN --> ACT[actions/*.py run]
    ACT --> GEN[models_gen, api_parts, frontend_gen, celery_gen, rendering]
    RUN --> TREE[actions/tree.py snapshot + diff]
    RUN --> SBX[actions/sandbox.py]
    INSTALL[commands/agent_install.py] --> TGT[agent_install/targets/*.py]
    TGT --> ASSETS[agent_assets/ skill + references]
    REG -. generates .-> ASSETS
```

## Components and Interfaces

### 1. `actions/base.py` — types
- **Purpose:** the shared vocabulary.
- **Interfaces:**
  ```python
  @dataclass(frozen=True, slots=True)
  class Action:
      name: str                  # "add_model" (tool name); CLI name derived: "add-model"
      summary: str               # same wording as the command's help first line
      args: type                 # frozen dataclass, field docs in metadata
      run: Callable[..., ActionOutcome]
      writes: bool = True
      force_field: str | None = None   # "force" if the action has one (destructive annotation)

  class FileChange(StrEnum): CREATED, MODIFIED, REWRITTEN_SAME, DELETED
  @dataclass(frozen=True, slots=True)
  class FileDelta: path: str; change: FileChange; diff: str | None

  @dataclass(frozen=True, slots=True)
  class ActionResult:
      ok: bool; dry_run: bool
      created: tuple[str, ...]; modified: tuple[str, ...]; unchanged: tuple[str, ...]; deleted: tuple[str, ...]
      diffs: dict[str, str]
      notes: tuple[str, ...]        # e.g. generated related_name notes
      next_steps: tuple[str, ...]   # commands to run, as text, never run by us
  ```
- **Dependencies:** stdlib only.

### 2. `actions/<name>.py` — one per generator
- **Purpose:** the former command body, minus prompts, Typer and printing.
- **Interfaces:** `AddModelArgs(app, model, fields, path, force)` and `run(args) -> ActionOutcome(notes, next_steps)`, plus an `ACTION = Action(...)` constant. Thirteen actions: `new_project`, `add_app`, `add_model`, `add_serializer`, `add_viewset`, `add_admin`, `add_permission`, `add_action`, `add_task`, `add_celery`, `add_test`, `add_frontend`, `add_frontend_crud`.
- **Dependencies:** the existing generators, `resolve_target`, `naming`.
- **Reuses:** the current command bodies; Rich-rendered summaries become `notes`/`next_steps` strings, and the CLI renders them with the same Markdown as today so output stays identical.

### 3. `actions/runner.py` — `run_action()`
- **Purpose:** the one place that decides real vs. dry run.
- **Interfaces:** `run_action(action, args, *, dry_run=False, root: Path | None = None) -> ActionResult`.
  Steps: validate args (types, required, names) → sandbox check → snapshot (with mtimes) → [dry run: copy to scratch and rewrite `args.path`] → run inside `rollback_on_error` → snapshot again → compute deltas and unified diffs → fill `{project_root}` in `next_steps`.
- **Dependencies:** `rollback`, `tree`, `sandbox`.
- **Reuses:** `rollback.snapshot_tree` (promoted from `_snapshot`).
- **Note:** `REWRITTEN_SAME` ("unchanged") means the file was written with identical bytes, detected by a changed mtime with equal content. This is best effort and documented as such; created/modified/deleted are exact.

### 4. `actions/tree.py`, `actions/sandbox.py`
- **`tree.py`:** `copy_project(root, dest)`, `diff_trees(before, after)` returning `FileDelta`s with `difflib.unified_diff` for text files and "binary file changed" for others.
- **`sandbox.py`:** `resolve_inside(root, candidate)` resolves symlinks and requires `is_relative_to(root)`, raising `PathOutsideRootError(OctaveError)`; `check_no_escaping_symlinks(project)` walks the project once and refuses a symlink that resolves outside it (the existing snapshot silently skips symlinks, which would let a symlinked `apps/` escape).

### 5. `actions/registry.py`
- **Purpose:** `ACTIONS: dict[str, Action]`, built by importing each action module (same `pkgutil` discovery as commands, skipping `_`-prefixed modules), plus `input_schema(action) -> dict` that builds JSON Schema from the args dataclass (types from `get_type_hints`, descriptions from field metadata, `required` from fields without defaults, `path` excluded because the server supplies it).
- **Interfaces:** `get_action(name)`, `all_actions()`, `input_schema(action)`.
- **Dependencies:** stdlib only (no pydantic).

### 6. `mcp/` — the server
- `mcp/tools.py` (SDK-free): `ToolSpec` list built from the registry plus two read-only tools; `call_tool(name, arguments, config) -> ToolResult` that validates arguments, calls `run_action`, maps `OctaveError` to `{isError, code, message}` and success to the structured result.
- `mcp/server.py` (the only SDK importer): registers the tools, sets annotations (`readOnlyHint` true for `inspect_project`, `list_field_types` and every call whose `dry_run` is true by default; `destructiveHint` true only for actions with a `force` field), runs over stdio, logs to stderr, and starts without importing Typer or Rich.
- `mcp/config.py`: allowed root from `--root` / `DJANGO_OCTAVE_MCP_ROOT`, default the working directory.
- **Read-only tools:** `inspect_project(path)` (detect result, apps, models via `inspect/model_fields.py`, marker contents) and `list_field_types()` (from the `fields/parser.py` type table; extracted into a data structure if it is not one already, as a task).
- **Argument safety:** `path` goes through `resolve_inside`; names through `naming`; `dry_run` defaults to `true` for write tools, so an agent must pass `dry_run=false` to write.
- **Console script:** `django-octave-mcp = "django_octave.mcp.server:main"`; if the SDK is missing, `main()` prints "install django-octave[mcp]" to stderr and exits 1.

### 7. `agent_install/` — `agent-install --target …`
- **Purpose:** write skill and MCP config in each provider's format.
- **Interfaces:** `Target` protocol: `plan(root: Path, opts) -> list[PlannedFile]` where each `PlannedFile` is `(relative path, new text, mode)` and `mode` is `whole` (we own the file), `json_key` (merge one `mcpServers` entry), or `block` (owned marked section). `agent_install/apply.py` applies the plan through the same all-or-nothing writer and supports `--dry-run` by returning the diff without writing.
- **Edit modes** (no new dependency):
  - `json_key`: parse JSON, set `mcpServers["django-octave"]`, keep every other key, write with 2-space indent. A file that is not valid JSON is refused, never rewritten.
  - `block`: for Markdown (`AGENTS.md`) and TOML (`.codex/config.toml`, Vibe `config.toml`): text between `<!-- django-octave:begin -->` / `<!-- django-octave:end -->` (or `# >>> django-octave >>>` / `# <<< django-octave <<<` in TOML) is replaced; text outside is never touched. After a TOML edit the result is checked with `tomllib.loads`. If the same table already exists outside the block, the command stops with an error instead of duplicating it.
  - `whole`: files wholly ours (`.cursor/rules/django-octave.mdc`, the skill folder), replaced only with `--force` or when unchanged since we last wrote them (a content hash in a trailing comment line).
- **Targets** (one module each in `agent_install/targets/`, following Requirements 5 and 9–10):
  | `--target` | MCP | Skill / instructions |
  |---|---|---|
  | `claude` | plugin (`.claude-plugin/plugin.json`, `.mcp.json`) or `.mcp.json` entry | `.claude/skills/django-octave/` |
  | `codex` | `[mcp_servers.django-octave]` block in `.codex/config.toml`, with the trust warning | `.agents/skills/django-octave/`, `AGENTS.md` block |
  | `cursor` | `.cursor/mcp.json` (`mcpServers`, `type: "stdio"`) | `.cursor/rules/django-octave.mdc`, `AGENTS.md` block; no `SKILL.md` |
  | `copilot` | workspace `.mcp.json` or `~/.copilot/mcp-config.json` (`mcpServers`); never `.vscode/mcp.json` | `.agents/skills/django-octave/`, `.github/copilot-instructions.md` block |
  | `devin` (alias `windsurf`) | `.devin/mcp_config.json` | `.agents/skills/django-octave/`, `AGENTS.md` block |
  | `vibe` | snippet for `~/.vibe/config.toml` (block edit only with `--path`) | `.agents/skills/django-octave/`, `AGENTS.md` block |
  | `lmstudio` | prints the `mcp.json` snippet and the `lmstudio://add_mcp` deeplink; writes only with `--path` | none |
  | `agents-md` | none | `AGENTS.md` block |
- **User-level files** (`~/.copilot/…`, `~/.vibe/…`, `~/.codex/…`) are never written unless `--path` is given explicitly.
- **Shared skill location:** any target that uses `.agents/skills/` shares one install; a second target finds it identical and reports "unchanged".
- **Server command written into configs:** `uvx --from "django-octave[mcp]" django-octave-mcp` split into `command`/`args` as each format needs; `--server-command` overrides it for pinned or local installs.

### 8. `agent_assets/` — the skill
- **Layout:** `agent_assets/skills/django-octave/SKILL.md` (hand-written, frontmatter `name`, `description`), `references/commands.md` and `references/fields.md` (generated from the registry and the field table), plus `plugin/` templates. Shipped as package data; a wheel-contents test confirms they are included.
- **No drift:** `scripts/sync_agent_assets.py` regenerates the generated files and the repo's Claude plugin folder; a test runs it in check mode and fails on any difference. SKILL.md has a generated block (`<!-- generated:commands -->`) for the command table; the rest is prose.
- **Content rules:** vendor-neutral prose; "prefer the MCP tools if present, otherwise `uvx django-octave …`"; always dry-run first; the follow-up steps (`makemigrations`, `migrate`, tests, Ruff); the small-model note is marked as a recommendation.
- **Claude plugin layout** (`.claude-plugin/plugin.json`, `skills/`, `.mcp.json`): to be checked against the current Claude Code plugin docs when that task starts, not assumed here.

### 9. `commands/agent_schema.py`
- `agent-schema --format json-schema|openai|anthropic` prints the registry as JSON:
  - `json-schema`: `[{"name", "description", "input_schema"}]`
  - `openai`: `[{"type": "function", "function": {"name", "description", "parameters"}}]` (chat-completions tool shape)
  - `anthropic`: `[{"name", "description", "input_schema"}]`
- Adding a format is one function. Tests validate each schema with `jsonschema` (dev dependency only) and compare tool names with the MCP list.

## Data Models

```python
# actions/base.py
ActionOutcome  : notes: tuple[str, ...], next_steps: tuple[str, ...]   # what run() returns
ActionResult   : see Component 1                                       # what run_action() returns

# mcp/tools.py
ToolResult     : is_error: bool, content: ActionResult | ErrorInfo
ErrorInfo      : code: str          # stable: class name of the OctaveError, e.g. "NotOctaveProjectError"
                 message: str       # same text the CLI prints
                 hint: str | None   # e.g. "pass force=true to replace the model"

# agent_install/base.py
PlannedFile    : path: Path, text: str, mode: Literal["whole", "json_key", "block"]
InstallOptions : target: str, root: Path, dry_run: bool, force: bool, user_path: Path | None,
                 server_command: tuple[str, ...]
```

Wire format of a tool result (structured content):
```json
{"ok": true, "dry_run": true,
 "created": ["apps/blog/serializers.py"], "modified": ["apps/blog/models.py"], "unchanged": [],
 "deleted": [], "diffs": {"apps/blog/models.py": "--- a/…\n+++ b/…"},
 "notes": ["…"], "next_steps": ["uv run python manage.py makemigrations blog"]}
```

## Error Handling

### Error Scenarios
1. **Missing required argument (agent or CLI without TTY)** → `MissingArgumentError` naming the argument. CLI keeps its current exit code 2 message; MCP returns `isError` with `code: "MissingArgumentError"`.
2. **Path outside the allowed root, or a symlink escape** → `PathOutsideRootError`; nothing is read or written. MCP returns `isError`.
3. **Expected generator failure** (model exists without force, app missing, marker from a newer version) → the existing `OctaveError`; MCP error text equals the CLI text, plus a `hint` for `force`.
4. **Generator fails half-way** → `rollback_on_error` restores the tree (as today); a dry run only ever touches the scratch copy, which is deleted in a `finally`.
5. **Generated Python does not parse** → existing `GeneratedCodeError`.
6. **MCP SDK not installed** → `django-octave-mcp` prints the install hint to stderr and exits 1.
7. **`agent-install` meets a config file it cannot edit safely** (invalid JSON/TOML, same entry outside our block) → no write, an error naming the file and the fix.
8. **Unexpected exception inside a tool call** → logged with traceback to stderr; the tool returns a generic `isError` ("internal error, see server log") so no path or stack text leaks to the client.

## Testing Strategy

### Unit Testing
- `tree`: diff kinds, `REWRITTEN_SAME` detection, binary files, ignored dirs.
- `sandbox`: traversal, symlink escape, relative paths, `new` target names.
- `registry.input_schema`: types, required fields, descriptions, `path` excluded; every action produces a valid JSON Schema.
- `agent_install` modes: JSON merge keeps unrelated keys; block replace keeps text outside; TOML result parses; refuses invalid files and duplicates; idempotent second run.
- `mcp/tools.py`: argument validation, error mapping, dry-run default, annotations per tool.

### Integration Testing
- **Dry-run equivalence:** for every action, run it dry on a fixture project, then for real on a copy; assert identical created/modified lists and diffs, and no scratch path in any output (Requirement 2.4).
- **CLI regression:** the existing suite and `--help` snapshots pass unchanged after each command is moved (Requirement 1.3); the `test_cli_help` / `test_command_discovery` tests are extended for the new commands.
- **Parity tests (Requirement 8):** registry ⇄ Typer commands ⇄ MCP tool list ⇄ `agent-schema` names ⇄ skill command table.
- **Stdio smoke test:** start `django-octave-mcp` as a subprocess, speak the protocol through the SDK's client, list tools, call `inspect_project` and a dry-run `add_model` on a fixture project; assert stdout carries only protocol traffic. Skipped when the extra is not installed.
- **Wheel test:** build the wheel and assert the skill files and plugin templates are inside.

### End-to-End Testing
- Marked `e2e` like the existing ones: generate a project, call `add_model` through the MCP client with `dry_run=false`, then run the generated project's tests.
- **Manual checks, recorded in the docs with date and version:** one non-Claude client per provider that is practical (LM Studio, Vibe, Codex) against the written config. These cannot run in CI and are listed as such (Requirement: non-Claude client check).

## Performance
- Dry-run copy skips `IGNORED_DIRS`; a task measures a 20-app fixture project and fails the build above 2 s on CI hardware, or the budget is revisited with the numbers.
- Server start-up measured the same way (target under 1 s); heavy imports (`jinja2`, `libcst`) stay lazy as in the current commands.

## Security
- All arguments are validated before use; `path` is resolved and confined to the allowed root; symlink escapes are refused.
- The server never runs `uv`, `pip`, migrations or tests, and never opens a network connection; follow-ups are returned as text.
- Write tools default to `dry_run=true`; `force` is never defaulted on and carries `destructiveHint`.
- Results and errors contain paths relative to the project root only.
- `agent-install` writes outside the project (user-level files) only with an explicit `--path`.

## Rollout / Phasing (feeds the task list)
1. **Phase A, core:** `tree`, `sandbox`, `runner`, `base`; move commands onto actions one by one with the existing suite as the safety net; add `--dry-run` to the CLI.
2. **Phase B, schema:** registry schema generation and `agent-schema`.
3. **Phase C, MCP:** fix the SDK version from its docs, then `mcp/` and the console script plus extra.
4. **Phase D, skill and installer:** assets and sync script, `agent-install` targets one at a time, plugin folder.
5. **Phase E, docs and checks:** `docs/agents/`, README link, manual client checks.

## Open Items for Review
1. **CLI parity by test, not generation** (Key decision 2): deviation from the literal wording of Requirement 8.1.
2. **`REWRITTEN_SAME` is best effort** (mtime-based) while the other categories are exact; acceptable for Requirement 1.1?
3. **Error codes** are class names, so renaming an exception class changes the code agents see; alternative is an explicit `code` attribute on `OctaveError`. Proposed: explicit attribute, defaulting to the class name.
4. **Claude plugin layout and MCP SDK API** are deliberately not specified here; both are read from current docs in their tasks.
