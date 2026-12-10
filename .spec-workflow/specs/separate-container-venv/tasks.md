# Tasks Document

- [x] 1. Give the development containers their own environment
  - Files: src/django_octave/templates/project/Dockerfile.j2, tests/rendering/test_render_project.py
  - `UV_PROJECT_ENVIRONMENT=/home/app/.venv` in the `dev` stage, with a comment saying why
  - Test per database that only the `dev` stage sets it
  - _Leverage: tests/rendering/test_render_project.py_
  - _Requirements: 1.1, 1.4, 2.1-2.4, 3.1-3.3, 4.2_
  - _Prompt: Implement the task for spec separate-container-venv, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Django developer who knows Docker | Task: Implement the Dockerfile change in design.md | Restrictions: do not change builder, runtime, the Compose files or dev.py; mark the task in progress in tasks.md first, log it with log-implementation, then mark it complete | Success: tests pass. Commit: fix(docker): keep the containers' virtualenv out of the project folder_

- [x] 2. Test that host and containers run side by side
  - Files: tests/e2e/test_docker_image.py
  - With Celery: host `uv sync`, `up`, host `uv run`; web, worker and beat keep running, web answers, host `pyvenv.cfg` unchanged
  - Without a host `.venv`: `up` creates none
  - _Leverage: test_compose_up_reaches_the_database_with_an_unedited_env_file_
  - _Requirements: 1.1-1.4, 4.3_
  - _Prompt: Implement the task for spec separate-container-venv, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Test engineer | Task: Add the end-to-end checks of design.md and run the Docker suite with OCTAVE_E2E_DOCKER=1 | Restrictions: random host ports only; remove every container, volume and image the test creates; mark the task in progress in tasks.md first, log it with log-implementation, then mark it complete | Success: the new checks fail without task 1 and pass with it. Commit: test(docker): run uv on the host while the stack is up_

- [x] 3. Document where each environment lives
  - Files: docs/concepts/docker.md
  - Both environments, restart or rebuild after adding a dependency, the manual change for existing projects
  - _Leverage: docs/concepts/docker.md_
  - _Requirements: 4.1_
  - _Prompt: Implement the task for spec separate-container-venv, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Technical writer | Task: Update the page as design.md says | Restrictions: document only what was implemented; mark the task in progress in tasks.md first, log it with log-implementation, then mark it complete | Success: `mkdocs build --strict` passes. Commit: docs(docker): explain the host and container virtualenvs_
