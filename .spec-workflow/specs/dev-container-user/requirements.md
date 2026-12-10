# Requirements Document

## Introduction

The development containers of a generated project run as a fixed user (UID 1000) and write into the mounted project folder. On Linux, a developer or CI runner with any other UID cannot use them: `web`, `worker` and `beat` fail with "Permission denied" and exit.

Reproduced by giving the project another owner than the container user:

- `uv` cannot write `uv.lock` into `/app`, and Celery Beat cannot write its schedule there.
- The problem is older than the `.venv` fix: the previous image failed in the same way, with `failed to create directory /app/.venv`.
- It first showed up on the CI runner. The two Compose tests there now make the project folder world-writable to get around it.

## Alignment with Product Vision

product.md promises Docker setups that work with minimal manual steps. Today `docker compose up --build`, a documented next step, depends on the developer's UID being 1000.

## Requirements

### Requirement 1: Any user ID works

**User Story:** As a developer on Linux, I want the development stack to start whatever my user ID is, so that I do not have to change the generated files.

#### Acceptance Criteria

1. WHEN the project folder belongs to a UID other than 1000 THEN `docker compose up --build` SHALL start every application service, and they SHALL keep running.
2. WHEN a documented `docker compose exec web …` command writes into the project (`makemigrations`, for example) THEN it SHALL succeed.
3. This SHALL hold for `web`, and for the `worker` and `beat` services that `add-celery` adds.
4. WHEN the UID is 1000, or the host is Docker Desktop on macOS or Windows, THEN the stack SHALL behave as it does today.

### Requirement 2: Files belong to the developer

**User Story:** As a developer, I want files made by the containers to be mine, so that I can edit and delete them without `sudo`.

#### Acceptance Criteria

1. WHEN a container creates a file in the project folder on Linux THEN it SHALL belong to the user who owns the project folder.
2. The containers SHALL NOT change the owner or the mode of existing files in the project folder.

### Requirement 3: What already works keeps working

#### Acceptance Criteria

1. The containers' virtualenv SHALL stay outside the project folder, and a dependency added to `pyproject.toml` SHALL still be installed on a container restart.
2. The development application processes SHALL NOT run as root when the project folder belongs to an ordinary user.
3. The production image and `docker-compose.prod.yml` SHALL behave as they do today.
4. A project generated with `--no-docker` SHALL be unchanged.

### Requirement 4: Existing projects and verification

#### Acceptance Criteria

1. The Docker documentation SHALL give the manual change for an existing project.
2. `add-celery` on a project that has not made that change SHALL still produce a working Compose file.
3. Under `OCTAVE_E2E_DOCKER=1`, a test SHALL run the stack with a project owned by a UID other than the image's default, on any machine, and check Requirements 1 and 2.
4. The world-writable workaround in the Compose tests SHALL be removed.

## Non-Functional Requirements

### Code Architecture and Modularity
- The rule for the containers' user SHALL be defined in one place for all development services.

### Performance
- Starting an already built stack SHALL not be noticeably slower than today.

### Security
- No service gets extra privileges or capabilities beyond what is needed to choose its user.

### Reliability
- The behaviour SHALL not depend on which side created a file first.

### Usability
- No command, setting or environment variable for the developer to remember.

## Out of Scope
- Rootless Docker and Podman, which map user IDs differently.
- The `frontend` Compose service, which installs into the mounted `./frontend`. It may have related problems; this has not been tested.
- Changing existing projects automatically.
