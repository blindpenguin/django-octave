# Design Document

## Overview

A generated, dependency-free script `scripts/dev.py` in the project. It builds a plan (setup steps and the servers to run) from the project's files and the command line, then executes it: run the setup steps one by one, start the servers as child processes, prefix their output, and stop them all on Ctrl+C or when one exits.

## Steering Document Alignment

### Technical Standards (tech.md)
Python 3.14+, uv, Ruff. The generated file uses only the standard library and is formatted like generated Python elsewhere. Generation is template-based (Jinja2), and `new` and `add-frontend` write it through the same all-or-nothing paths as their other files.

### Project Structure (structure.md)
Template: `src/django_octave/templates/project/scripts/dev.py.j2`. Writing it: a small helper in `src/django_octave/project/` next to the other project files. Tests in `tests/project/` and `tests/e2e/`.

## Code Reuse Analysis

### Existing Components to Leverage
- **`new_project` action and the project renderer**: write the file with the other project files; the README template gets the start instructions.
- **`setup_frontend` (`frontend_gen/setup.py`)**: calls the helper for projects that add a frontend later (requirement 4.4).
- **`django_patch` CORS defaults**: the script reads the same variable (`CORS_ALLOWED_ORIGINS`) and adds the origin of a non-default frontend port.
- **`agent_install.shared_skill.instructions()` and the skill**: get one line naming the command (requirement 4.5).

### Integration Points
- **`.env` / `.env.example`**: copied if missing; not edited.
- **`frontend/.env.example`**: `VITE_API_BASE_URL` is passed to Vite as an environment variable when the backend port differs from 8000, so no file is changed.

## Architecture

The template has two layers in one file: pure planning functions and a thin runner.

```mermaid
graph TD
    CLI[argparse options] --> PLAN[plan(root, options) -> Plan]
    FS[files: .env, frontend/, node_modules, pyproject] --> PLAN
    PLAN --> SETUP[run_setup: steps in order]
    PLAN --> RUN[run_servers: spawn, prefix, wait, stop]
```

### Modular Design Principles
- **Single File Responsibility**: planning functions return plain data (`Plan`, `Step`, `Server`) and touch no process; the runner never decides what to run.
- **Component Isolation**: `plan()` takes the project root and options and reads files only.
- **Service Layer Separation**: output prefixing and process control are in the runner only.

## Components and Interfaces

### `plan(root, options) -> Plan`
- **Purpose:** decide the steps and servers.
- **Interfaces:** `Plan(steps: list[Step], servers: list[Server], notes: list[str], problems: list[str])`; `Step(name, argv, cwd, announce)`; `Server(label, argv, cwd, env, url)`.
- **Decisions:**
  - `.env` missing: a step that copies `.env.example`; a note that the local settings accept the example values and that production does not (2.1, 2.2).
  - Unapplied migrations: a `manage.py migrate` step that always runs when setup is on; Django makes it a no-op when nothing is pending, so no file is parsed (2.3).
  - Frontend present and `frontend/node_modules` missing: an install step using the lockfile's manager (`pnpm-lock.yaml` → `pnpm`, otherwise `npm`) (2.4).
  - `pnpm`/`node` not on `PATH`: a note, and the frontend server is dropped; with `--require-frontend` it becomes a problem (2.6).
  - Ports: both checked by trying to bind; a used port is a problem (3.4).
  - Frontend on a non-default port: `CORS_ALLOWED_ORIGINS` for the backend gets that origin added; backend on a non-default port: `VITE_API_BASE_URL` for the frontend (3.2).
  - Celery or tenancy: read from `.octave.toml`; adds a note (4.3).
- **Dependencies:** `pathlib`, `shutil.which`, `socket`, `tomllib`.

### `run_setup(plan)` and `run_servers(plan)`
- **Purpose:** execute.
- **Interfaces:** `run_setup` runs each step with an argument list and stops on the first failure; `run_servers` starts each `Server` in its own process group, reads their output on threads and prints `api │ ...` / `web │ ...`, and waits.
- **Stopping:** on `KeyboardInterrupt`, on a server exit, and in a `finally`, it sends `SIGTERM` to each group, waits a few seconds, then `SIGKILL`. A server that exits first makes the command exit non-zero and name it (1.4).
- **Dependencies:** `subprocess`, `threading`, `signal`, `os`.

### `main(argv)`
- **Purpose:** parse `--backend-only`, `--frontend-only`, `--port`, `--frontend-port`, `--no-setup`, `--require-frontend`; print the plan's notes; refuse on problems before starting anything.

### Generator side
- **`project/dev_script.py`** `write_dev_script(root, *, force=False) -> list[Path]`: writes `scripts/dev.py` from the template if it does not exist; used by `new` and `setup_frontend`. The same file serves projects with and without a frontend, because the script detects `frontend/` at run time.
- **README template**: Quick start gains `uv run python scripts/dev.py` as the first way to start, with the manual steps kept below it.

## Data Models

```python
@dataclass(frozen=True)
class Step:   name: str; argv: list[str]; cwd: Path
@dataclass(frozen=True)
class Server: label: str; argv: list[str]; cwd: Path; env: dict[str, str]; url: str
@dataclass(frozen=True)
class Plan:   steps: list[Step]; servers: list[Server]; notes: list[str]; problems: list[str]
```

## Error Handling

### Error Scenarios
1. **Port in use**
   - **Handling:** `plan()` adds a problem; `main` prints it and exits 2 before any step runs.
   - **User Impact:** "Port 8000 is already in use. Use --port."
2. **Setup step fails** (for example `migrate`)
   - **Handling:** print the step name and its exit code, stop, exit 1; no server starts.
   - **User Impact:** the step's own output is above the message.
3. **A server exits**
   - **Handling:** stop the other, exit 1, name the server and its exit code.
4. **`pnpm` missing**
   - **Handling:** note and backend only, unless `--require-frontend`.

## Testing Strategy

### Unit Testing
`tests/project/test_dev_script.py` loads the rendered file as a module (no spawn) and checks `plan()` for: no frontend, frontend with and without `node_modules`, missing `.env`, missing `pnpm`, `--require-frontend`, port in use (a bound socket), custom ports adding the CORS origin and API base, `--backend-only`/`--frontend-only`, Celery note. A test compiles the rendered file; another checks that it imports only the standard library.

### Integration Testing
`new` writes the file with and without `--frontend`; `add-frontend` writes it when missing and keeps an edited one; the README names the command; the agent instructions and the skill name it (snapshot and sync tests updated).

### End-to-End Testing
Under `OCTAVE_E2E=1`: generate a project with a frontend, run `scripts/dev.py` on free ports as a subprocess, poll the API root and the Vite page, send SIGINT, and assert that both ports are free and no child remains. A second run with nothing to set up must start without repeating the install.
