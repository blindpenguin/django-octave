# Tasks Document

- [x] 1. Give the development containers a database URL that works
  - Files: src/django_octave/rendering/context.py, src/django_octave/rendering/engine.py, src/django_octave/templates/project/docker-compose.yml.j2, tests/rendering/test_context.py
  - `example_database_url` takes a `host`; new context value `db_url_compose`
  - `web` gets `environment.DATABASE_URL` and waits for a healthy `db`; `db` gets a health check (PostgreSQL, MariaDB)
  - _Leverage: rendering/context.py, tests/commands/test_new.py_
  - _Requirements: 1.1, 1.2, 1.4, 1.5_
  - _Prompt: Implement the task for spec first-app-friction, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Django developer who knows Docker Compose | Task: Implement Components 1 in design.md with tests for each database | Restrictions: do not change .env.example, docker-compose.prod.yml.j2 or the SQLite output; mark the task in progress in tasks.md first, log it with log-implementation, then mark it complete | Success: the rendered files parse as YAML, `docker compose config` on a PostgreSQL and a MariaDB project shows host db for web, tests pass. Commit: fix(docker): give the web container a database URL that reaches db_

- [x] 2. Give the Celery services the same URL
  - Files: src/django_octave/project/compose.py, src/django_octave/celery_gen/compose.py, tests/celery_gen/test_compose.py
  - New `has_db_service(root)`; a check for the `db` health check
  - `worker` and `beat` get `DATABASE_URL` from `.env.example` with a local host replaced by `db`; long `depends_on` only with a health check
  - _Leverage: celery_gen/compose.py, project/dev_script.py_
  - _Requirements: 1.3_
  - _Prompt: Implement the task for spec first-app-friction, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python developer | Task: Implement Component 2 in design.md with tests: with and without health check, without a usable URL, SQLite, run twice | Restrictions: keep the markers and the existing public functions; never fail because the URL is missing; mark the task in progress in tasks.md first, log it with log-implementation, then mark it complete | Success: a project from `new --celery` starts web, worker and beat with the same URL, tests pass. Commit: fix(celery): point worker and beat at the db service_

- [x] 3. End a dead session at the login page
  - Files: src/django_octave/templates/frontend/src/api/client.ts.j2, src/django_octave/templates/frontend/src/main.ts.j2, tests/frontend_gen/test_session_end_js.py
  - `onSessionEnded` and `endSession` in the client; handler in `main.ts` that navigates once with `redirect`
  - Test the rendered client under Node with a fake `fetch` and `localStorage`, with and without multitenancy: refused refresh, no refresh token, 401 after a good refresh, `/api/auth/` 401, unreachable server, 403
  - _Leverage: tests/frontend_gen/test_lib_filters_js.py, templates/frontend/src/auth/tokens.ts.j2_
  - _Requirements: 2.1-2.8_
  - _Prompt: Implement the task for spec first-app-friction, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Vue and TypeScript developer | Task: Implement Component 3 in design.md | Restrictions: no per-page handling, no import of the router in client.ts, do not change the 403 tenant handling; mark the task in progress in tasks.md first, log it with log-implementation, then mark it complete | Success: the Node tests pass, the generated frontend type-checks and builds, and the redirect is checked once in a browser. Commit: fix(frontend): go to login when the session is no longer valid_

- [x] 4. Let dev.py start the database
  - Files: src/django_octave/templates/project/scripts/dev.py, tests/project/test_dev_script.py
  - Planned step `docker compose up -d --wait db` with an injectable port probe; `Step.hint`
  - Problems for missing docker and for host `db`; notes for the running container and `createsuperuser`
  - _Leverage: plan(), Step, port_is_free in dev.py_
  - _Requirements: 3.1-3.5_
  - _Prompt: Implement the task for spec first-app-friction, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python developer | Task: Implement the dev.py part of Component 4 in design.md with a test for every condition | Restrictions: standard library only, no shell, never print the URL or password, never create a superuser; mark the task in progress in tasks.md first, log it with log-implementation, then mark it complete | Success: unit tests pass and `dev.py` starts the db and migrates on a fresh PostgreSQL project. Commit: fix(dev): start the db service before applying migrations_

