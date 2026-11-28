# Requirements Document

## Introduction

Starting a generated project takes several commands in two terminals: `uv sync`, copy `.env`, `migrate`, `createsuperuser`, `runserver`, and then `cd frontend && pnpm install && pnpm dev`. Developers, and the AI agents that work in these projects, have to know and repeat that sequence.

This spec adds one generated command, `uv run python scripts/dev.py`, that does the first-time setup when it is needed and then runs the backend and, when the project has one, the frontend together.

The command is a plain Python file inside the generated project. It does not depend on django-octave, so a project keeps working without it installed.

## Alignment with Product Vision

django-octave generates a project that works from the first minute. A one-command start removes the largest friction between "generated" and "running", and gives agents a single, documented way to start the app instead of improvising the sequence.

## Requirements

### Requirement 1: One command starts the project

**User Story:** As a developer, I want one command that starts my project, so that I do not have to remember the setup and the two server commands.

#### Acceptance Criteria

1. WHEN `new` generates a project THEN the system SHALL write `scripts/dev.py` into it, and the README SHALL name `uv run python scripts/dev.py` as the way to start.
2. WHEN the command runs THEN the system SHALL start the Django development server and, if `frontend/` exists, the Vite development server, and SHALL print the address of each.
3. WHEN the user presses Ctrl+C THEN the system SHALL stop both servers and exit.
4. IF one of the servers exits on its own THEN the system SHALL stop the other and exit with a non-zero status, after printing which one failed.
5. The command SHALL use only the Python standard library.

### Requirement 2: First-time setup is automatic and safe

**User Story:** As a developer starting a fresh project, I want the missing setup done for me, so that the first run just works.

#### Acceptance Criteria

1. IF `.env` is missing THEN the system SHALL copy `.env.example` to `.env` and say so.
2. IF `.env` is missing THEN the system SHALL NOT replace a placeholder `DJANGO_SECRET_KEY` outside local development, and SHALL tell the user what the local settings use.
3. WHEN there are unapplied migrations THEN the system SHALL apply them before the server starts.
4. IF the project has a frontend AND `frontend/node_modules` is missing THEN the system SHALL run the package manager's install first.
5. The command SHALL NOT create a superuser, generate migrations, or change any source file; it reports the commands for those instead.
6. WHEN a prerequisite is missing (`pnpm` or `node` for the frontend) THEN the system SHALL say which one and how to install it, and SHALL still start the backend unless `--require-frontend` is given.

### Requirement 3: Control with options

**User Story:** As a developer, I want to start only one side or change the port, so that the command fits how I work.

#### Acceptance Criteria

1. WHEN `--backend-only` or `--frontend-only` is given THEN the system SHALL start only that server.
2. WHEN `--port` or `--frontend-port` is given THEN the system SHALL use it, and the frontend SHALL still reach the backend (the API base URL follows `--port`).
3. WHEN `--no-setup` is given THEN the system SHALL skip the setup steps in Requirement 2 and start the servers.
4. IF a requested port is already in use THEN the system SHALL stop before starting anything and name the port.

### Requirement 4: Works for every generated variant

**User Story:** As a developer, I want the command to fit my project's options, so that it does not break on a project without a frontend or with Docker or tenancy.

#### Acceptance Criteria

1. IF the project has no `frontend/` THEN the system SHALL start only the backend.
2. IF the project uses Docker THEN the system SHALL still run locally, and the README SHALL keep the `docker compose up` instructions next to it.
3. WHEN the project uses multitenancy or Celery THEN the system SHALL start the web servers only and SHALL tell the user to start a worker or Beat separately.
4. WHEN `add-frontend` adds a frontend to an existing project THEN the system SHALL write `scripts/dev.py` if it is missing and SHALL NOT replace an existing one.
5. The agent skill and the `AGENTS.md` instructions that `agent-install` writes SHALL name the command.

### Requirement 5: Testable and verified

**User Story:** As a maintainer, I want the start command covered by tests, so that a template change cannot break it silently.

#### Acceptance Criteria

1. The decision logic (which servers, which setup steps, which ports) SHALL be separable from process spawning, so unit tests can check it without starting servers.
2. WHEN the generated file is compiled THEN it SHALL be valid Python for the project's minimum version.
3. Under `OCTAVE_E2E=1`, a test SHALL start a generated project with the command, request the API root and, with a frontend, the Vite page, then stop it and check that no child process remains.

## Non-Functional Requirements

### Code Architecture and Modularity
- **Single Responsibility Principle**: planning (what to run) is separate from running (spawning, waiting, stopping).
- **Modular Design**: one template file; no import from django-octave.
- **Dependency Management**: standard library only.
- **Clear Interfaces**: `--help` documents every option.

### Performance
- The command SHALL add no start-up work beyond the checks it reports; a second run with nothing to set up starts the servers within a second of the checks.

### Security
- The command SHALL bind the servers to the addresses the project already uses (`127.0.0.1` for Django) and SHALL NOT print secrets from `.env`.
- It SHALL run only fixed commands (`uv`, `python manage.py`, the package manager) with an argument list, never through a shell.

### Reliability
- Child processes SHALL be stopped on exit, including on an error in the command itself.

### Usability
- Output SHALL label each line with its source (`api` or `web`) so interleaved logs can be told apart.
