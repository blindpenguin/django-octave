# Tasks Document

- [x] 1. Write the dev.py template: plan and data classes
  - File: src/django_octave/templates/project/scripts/dev.py.j2
  - Dataclasses Step, Server, Plan and the pure plan(root, options) function: .env copy, migrate step, frontend install step (pnpm or npm by lockfile), missing pnpm/node notes and --require-frontend problem, port-in-use problems, CORS origin and VITE_API_BASE_URL for custom ports, Celery/tenancy notes from .octave.toml, --backend-only/--frontend-only/--no-setup
  - Purpose: one-command project start (requirements 1.2, 2.1-2.4, 2.6, 3.1-3.4, 4.1, 4.3, 5.1)
  - _Leverage: frontend_gen/django_patch.py (CORS defaults), project/marker.py_
  - _Requirements: 1.2, 2.1-2.4, 2.6, 3.1-3.4, 4.1, 4.3, 5.1_
  - _Prompt: Implement the task for spec dev-start, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python Developer | Task: Dataclasses Step, Server, Plan and the pure plan(root, options) function: .env copy, migrate step, frontend install step (pnpm or npm by lockfile), missing pnpm/node notes and --require-frontend problem, port-in-use problems, CORS origin and VITE_API_BASE_URL for custom ports, Celery/tenancy notes from .octave.toml, --backend-only/--frontend-only/--no-setup | Restrictions: Standard library only; plan() spawns nothing and writes nothing; no shell strings. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts) when done, then mark it [x] | Success: plan() returns the expected steps, servers, notes and problems for each case in the design_

- [x] 2. Write the dev.py template: runner and main
  - File: src/django_octave/templates/project/scripts/dev.py.j2
  - run_setup, run_servers (own process group, prefixed output on threads, SIGTERM then SIGKILL, stop on Ctrl+C or when a server exits, non-zero exit naming the failed one) and main with argparse options and --help text
  - Purpose: one-command project start (requirements 1.2-1.5, 2.5, 4.2)
  - _Leverage: design.md Error Handling_
  - _Requirements: 1.2-1.5, 2.5, 4.2_
  - _Prompt: Implement the task for spec dev-start, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python Developer | Task: run_setup, run_servers (own process group, prefixed output on threads, SIGTERM then SIGKILL, stop on Ctrl+C or when a server exits, non-zero exit naming the failed one) and main with argparse options and --help text | Restrictions: Argument lists only; Unix only (Windows is out of scope); never print .env values; no superuser, makemigrations or source edits. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts) when done, then mark it [x] | Success: Both servers start and stop together, output lines are labelled api and web, a failed setup step stops before any server starts_

- [x] 3. Generator helper and wiring
  - File: src/django_octave/project/dev_script.py, actions/new_project.py, frontend_gen/setup.py, templates/project/README.md.j2
  - write_dev_script(root, force=False) writes scripts/dev.py if missing and never replaces one; call it from new and setup_frontend; README Quick start names uv run python scripts/dev.py first and keeps the manual steps and the Docker section
  - Purpose: one-command project start (requirements 1.1, 4.4)
  - _Leverage: frontend_gen/crud_lib.py (write-once pattern), actions/new_project.py_
  - _Requirements: 1.1, 4.4_
  - _Prompt: Implement the task for spec dev-start, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python Developer | Task: write_dev_script(root, force=False) writes scripts/dev.py if missing and never replaces one; call it from new and setup_frontend; README Quick start names uv run python scripts/dev.py first and keeps the manual steps and the Docker section | Restrictions: Keep all-or-nothing and dry-run behaviour; no change to action arguments. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts) when done, then mark it [x] | Success: new writes the script with and without a frontend, add-frontend writes it when missing, an edited one is kept, dry-run lists it_

- [x] 4. Agent instructions and skill
  - File: src/django_octave/agent_install/targets/shared_skill.py, src/django_octave/agent_assets/skills/django-octave/SKILL.md, docs
  - Add one line naming uv run python scripts/dev.py to instructions() and the skill, re-run scripts/sync_agent_assets.py and refresh snapshots
  - Purpose: one-command project start (requirements 4.5)
  - _Leverage: the uv-run line added earlier_
  - _Requirements: 4.5_
  - _Prompt: Implement the task for spec dev-start, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python Developer | Task: Add one line naming uv run python scripts/dev.py to instructions() and the skill, re-run scripts/sync_agent_assets.py and refresh snapshots | Restrictions: Keep the skill neutral of vendor names and within its size limits. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts) when done, then mark it [x] | Success: Sync check and skill tests pass_

- [x] 5. Unit and integration tests
  - File: tests/project/test_dev_script.py, tests for new and add-frontend
  - Load the rendered file as a module and test plan() for each case in the design, compile it, assert it imports only the standard library, and test generation wiring
  - Purpose: one-command project start (requirements 5.1, 5.2)
  - _Leverage: tests/frontend_gen/test_crud_lib.py_
  - _Requirements: 5.1, 5.2_
  - _Prompt: Implement the task for spec dev-start, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python Test Engineer | Task: Load the rendered file as a module and test plan() for each case in the design, compile it, assert it imports only the standard library, and test generation wiring | Restrictions: No process spawning and no network in unit tests; follow tests rules (one behaviour per test). Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts) when done, then mark it [x] | Success: uv run pytest and ruff pass_

- [x] 6. End-to-end start test
  - File: tests/e2e/test_dev_start.py (OCTAVE_E2E=1)
  - Generate a project with a frontend, run scripts/dev.py on free ports, poll the API root and the Vite page, send SIGINT, assert the ports are free and no child remains; a second run must not repeat the install
  - Purpose: one-command project start (requirements 5.3, 1.3)
  - _Leverage: tests/e2e/test_frontend_build.py_
  - _Requirements: 5.3, 1.3_
  - _Prompt: Implement the task for spec dev-start, first run spec-workflow-guide to get the workflow guide then implement the task: Role: QA Engineer | Task: Generate a project with a frontend, run scripts/dev.py on free ports, poll the API root and the Vite page, send SIGINT, assert the ports are free and no child remains; a second run must not repeat the install | Restrictions: Skipped unless OCTAVE_E2E=1; always kill leftovers in teardown. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts) when done, then mark it [x] | Success: Test passes and leaves nothing running_

- [x] 7. Document and update the roadmap
  - File: docs/getting-started, docs/commands/new.md, docs/commands/add-frontend.md, docs/roadmap.md
  - Describe the command, options and what it does and does not do (no superuser, no Celery worker); move dev-start to shipped and update item 16
  - Purpose: one-command project start (requirements 1.1)
  - _Leverage: docs/commands/add-frontend-crud.md_
  - _Requirements: 1.1_
  - _Prompt: Implement the task for spec dev-start, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Technical Writer | Task: Describe the command, options and what it does and does not do (no superuser, no Celery worker); move dev-start to shipped and update item 16 | Restrictions: Describe only verified behaviour. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts) when done, then mark it [x] | Success: mkdocs strict build passes_

