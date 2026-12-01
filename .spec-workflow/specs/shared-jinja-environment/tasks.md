# Tasks Document

- [x] 1. Capture the output of the current code for the before and after comparison
  - Files: none in the repository (scratchpad script and a scratchpad directory only)
  - Write a throwaway script that runs `new` and the frontend commands for the six argument sets in design.md, plus `render_auth_api` for both multitenancy values, and stores the trees in a scratchpad directory named before
  - Purpose: a baseline taken from the unmodified code
  - _Requirements: 3.2, 3.3_
  - _Prompt: Implement the task for spec shared-jinja-environment, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python developer | Task: Generate baseline trees from the unmodified code as described in design.md, Output comparison | Restrictions: do not change anything under src/ or tests/, keep the script and the output in the scratchpad, mark the task in progress in tasks.md first, log with log-implementation, then mark it complete | Success: baseline trees exist for every argument set and for render_auth_api, and the script can be rerun against changed code_

- [x] 2. Add the factory, its tests and the guard test
  - Files: src/django_octave/rendering/environment.py, tests/rendering/test_environment.py
  - `make_environment(root: Path) -> Environment` with the settings from design.md, raising FileNotFoundError naming the directory when root is not a directory
  - Tests for strict undefined, kept trailing newline, block tags on their own line, the missing directory, and the ast-based guard that only the factory module calls Environment; mark the guard as an expected failure (xfail, strict) until task 5
  - _Leverage: src/django_octave/rendering/text.py, tests/rendering/test_text.py_
  - _Requirements: 1.1, 1.2, 1.3, 4.1, 4.2_
  - _Prompt: Implement the task for spec shared-jinja-environment, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python developer | Task: Add rendering/environment.py and its tests as described in design.md | Restrictions: the module imports only jinja2 and pathlib, do not touch the callers yet, no cache in the factory, mark in progress first, log with log-implementation, then mark complete | Success: tests pass, the guard is xfail strict, ruff clean. Commit: refactor(rendering): add make_environment_

- [x] 3. Move the rendering callers to the factory
  - Files: src/django_octave/rendering/engine.py, src/django_octave/rendering/app_writer.py, src/django_octave/rendering/text.py
  - `create_environment` keeps its signature and its own missing-directory message; `render_app` and `render_text` use `make_environment`; remove imports that became unused
  - _Leverage: rendering/environment.py_
  - _Requirements: 2.1, 2.2, 2.3_
  - _Prompt: Implement the task for spec shared-jinja-environment, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python developer | Task: Replace the inline Environment construction in the three rendering modules with make_environment | Restrictions: keep public names, error messages and the cache in render_text, change nothing else, mark in progress first, log with log-implementation, then mark complete | Success: full pytest passes, goldens unchanged. Commit: refactor(rendering): build environments with make_environment_

- [x] 4. Move the frontend callers to the factory
  - Files: src/django_octave/frontend_gen/setup.py, src/django_octave/frontend_gen/crud_pages.py, src/django_octave/frontend_gen/django_patch.py
  - `create_frontend_environment` and `create_crud_environment` keep their names and messages; `render_auth_api` uses `make_environment(AUTH_API_TEMPLATES)`; remove unused imports
  - _Leverage: rendering/environment.py_
  - _Requirements: 2.1, 2.2, 3.3_
  - _Prompt: Implement the task for spec shared-jinja-environment, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python developer | Task: Replace the inline Environment construction in the three frontend_gen modules with make_environment | Restrictions: keep public names and error messages, change nothing else, mark in progress first, log with log-implementation, then mark complete | Success: full pytest passes. Commit: refactor(frontend): build environments with make_environment_

- [x] 5. Turn the guard on and compare the output
  - Files: tests/rendering/test_environment.py
  - Remove the xfail from the guard; run ruff check, ruff format check, full pytest; rerun the task 1 script against the changed code into a scratchpad directory named after, and `diff -r` it with before, ignoring only the generated secret values; compare `render_auth_api`
  - Record the result (the six argument sets, any difference) in the implementation log
  - _Requirements: 3.1, 3.2, 3.3, 4.1_
  - _Prompt: Implement the task for spec shared-jinja-environment, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python test engineer | Task: Enable the guard test and run the full verification in design.md, Output comparison | Restrictions: do not weaken any test, report every difference found with its output instead of hiding it, mark in progress first, log with log-implementation, then mark complete | Success: guard passes, suite passes, trees identical except secrets. Commit: test(rendering): fail on a hand-built Jinja environment_

- [x] 6. Update the roadmap
  - Files: docs/roadmap.md
  - Item 19: say six places, mark it done with the spec name; no other change
  - Commit with the spec: docs(spec): add the shared-jinja-environment spec
  - _Requirements: Introduction_
  - _Prompt: Implement the task for spec shared-jinja-environment, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Technical writer | Task: Close roadmap item 19 | Restrictions: only that item, mark in progress first, log with log-implementation, then mark complete | Success: item 19 is struck through and says done with the spec name, strict mkdocs build passes_
