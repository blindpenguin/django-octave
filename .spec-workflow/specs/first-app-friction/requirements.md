# Requirements Document

## Introduction

Building a real app with django-octave 0.4.0 turned up a list of problems (`docs/django-octave-issues.md`). This spec fixes the ones the generator causes:

1. **Docker**: in a `--docker` project with PostgreSQL or MariaDB, the `web` container reads `DATABASE_URL=…@localhost…` from `.env` and cannot reach the database. The Celery `worker` and `beat` services have the same problem. This was reproduced with `docker compose config` on a freshly generated project.
2. **Dead session in the SPA**: when the tokens in the browser are no longer accepted, the app stays on a page with a load error and never goes to the login page.
3. **Dev start and next steps**: `scripts/dev.py` and the printed commands assume the database is already running, and never show how to run a command in the container.
4. **Placeholder model**: `add` writes a placeholder model, and `add-model` with the same name then refuses without `--force`.
5. **Register schema**: `RegisterView` logs an error during schema generation and is documented with no request body and a `200` response (it returns `201`).

## Alignment with Product Vision

product.md promises a project that works with minimal manual steps, documented by OpenAPI out of the box, where local convenience does not omit production essentials. Today the generator's own `docker compose up --build` step does not give a working API with a server database, and its schema generation logs an error on a fresh project.

## Requirements

### Requirement 1: Containers reach the database

**User Story:** As a developer, I want `docker compose up` to work on a fresh project while `manage.py` still works from my machine, so that I do not edit `.env` back and forth.

#### Acceptance Criteria

1. WHEN `new` generates a Docker project with PostgreSQL or MariaDB THEN every application service in `docker-compose.yml` SHALL get a `DATABASE_URL` whose host is the `db` service, taking precedence over `.env`.
2. `.env.example` SHALL keep `localhost`, so that one unedited `.env` serves both the host and the containers.
3. WHEN `add-celery` (or `new --celery`) adds `worker` and `beat` to a Compose file with a `db` service THEN they SHALL get the same `DATABASE_URL`.
4. The development Compose file SHALL give `db` a health check, and application services SHALL start only after it is healthy.
5. WHEN the project uses SQLite THEN the Compose files SHALL stay as they are today.
6. `docker-compose.prod.yml` SHALL NOT get a hard-coded database URL or password. The deployment documentation SHALL say that its `DATABASE_URL` must use the host `db`.

### Requirement 2: A dead session leads to the login page

**User Story:** As a user of a generated app, I want to be sent to the login page when my session is no longer valid, so that I am not stuck on an error I cannot fix.

#### Acceptance Criteria

1. WHEN an API call outside `/api/auth/` ends in `401` after the token refresh was tried THEN the SPA SHALL clear the stored tokens and the remembered tenant and go to the login page.
2. This SHALL apply when the refresh is refused, when there is no refresh token, and when the refresh succeeds but the repeated call is still `401`.
3. The rule SHALL live in one place (the API client), so that lists, forms, detail pages, the tenant gate and hand-written calls get it without their own code, with and without multitenancy.
4. WHEN the user logs in again THEN the SPA SHALL return to the page they were on.
5. WHEN several calls fail at the same time THEN the SPA SHALL navigate once.
6. WHEN the login or registration call is refused THEN the form SHALL show the error as it does today.
7. WHEN the server cannot be reached THEN the tokens SHALL be kept.
8. A `403` SHALL NOT end the session.

### Requirement 3: The database is started, and the commands are shown

**User Story:** As a developer, I want the start command and the printed next steps to deal with the database, so that I do not meet a connection traceback first.

#### Acceptance Criteria

