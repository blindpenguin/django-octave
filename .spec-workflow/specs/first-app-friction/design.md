# Design Document

## Overview

Five independent fixes, each in the template or generator module that owns the behaviour:

| # | Fix | Main change |
|---|-----|-------------|
| 1 | Containers reach the database | Compose template, Celery Compose injection |
| 2 | Dead session goes to login | `api/client.ts` template, `main.ts` template |
| 3 | Database started, commands shown | `scripts/dev.py` template, next steps |
| 4 | Placeholder model replaced | new `models_gen/placeholder.py` |
| 5 | Register schema | `auth_api.py` template |

## Steering Document Alignment

### Technical Standards (tech.md)
No new dependencies. Generated code stays plain and editable; `dev.py` stays standard library only.

### Project Structure (structure.md)
Templates stay under `templates/`; generator logic stays in `project/`, `celery_gen/` and `models_gen/`.

## Code Reuse Analysis

### Existing Components to Leverage
- **`example_database_url`** (`rendering/context.py`): gets a `host` argument (default `localhost`), so the host and container URLs come from one function.
- **`templates/app/*.j2` and `make_environment`**: render the expected placeholder, so it cannot drift from what `add` writes.
- **`write_model`, `sync_api_stubs`**: already replace with `force=True`; the placeholder path calls them that way.
- **`Step`, `Plan`, `plan()`** (`dev.py`): the database is one more planned step with an injectable probe, like `port_free`.

### Integration Points
- **`add-celery`**: its injected block reads the Compose file it is patching.
- **`api/client.ts`**: already owns token refresh and the tenant reset, so it also owns the end of the session.

## Architecture

```mermaid
graph TD
    A[add-model] --> B{model exists?}
    B -->|no| W[write model and stubs]
    B -->|yes| C{--force or untouched placeholder?}
    C -->|yes| W
    C -->|no| E[refuse, name the reason]
```

## Components and Interfaces

### 1. Compose (`templates/project/docker-compose.yml.j2`)
- For PostgreSQL and MariaDB, `web` gets:
  ```yaml
  environment:
    DATABASE_URL: postgres://postgres:postgres@db:5432/<slug>
  depends_on:
    db:
      condition: service_healthy
  ```
  `environment` takes precedence over `env_file`.
- `db` health check: PostgreSQL `pg_isready -U postgres -d <slug>`; MariaDB `healthcheck.sh --connect --innodb_initialized`.
- New context value `db_url_compose`. SQLite output and `docker-compose.prod.yml.j2` do not change.

### 2. Celery Compose (`celery_gen/compose.py`)
- When the file has a `db` service, `worker` and `beat` get `DATABASE_URL`: the value in `.env.example` with a local host replaced by `db`. If that value is missing or names another host, nothing is added.
- When `db` has a health check, `depends_on` uses the long form (`db: service_healthy`, others `service_started`). Without one (older projects) it stays the short list, because `service_healthy` would make Compose fail.
- The existing markers keep re-runs from duplicating the block.

### 3. SPA session end (`api/client.ts.j2`, `main.ts.j2`)
- `client.ts` exports `onSessionEnded(handler)`. A callback avoids an import cycle with the router.
- In `apiFetch`, for a path outside `/api/auth/`:
  ```ts
  if (res.status === 401) {
    if (retry && (await refreshAccessToken())) return apiFetch(path, options, false)
    endSession() // clearTokens, clearTenantId (multitenancy), handler()
  }
  ```
- A refresh that throws (server unreachable) propagates, so the tokens are kept. `403` handling does not change.
- `main.ts` registers the handler: unless already on or going to `login`, push `{ name: 'login', query: { redirect: currentRoute.fullPath } }`. A flag makes concurrent failures navigate once.
- `LoginView` already follows `redirect`. The tenant store needs no change: its watcher does nothing without a token.

### 4. Database in `dev.py` and next steps
- `plan()` adds the step `docker compose up -d --wait db` after the `.env` copy and before `migrate` when all hold: setup and API wanted, `docker-compose.yml` has a `db` service, the `DATABASE_URL` host is `localhost`, `127.0.0.1` or `::1`, and a TCP probe of its port fails. The URL is read from the process environment, then `.env`, then `.env.example`.
- `docker` missing: a plan problem. Step failure: `Step` gets a `hint` that is printed. Neither prints the URL.
- URL host `db` (an `.env` edited for Docker): a plan problem saying that `db` only resolves inside Compose and `.env` should say `localhost`.
- Notes: the database container keeps running; the `createsuperuser` command when migrations are applied.
- `next_steps_markdown` and `README.md.j2`: for a server database, `docker compose up -d db` (or "a running server" without Docker) before `migrate`; with Docker, the `docker compose exec web uv run python manage.py …` forms of `migrate` and `createsuperuser`.
- New `project/compose.py` with `has_db_service(root)`, used by `add` and `add-model` next steps and by the Celery injection. `dev.py` keeps its own copy of the check, because it cannot import django-octave.

### 5. Placeholder detection (`models_gen/placeholder.py`)
- **Interface:** `placeholder_blocker(app_dir, app_name, model_name, use_multitenancy) -> str | None`. `None` means replaceable; otherwise the reason.
- Checks, in order:
  1. `migrations/` holds no module except `__init__.py`.
  2. The model class equals the one rendered from `models.py.j2`.
  3. `<Model>Serializer`, `<Model>Admin` and `<Model>ViewSet` are each absent or equal to the rendered one.
- Equality is the standard library's `ast.dump` of the class (ignores layout and quotes) plus the same comments inside it. A file that does not parse counts as changed.
- `add_model` computes it before any write: `replace = args.force or (model exists and blocker is None)`, passes `force=replace` to both writers, and adds the note. Otherwise `ModelExistsError` includes the reason. Doing this in the action covers CLI and MCP.

### 6. Register schema (`templates/frontend_django/auth_api.py.j2`)
- Add `RegisterResponseSerializer` (`email`) and decorate `post` with `@extend_schema(request=RegisterSerializer, responses={201: RegisterResponseSerializer})`.

## Data Models
No model or stored-format changes. `Step` gains `hint: str = ""`.

## Error Handling

1. **`db` does not start** (daemon down, port taken): `dev.py` stops before `migrate`. The user sees Docker's output and the hint.
2. **Placeholder changed or migrated:** `add-model` writes nothing. The user sees which class or migration, and `--force`.
3. **`.env.example` without a usable URL:** `add-celery` adds no override and still succeeds.

## Testing Strategy

### Unit Testing
- Rendered Compose for each database; Celery injection with and without a health check, and run twice.
- `plan()` with a fake port probe and `which`: each condition on and off.
- `placeholder_blocker`: untouched, reformatted, and one case per kind of change, missing stubs, a migration.
- Rendered `client.ts`, `main.ts`, `auth_api.py` with and without multitenancy; next-steps text; CLI snapshots.

### Integration Testing
- `add` then `add-model` without `--force`, then `manage.py check` in the generated project.
- Schema generation of a `--register` project has no errors or warnings.

### End-to-End Testing
- `OCTAVE_E2E_DOCKER=1`: `docker compose up` on a PostgreSQL project with an unedited `.env`, migrate in `web`, obtain a token.
- `OCTAVE_E2E=1`: the frontend type-checks and builds.
- The generated frontend has no JavaScript test runner, so the redirect itself is checked once by hand in a browser (invalid token, expired refresh, with and without multitenancy).

## Open Risk
The development Compose file mounts the project at `/app`, so host and container may share one `.venv`, and `uv` would rebuild it when switching sides. This is read from the templates and not reproduced. The Docker test will show it; if it is real, it gets its own spec.
