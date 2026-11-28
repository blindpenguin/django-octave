# Requirements Document

## Introduction

Setting up an AI coding agent for a new project takes a second command today: `django-octave new shop …`, then `django-octave agent-install --target claude --path shop`. The MCP server entry and the skill therefore are not in the first commit, and many people never run the second command.

This spec lets `new` set up agents in the same run: a repeatable `--agent TARGET` option, an optional question in an interactive terminal, and a record of the choice in `.octave.toml`. It reuses the existing `agent-install` targets and their safety rules; it adds no new way to write files.

## Alignment with Product Vision

django-octave is built to be driven by people and by agents. A project that already contains the agent's configuration from its first commit makes that path the default one, while scripts and snapshots that do not ask for it stay exactly as they are.

## Requirements

### Requirement 1: Choosing agents with `new`

**User Story:** As a developer, I want to say at project creation which agents I use, so that their setup is in the first commit.

#### Acceptance Criteria

1. WHEN `new` runs with one or more `--agent TARGET` options THEN the system SHALL set up each named agent in the new project after the project (and its optional frontend, CRUD and Celery steps) exists, using the same targets as `agent-install`.
2. WHEN `--agent` is not given THEN the system SHALL set up no agent and SHALL write exactly the files it writes today, in every mode (the existing scripts and snapshot tests are not changed).
3. IF a value is not a known target (`agents-md`, `claude`, `codex`, `copilot`, `cursor`, `devin`, `lmstudio`, `vibe`; `windsurf` as an alias for `devin`) THEN the system SHALL refuse it before writing anything and name the allowed values.
4. The same value given twice, or an alias and its target together, SHALL be set up once.
5. WHEN `--agent` is given in a non-interactive run THEN the system SHALL NOT prompt for anything extra.
6. The option SHALL be available in the CLI, the action layer and the MCP tool `new_project` (an `agents` list, default empty), with the same default, and the CLI/MCP parity and schema tests SHALL cover it.

### Requirement 2: Asking in an interactive terminal

**User Story:** As a person at a terminal, I want to be asked, so that I do not have to know the option exists.

#### Acceptance Criteria

1. WHEN `new` runs in an interactive terminal and `--agent` was not given THEN the system SHALL ask which agents to set up, listing the targets, and SHALL treat an empty answer as "none".
2. WHEN `--agent` was given THEN the system SHALL NOT ask.
3. WHEN at least one agent is chosen in a terminal THEN the system SHALL show the command that will start the MCP server (see requirement 3) and let the user change it.
4. The question SHALL come after the existing questions and SHALL NOT change their order or defaults.

### Requirement 3: The server command

**User Story:** As a developer, I want to say how the MCP server is started, since that depends on how django-octave is installed.

#### Acceptance Criteria

1. The system SHALL accept `--agent-server-command` with the same meaning as `--server-command` of `agent-install`, and SHALL default to the same default command.
2. WHEN the default command is used THEN the output SHALL say that the command installs `django-octave[mcp]` from PyPI, that the package may not be published there yet, and that `--agent-server-command` replaces it.
3. IF the command is empty THEN the system SHALL refuse it before writing anything.
4. Without `--agent`, `--agent-server-command` SHALL have no effect and SHALL NOT be an error.

### Requirement 4: Safety

**User Story:** As a maintainer, I want `new` to touch only the new project.

#### Acceptance Criteria

1. `new --agent` SHALL write only files inside the new project directory; it SHALL NOT write a user-level file and SHALL NOT offer a `--user-config` option. A target that has a user-level file (`lmstudio`, `vibe`, …) SHALL show the same hand-over notes as `agent-install` without `--user-config`.
2. WHEN the agent step fails (for example a file it must not overwrite) THEN the project and the other steps SHALL stay, the failure SHALL be reported as "Agent setup failed: …", and the exit status SHALL be non-zero, as for the frontend, CRUD and Celery steps.
3. WHEN `new --force` runs into a directory that already holds agent files THEN the agent step SHALL follow `agent-install` rules (files edited by the user are refused) and SHALL NOT pass `--force` on to them.
4. WHEN `--dry-run` is used THEN the output SHALL include the agent files that would be written, and nothing SHALL be written.

### Requirement 5: Recording the choice

**User Story:** As a developer, I want the project to remember which agents it was set up for.

#### Acceptance Criteria

1. WHEN agents are set up by `new` THEN `.octave.toml` SHALL record their names (canonical target names, sorted, no duplicates) in a way that older readers of the marker ignore.
2. WHEN `agent-install` later sets up a target in a project that has a marker THEN it SHALL add that target to the record; a project without a marker SHALL be left without one.
3. A marker without the record (generated earlier) SHALL read as "no agents" and SHALL keep working with every command.
4. `inspect_project` SHALL report the recorded agents.
5. Only validated values (known target names) SHALL ever be written to the marker.

### Requirement 6: Documentation and verification

**User Story:** As a user, I want to find out about this and be told what was checked.

#### Acceptance Criteria

1. `docs/commands/new.md`, `docs/commands/agent-install.md`, the agents overview, the packaged skill references and the roadmap SHALL describe the option, the question, the server command and the record, and the roadmap SHALL mark item 15 done, leaving the `opencode` target as its own open item.
2. Tests SHALL cover: no `--agent` writes the same files as before; each target through `new`; duplicates and aliases; an unknown target refused before any write; the failure path keeps the project; dry run; the marker record and its absence; the CLI/MCP parity.
3. At least one end-to-end check SHALL generate a project with `--agent claude` and read back `.mcp.json` and the skill.
4. The documentation SHALL state that connecting a real agent session to the generated configuration was not checked here, unless it has been.

## Non-Functional Requirements

### Code Architecture and Modularity
- `new` calls the existing target planning and `apply_plan`; no target logic is copied.
- The agent step lives with the other later steps of `new` and fails like them.

### Security
- Project-only writes; no network access; no new secrets; values written to the marker are validated names.

### Usability
- Without the option the experience is unchanged; with it, one extra option replaces a second command.

## Out of Scope
- The `opencode` target (its own roadmap item: working directory and a real session are unverified).
- Detecting how django-octave is installed to choose a server command automatically.
- Making `add-*` commands act on the recorded agents.
- User-level configuration files from `new`.
