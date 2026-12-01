# Tasks Document

- [x] 1. Record golden output of the current test-gen builders
  - Files: tests/api_parts/test_test_gen_golden.py, tests/api_parts/golden/*.txt
  - Write a throwaway script (outside the repository, in the scratchpad) that calls the UNMODIFIED builders for every case in the design and writes one `.txt` per case; add the test that compares each builder's output to its golden file
  - Cases: model factory (no fields, every field kind, FK to User, FK to another app, FK with no target, tenant-aware), tenant factory, user factory, API test (plain, anonymous, tenant, owner, owner+tenant, owner kw without owner scoping, tenant+owner kw), model test, `ensure_test_fixtures` (no conftest, conftest without pytest import, fixtures already present, with and without multitenancy)
  - Purpose: prove the refactor changes no output
  - Commit on its own: `test(add-test): record the generated test text`
  - _Leverage: tests/api_parts/test_test_gen.py (how ModelFieldInfo is built), tests/api_parts/test_test_gen_owner.py_
  - _Requirements: 1.1, 1.2, 1.3_
  - _Prompt: Implement the task for spec test-gen-templates, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python test engineer | Task: Record golden files from the current, unmodified test_gen builders and add a test that compares against them, covering every branch listed in design.md | Restrictions: Do not change src/ in this task, take the goldens before any refactor, do not hand-edit golden files, keep the generator script out of the repository, mark the task [-] in tasks.md first, log with log-implementation, then mark [x] | Success: goldens committed, test passes against the current code, every branch of the builders is exercised_

- [x] 2. Add `render_text` and the templates directory
  - Files: src/django_octave/rendering/text.py, tests/rendering/test_text.py, src/django_octave/templates/tests/ (directory with a first template used by the test)
  - `render_text(name, **values) -> str` with a cached Environment (StrictUndefined, no autoescape, keep_trailing_newline, trim_blocks, lstrip_blocks), loader on `templates/tests/`
  - Tests: renders a template; an unknown template raises; a missing variable raises
  - Do not edit `rendering/engine.py` or `rendering/app_writer.py`
  - _Leverage: src/django_octave/rendering/engine.py (environment settings)_
  - _Requirements: 2.3, Reliability_
  - _Prompt: Implement the task for spec test-gen-templates, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python developer | Task: Add rendering/text.py with render_text and its tests as described in design.md | Restrictions: no new dependency, do not touch engine.py or app_writer.py, mark [-] first, log with log-implementation, then mark [x] | Success: tests pass, ruff clean_

- [x] 3. Move the tenant factory, user factory, model test and conftest text to templates
  - Files: src/django_octave/api_parts/test_gen.py, `templates/tests/` tenant_factory, user_factory, model_test, conftest_base, conftest_fixtures and conftest_tenant_fixtures (each `.py.j2`)
  - Replace `build_tenant_factory_source`, `build_user_factory_source`, `build_model_test_source`, `_FIXTURE_BLOCK`, `_TENANT_FIXTURE_BLOCK` and the conftest skeleton with `render_text` calls; `ensure_test_fixtures` keeps its logic
  - Goldens must stay green; commit: `refactor(add-test): render the simple test stubs from templates`
  - _Leverage: rendering/text.py, the goldens from task 1_
  - _Requirements: 2.1, 2.2, 3.1, 3.2, 4.2_
  - _Prompt: Implement the task for spec test-gen-templates, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python developer | Task: Move the listed text into Jinja templates and render it through render_text, keeping function names and signatures | Restrictions: output must be byte-identical (goldens), keep decisions in Python, use Jinja raw blocks for literal braces, mark [-] first, log with log-implementation, then mark [x] | Success: goldens and the full suite pass_

- [x] 4. Move the model factory text to a template
  - Files: src/django_octave/api_parts/test_gen.py, src/django_octave/templates/tests/model_factory.py.j2
  - `_field_factory_line` stays in Python; the header, class and `pass` fallback move to the template; `field_lines` carries the tenant line first when present
  - Goldens stay green; commit: `refactor(add-test): render the model factory from a template`
  - _Leverage: rendering/text.py, goldens_
  - _Requirements: 2.1, 2.2, 3.1, 4.1_
  - _Prompt: Implement the task for spec test-gen-templates, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python developer | Task: Render build_model_factory_source from model_factory.py.j2 with field_lines, needs_user, names | Restrictions: byte-identical output, no logic in the template beyond if/for, mark [-] first, log with log-implementation, then mark [x] | Success: goldens and the full suite pass_

- [x] 5. Move the API test text to one template
  - Files: src/django_octave/api_parts/test_gen.py, src/django_octave/templates/tests/api_test.py.j2
  - Replace `_build_api_test_source`, the string patching in `build_api_test_source` (and its `assert marker in source`) and `_owner_tests_source` with one template using `tenant_aware`, `anonymous_list_ok` and `owner_field` conditionals; Python computes `factory_call`, `mine`, `theirs`, `client`, `manager`, `args`, `other_args`
  - Reproduce blank lines exactly as the goldens show; keep the import order of the current owner output
  - Goldens stay green; commit: `refactor(add-test): render the API tests from one template`
  - _Leverage: rendering/text.py, goldens, tests/api_parts/test_test_gen_owner.py_
  - _Requirements: 2.1, 2.2, 3.1, 4.1, 4.2_
  - _Prompt: Implement the task for spec test-gen-templates, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python developer with Jinja experience | Task: Collapse the two API-test f-strings, the owner string patching and the owner-tests f-string into api_test.py.j2 as described in design.md | Restrictions: byte-identical output for all seven API goldens, literal braces via Jinja raw blocks, no copy of the template per case, mark [-] first, log with log-implementation, then mark [x] | Success: goldens and the full suite pass, test_gen.py has no multi-line Python source in string literals_

- [x] 6. Check the wheel, the generated project, and the size
  - Files: tests/agent_assets/test_wheel_contents.py or a new tests/test_template_wheel.py
  - Assert every file in `templates/tests/` is in the built wheel; run `ruff check` and `ruff format --check`, the full `pytest`, and the e2e suite with `OCTAVE_E2E=1`
  - Record `test_gen.py` line count before (685) and after
  - _Leverage: tests/agent_assets/test_wheel_contents.py_
  - _Requirements: 2.4, 3.3, 3.4_
  - _Prompt: Implement the task for spec test-gen-templates, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python test engineer | Task: Add the wheel-contents check for templates/tests and run the full verification listed above | Restrictions: do not weaken or skip existing tests, report any failure with its output, mark [-] first, log with log-implementation, then mark [x] | Success: all checks green, line counts recorded_

- [x] 7. Close the audit item and the roadmap
  - Files: docs/code-audit-2026-11-23.md, docs/roadmap.md
  - Update section 3 item 6 and the status line: what moved (test_gen, with line counts) and why cst_util, serializer_gen, viewset_gen and task_gen were left (logic, not text)
  - Add the shared-Jinja-environment follow-up (engine.py, app_writer.py, text.py) to the roadmap or audit as a possible item
  - Commit: `docs(spec): record the test-gen-templates spec and close audit item 6`
  - _Requirements: 5.1, 5.2_
  - _Prompt: Implement the task for spec test-gen-templates, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Technical writer | Task: Update the audit and roadmap as listed | Restrictions: only those two docs, state facts that were measured, mark [-] first, log with log-implementation, then mark [x] | Success: audit item 6 is marked done with the reason for the four modules left alone_
