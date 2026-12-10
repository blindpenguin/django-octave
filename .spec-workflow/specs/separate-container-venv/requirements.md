# Requirements Document

## Introduction

A generated Docker project mounts the project folder into the development containers at `/app`. The host and the containers therefore use the same `.venv`, which only one of them can use at a time: it is linked to a Python interpreter that exists on one side only, so `uv` removes it and builds it again.

Reproduced on a fresh `--docker` project (found while building `first-app-friction`):

1. `uv sync` on the host creates `.venv` for the host's Python.
2. `docker compose up` removes it and creates one for the container's Python.
3. `uv run …` on the host, with the stack up, removes that one and creates a host one again.
4. The `web` container then **exits with status 1**.

So `scripts/dev.py`, `manage.py`, the tests and any editor that runs `uv` break a running stack, and every switch between the two sides reinstalls the packages.

## Alignment with Product Vision

product.md promises Docker setups with a hot-reload friendly workflow using `uv`, and a project that runs with minimal manual steps. tech.md says Docker is optional and uses `uv` for consistency with the local workflow. The two workflows must be usable side by side.

## Requirements

### Requirement 1: Host and containers do not share an environment

**User Story:** As a developer, I want to run commands on my machine while the Compose stack is up, so that I do not have to choose one side.

#### Acceptance Criteria

1. WHEN the development containers start or run a command THEN they SHALL NOT create, change or remove `.venv` in the project folder.
2. WHEN `uv sync` or `uv run` runs on the host while the stack is up THEN every running application container SHALL keep running and answering.
3. This SHALL hold for `web`, and for the `worker` and `beat` services that `add-celery` adds.
4. WHEN the project folder has no `.venv` THEN starting the stack SHALL NOT create one that the host cannot use.

### Requirement 2: The container workflow keeps working

**User Story:** As a developer who works in containers, I want my code and dependency changes picked up as before.

#### Acceptance Criteria

1. Code changes SHALL still reload the development server without a restart.
2. WHEN a dependency is added to `pyproject.toml` THEN restarting the containers SHALL install it, without rebuilding the image.
3. WHEN nothing changed THEN starting a container SHALL NOT download the packages again.
4. The documented `docker compose exec web uv run python manage.py …` commands SHALL work unchanged.

### Requirement 3: Nothing else changes

#### Acceptance Criteria

1. The production image and `docker-compose.prod.yml` SHALL behave as they do today.
2. A project generated with `--no-docker` SHALL be unchanged.
3. The host workflow (`uv sync`, `uv run`, `scripts/dev.py`) SHALL keep using `.venv` in the project folder.

### Requirement 4: Existing projects and verification

**User Story:** As a developer with an existing project, I want to know what to change by hand.

#### Acceptance Criteria

1. The Docker documentation SHALL give the manual change for an existing project.
2. `add-celery` on a project that has not made that change SHALL still produce a working Compose file.
3. Under `OCTAVE_E2E_DOCKER=1`, a test SHALL create `.venv` on the host, start the stack, run `uv run` on the host, and check that `web` still answers and that neither side replaced the other's environment.

## Non-Functional Requirements

### Code Architecture and Modularity
- The location of the containers' environment SHALL be defined in one place for all development services.

### Performance
- A second `docker compose up` with unchanged dependencies SHALL not be noticeably slower than today.

### Security
- The development containers keep running as the unprivileged user.

### Reliability
- The behaviour SHALL not depend on whether the host or the container ran first.

### Usability
- No new command or environment variable for the developer to remember.

## Out of Scope
- Changing existing projects automatically.
- Running the containers with the host's user id.
- `frontend/node_modules`: the `frontend` Compose service mounts `./frontend` and installs there, so it may have the same kind of problem. This was read from the Compose template and not reproduced.