- [x] 5. Show the database and container commands in the next steps
  - Files: src/django_octave/rendering/next_steps.py, src/django_octave/templates/project/README.md.j2, src/django_octave/actions/add_app.py, src/django_octave/actions/add_model.py, tests
  - Start the database before `migrate`; `docker compose exec web ...` forms with Docker
  - `add` and `add-model` include `docker compose up -d db` when `has_db_service`
  - _Leverage: project/compose.py_
  - _Requirements: 3.6-3.8_
  - _Prompt: Implement the task for spec first-app-friction, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python developer | Task: Implement the next-steps part of Component 4 in design.md and update tests and snapshots | Restrictions: SQLite output stays as it is; keep paths shown as the project root token; mark the task in progress in tasks.md first, log it with log-implementation, then mark it complete | Success: tests cover each database with and without Docker. Commit: fix(new): show how to start the database and run commands_

- [x] 6. Replace an untouched placeholder model
  - Files: src/django_octave/models_gen/placeholder.py, src/django_octave/actions/add_model.py, tests/models_gen/test_placeholder.py, tests/commands/test_add_model.py
  - `placeholder_blocker(...)` compares with the rendered app templates (`ast.dump` plus comments) and checks migrations
  - The action passes the result as `force` to both writers, adds the note, and puts the reason in the refusal
  - _Leverage: templates/app/*.j2, rendering/environment.py, models_gen/writer.py, models_gen/api_sync.py_
  - _Requirements: 4.1-4.5_
  - _Prompt: Implement the task for spec first-app-friction, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python developer | Task: Implement Component 5 in design.md | Restrictions: nothing is written on refusal; do not change what --force does; mark the task in progress in tasks.md first, log it with log-implementation, then mark it complete | Success: tests cover untouched, reformatted, each kind of change, missing stubs and a migration; `add` then `add-model` passes `manage.py check`; the MCP tool behaves like the CLI. Commit: feat(add-model): replace an untouched placeholder without --force_

- [x] 7. Describe the register endpoint in the schema
  - Files: src/django_octave/templates/frontend_django/auth_api.py.j2, tests/frontend_gen/test_django_patch.py
  - `RegisterResponseSerializer` and `@extend_schema` on `post`
  - _Leverage: templates/frontend_django/auth_api.py.j2_
  - _Requirements: 5.1, 5.2_
  - _Prompt: Implement the task for spec first-app-friction, first run spec-workflow-guide to get the workflow guide then implement the task: Role: DRF developer | Task: Implement Component 6 in design.md | Restrictions: do not change the behaviour of the view; mark the task in progress in tasks.md first, log it with log-implementation, then mark it complete | Success: schema generation of a fresh --register project, with and without multitenancy, has no errors or warnings. Commit: fix(frontend): describe the register endpoint in the schema_

- [x] 8. Document the changes and the manual steps
  - Files: docs/concepts/docker.md, docs/concepts/dev-start.md, docs/commands/add-model.md, docs/commands/add-celery.md
  - Manual steps for existing projects (Compose, SPA client and main.ts, dev.py, register schema); production URL uses host `db`
  - _Leverage: design.md_
  - _Requirements: 1.6, 6.1_
  - _Prompt: Implement the task for spec first-app-friction, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Technical writer | Task: Update the listed pages to match what tasks 1 to 7 did | Restrictions: document only what was implemented; mark the task in progress in tasks.md first, log it with log-implementation, then mark it complete | Success: `mkdocs build --strict` passes. Commit: docs(docker): document the database fixes and manual upgrade steps_

- [x] 9. Verify end to end
  - Files: tests/e2e/test_docker_image.py, tests/e2e/test_frontend_build.py
  - Compose test: PostgreSQL project with unedited `.env`, `up`, migrate in `web`, obtain a token
  - Check whether host and container fight over `.venv` (design.md, Open Risk) and report it
  - _Leverage: tests/e2e/helpers.py_
  - _Requirements: 6.2, 6.3, 6.4_
  - _Prompt: Implement the task for spec first-app-friction, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Test engineer | Task: Add the Compose test and run the full suite with OCTAVE_E2E=1 and OCTAVE_E2E_DOCKER=1 | Restrictions: remove every container, volume and image the test creates; do not use fixed host ports that are already taken; mark the task in progress in tasks.md first, log it with log-implementation, then mark it complete | Success: all tests pass, or failures are reported with their output. Commit: test(docker): start a generated project with Compose_