1. IF `scripts/dev.py` has setup and the API to run, the Compose file has a `db` service, `DATABASE_URL` points at the local machine and nothing answers on its port THEN the script SHALL start only the `db` service and wait for it before applying migrations.
2. IF Docker is missing or `db` does not start THEN the script SHALL stop before the migrations and say what to do, without printing the database URL or password.
3. WHEN `--no-setup` or `--frontend-only` is given THEN the script SHALL NOT start containers.
4. The script SHALL leave the database container running on exit and SHALL say so when it started it.
5. The script SHALL still not create a superuser. WHEN it applies setup THEN it SHALL print the command that does.
6. WHEN the project uses a server database THEN the next steps of `new` and the generated README SHALL put starting the database (or, without Docker, the need for a running server) before `migrate`.
7. WHEN the project has Docker THEN the same two places SHALL show how to run `migrate` and `createsuperuser` in the `web` container.
8. WHEN `add`, `add-model` or another command that prints `migrate` runs on a project with a `db` service THEN its next steps SHALL include starting that service first.

### Requirement 4: `add-model` replaces an untouched placeholder

**User Story:** As a developer, I want to give a new app's model its real fields without `--force`, so that `--force` stays a warning that my own work is about to be replaced.

#### Acceptance Criteria

1. WHEN `add-model` names an existing model AND the model is exactly the placeholder that `add` writes AND its serializer, admin class and viewset are each missing or unchanged AND the app has no migration yet THEN the system SHALL replace them without `--force`.
2. "Unchanged" SHALL ignore formatting (whitespace, quote style, line breaks). An added or changed field, method, base class, option, decorator or comment SHALL count as a change.
3. IF any condition in 4.1 does not hold THEN the system SHALL refuse without `--force`, write nothing, and name what stopped it (the changed class, or the existing migration).
4. WHEN a placeholder is replaced THEN the result SHALL say so, and `--dry-run` SHALL show the same changes.
5. The CLI and the MCP tool SHALL behave the same way.

### Requirement 5: The register endpoint is described in the schema

**User Story:** As an API client developer, I want registration documented correctly, so that I can use the schema without reading the code.

#### Acceptance Criteria

1. The schema SHALL show `POST /api/auth/register/` with its request fields and a `201` response containing `email`.
2. WHEN the schema is generated for a fresh project with `--register`, with and without multitenancy, THEN there SHALL be no errors and no warnings.

### Requirement 6: Existing projects and verification

**User Story:** As a developer with a project made by 0.4.0, I want to know what to change by hand.

#### Acceptance Criteria

1. The documentation SHALL give the manual steps for an existing project for Requirements 1, 2, 3 and 5.
2. Tests SHALL cover each acceptance criterion at the level it can be checked: rendered output, the `dev.py` plan without starting processes, `add-model` on changed and unchanged placeholders, and the CLI snapshots.
3. Under `OCTAVE_E2E=1`, a test SHALL start a generated PostgreSQL project with Compose using an unedited `.env`, and get an answer from the API that needs the database.
4. Under `OCTAVE_E2E=1`, the generated frontend SHALL still type-check and build.

## Non-Functional Requirements

### Code Architecture and Modularity
- The placeholder comparison SHALL use the same sources that `add` renders from, so the two cannot drift apart.
- `scripts/dev.py` SHALL stay one standard-library file, with planning separate from running.

### Performance
- `dev.py` with a database already running SHALL add no noticeable start-up time.

### Security
- The development database port stays bound to `127.0.0.1`. No new secrets are written.
- `dev.py` runs only fixed commands with argument lists. This spec adds `docker compose` to the commands the `dev-start` spec allows.

### Reliability
- Re-running `add-celery` SHALL NOT duplicate entries in the Compose file.

### Usability
- Every new refusal or failure message SHALL name the next step.

## Out of Scope
- Changing existing projects automatically (`upgrade-templates`, roadmap item 8).
- A wrapper script for `manage.py` in the container, or creating a superuser automatically.
- Running migrations when the `web` container starts.
- Passing fields to `add`.
- Report items 5 (slow first `uv run`, deep tracebacks) and 8 (`vue-tsc` and nested slot templates): these come from `uv`, Django and `vue-tsc`. Item 8 was not reproduced.
