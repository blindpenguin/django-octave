# Design Document

## Overview

`new` gets a final step that sets up the chosen agents by calling the same planning and apply code as `agent-install`. That code moves into one small service function used by both commands, so no target logic is copied. The choice is recorded in `.octave.toml` through a new `agents` list on the marker.

Because a dry run of an action is the real run on a scratch copy (`actions/runner.py`), the agent files show up in `new --dry-run` without extra code.

## Steering Document Alignment

### Technical Standards (tech.md)
All-or-nothing writes (`apply_plan` plans first and restores on failure; `rollback_on_error` around the action), frozen dataclasses, no new dependency, CLI/action/MCP parity through the action layer.

### Project Structure (structure.md)
Service next to the targets in `agent_install/`; option plumbing in `actions/new_project.py`, `commands/new.py`, `prompts/new_project.py`, `options.py`; marker in `project/marker.py`.

## Code Reuse Analysis

### Existing Components to Leverage
- **`get_target`, `TARGETS`, `Target.plan`, `apply_plan`**: unchanged; they do the planning and the writing.
- **`DEFAULT_SERVER_COMMAND`, `InstallOptions`**: the defaults of the new options come from here.
- **`_later_steps` in `new_project.py`**: the agent step is added as the last step; failure handling is the existing pattern (return a message, keep the project).
- **`update_features` pattern in `project/marker.py`**: `update_agents` is its sibling (no marker, no write).
- **Action registry and schema**: `agents` and `agent_server_command` become fields of `NewProjectArgs`, so the MCP tool and `agent-schema` pick them up.

### Integration Points
- **`commands/agent_install.py`**: shrinks to option parsing plus a call to the service.
- **`inspect_project`**: already dumps the marker with `dataclasses.asdict`, so the new `agents` field appears without a code change there (checked by a test).

## Architecture

```mermaid
graph TD
    CLI[new --agent / prompt] --> ARGS[NewProjectArgs.agents, agent_server_command]
    MCP[new_project tool] --> ARGS
    ARGS --> RUN[new_project.run]
    RUN -->|1 validate names and command| V[resolve_agents]
    RUN -->|2 project, frontend, crud, celery| LATER[_later_steps]
    LATER -->|3 last| SVC[install_target per agent]
    SVC --> PLAN[Target.plan] --> APPLY[apply_plan]
    SVC --> MARK[update_agents in .octave.toml]
    AI[agent-install] --> SVC
```

### Modular Design Principles
- **Single File Responsibility**: `agent_install/service.py` plans, applies and records one target; commands and actions only collect options.
- **Component Isolation**: the marker knows names (validated by pattern), not targets; the service checks names against `TARGETS` before recording.

## Components and Interfaces

### `agent_install/service.py` (new)
- `resolve_agents(names: Sequence[str]) -> tuple[str, ...]`: canonical target names via `get_target(name).name`, deduplicated, sorted; an unknown name raises `UnknownTargetError` (message lists the targets). Called first in `new_project.run`, before anything is written.
- `parse_server_command(raw: str | None) -> tuple[str, ...]`: moved from `commands/agent_install.py` (same behaviour, `InstallError` on empty).
- `install_target(root, name, server_command, *, force=False, dry_run=False) -> TargetReport`: plans, applies (`user_path=None` always), and, unless `dry_run`, records the name with `update_agents`. `TargetReport` is a frozen dataclass: `result: ActionResult`, `notes: tuple[str, ...]`, `sections: tuple[str, ...]` (the alias note is included in `notes`).

### `commands/agent_install.py`
Calls `install_target` and prints as before; output and options are unchanged (the existing tests pin this). With a marker present it now also records the target (requirement 5.2).

### `project/marker.py`
- `Marker.agents: tuple[str, ...] = ()`; written as `[agents]` / `targets = ["claude", "vibe"]` **only when non-empty**, so a project without agents has a byte-identical marker to today.
- `read_marker`: the `[agents]` table is optional; each entry must match `[a-z][a-z0-9-]{0,31}` and the list must be sorted and unique, else `MarkerError`. Old markers and older readers (which ignore unknown tables) keep working; `SCHEMA` stays 1.
- `update_agents(root, names) -> bool`: merges, sorts, deduplicates, writes; does nothing without a marker.

