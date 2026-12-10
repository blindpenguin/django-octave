# Tasks Document

- [x] 1. Run uv in the development containers as the project's owner
  - Files: src/django_octave/templates/project/Dockerfile.j2, tests/rendering/test_render_project.py
  - Wrapper at `/usr/local/bin/uv`, real binary at `/usr/local/lib/uv/uv`; `chmod` of `/home/app`, `HOME` and `USER root` after the build steps
  - Test per database that only the `dev` stage has them
  - _Leverage: the dev stage and its test for UV_PROJECT_ENVIRONMENT_
  - _Requirements: 1.1-1.4, 2.1, 2.2, 3.1-3.4, 4.2_
  - _Prompt: Implement the task for spec dev-container-user, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Django developer who knows Docker | Task: Implement the Dockerfile change in design.md | Restrictions: do not change builder, runtime, the Compose files or dev.py; mark the task in progress in tasks.md first, log it with log-implementation, then mark it complete | Success: tests pass and the existing Docker tests pass. Commit: fix(docker): run the dev containers as the owner of the project_

- [x] 2. Test the stack with another owner
  - Files: tests/e2e/test_docker_image.py
  - Project owned by another UID, set through a throw-away container and restored afterwards: services keep running, files made by `exec` belong to that UID, the server is not root
  - Owned by root and world-writable: `exec` runs as 1000
  - Remove `_let_containers_write`
  - _Leverage: the two Compose tests in test_docker_image.py_
  - _Requirements: 4.3, 4.4_
  - _Prompt: Implement the task for spec dev-container-user, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Test engineer | Task: Add the end-to-end checks of design.md and run the Docker suite with OCTAVE_E2E_DOCKER=1 | Restrictions: no sudo; random host ports; always restore the owner and remove containers, volumes and images; mark the task in progress in tasks.md first, log it with log-implementation, then mark it complete | Success: the new test fails without task 1 and the Docker suite passes with it. Commit: test(docker): run the stack with a project owned by another user_

- [x] 3. Document which user the containers use
  - Files: docs/concepts/docker.md
  - How the user is chosen, that container commands go through `uv run`, the manual change for existing projects
  - _Leverage: docs/concepts/docker.md_
  - _Requirements: 4.1_
  - _Prompt: Implement the task for spec dev-container-user, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Technical writer | Task: Update the page as design.md says | Restrictions: document only what was implemented; mark the task in progress in tasks.md first, log it with log-implementation, then mark it complete | Success: `mkdocs build --strict` passes. Commit: docs(docker): explain which user the dev containers run as_