### `actions/new_project.py`
- `NewProjectArgs.agents: list[str]` (default empty list) and `agent_server_command: str | None = None`.
- `run`: first `agents = resolve_agents(args.agents)` and `command = parse_server_command(...)` if any agents (so a bad value fails before the first write); `_later_steps` runs the agent step last; its failure message is `Agent setup failed: …`.
- The notes and sections of each target (hand-over notes for user-level files, LM Studio's snippet) go into the outcome's `sections`/`notes`. When the default command is used, one warning says that it installs `django-octave[mcp]` from PyPI, that the package may not be published there yet, and that `--agent-server-command` replaces it.
- `force` is never passed on (requirement 4.3).

### `commands/new.py` and `prompts/new_project.py`
- `--agent` (repeatable, `list[str] | None`, help lists the targets) and `--agent-server-command`; both passed to `NewProjectArgs`. Unknown names are refused by the action before any write; the CLI also turns that into a normal usage error message.
- `resolve_new_project_options` gets `agents: Sequence[str] | None`. In a terminal with `agents is None` it asks "Agents to set up (comma-separated: claude, codex, …; Enter for none)" after the locale question, validates the answer with `resolve_agents`, and, if any were chosen and no command was given, shows the default command and lets the user type another. Non-interactive runs never ask and never fail for a missing `--agent`.
- `NewProjectOptions` gains `agents: tuple[str, ...] = ()` and `agent_server_command: str | None = None`.

### Parity
`tests/actions/test_action_cli_parity.py`: `("new_project", "agent")` → `agents` in `RENAMED`, plus the list-valued option handled like `--field`.

## Data Models

```toml
# .octave.toml, only when agents were set up
[agents]
targets = ["claude", "vibe"]
```

## Error Handling

1. **Unknown target / empty server command**: refused before any file is written; message names the allowed values or says what is empty.
2. **A target cannot write its files** (a hand-edited file it will not replace, invalid JSON from an earlier file in a `--force` directory): `apply_plan` refuses and writes nothing for that target; the project and earlier steps stay; the result carries `Agent setup failed: …` and a non-zero exit.
3. **Several agents, one fails**: targets are applied in sorted order; ones already applied stay (each target is all-or-nothing); the failure names the target that failed.
4. **Marker unreadable**: the project was just generated, so this cannot normally happen; `MarkerError` is reported as an agent-step failure.
5. **LM Studio / user-level targets**: only their hand-over notes are shown; nothing outside the project is written.

## Testing Strategy

### Unit tests
- `resolve_agents`: aliases, duplicates, unknown, order; `parse_server_command`.
- Marker: render/read round trip with and without agents; the table absent when empty (bytes equal to today's); invalid names and unsorted list refused; `update_agents` merges and does nothing without a marker.
- `install_target`: records the name; `dry_run` records nothing; `agent-install` on a project with and without a marker.

### Integration tests
- `new --agent claude` writes the same files as `new` followed by `agent-install --target claude` plus the marker record.
- Every target through `new` (parametrized): the files appear inside the project only.
- No `--agent`: the file list and the marker bytes equal the current ones (existing snapshot tests stay unchanged).
- `--agent windsurf --agent devin` is set up once and recorded once.
- Unknown target: exit code non-zero, nothing written (the project directory does not exist).
- Failure path: a pre-existing hand-edited `.cursor/rules/...` file with `new --force` keeps the project and reports "Agent setup failed".
- `--dry-run` lists the agent files and writes nothing; MCP `new_project` with `agents` works and is confined to the root; `inspect_project` reports the agents.
- Interactive prompt with a fake TTY (the pattern of the existing prompt tests): asks after the locale question, empty means none, a given `--agent` suppresses it.
- CLI/action parity and `agent-schema` / help snapshots updated deliberately.

### End to end
`OCTAVE_E2E` job: generate with `--agent claude`, read back `.mcp.json` and `.claude/skills/...`.

### Not covered
A real agent session reading the generated configuration. The docs say so.

## Documentation
`docs/commands/new.md`, `docs/commands/agent-install.md`, `docs/agents/index.md`, the packaged skill references (kept in sync by the existing tests), and the roadmap (item 15 done; the `opencode` target stays an open item of its own).
