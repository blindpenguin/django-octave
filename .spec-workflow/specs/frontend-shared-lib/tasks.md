# Tasks Document

- [ ] 1. Add the library templates under templates/frontend_lib/
  - File: src/django_octave/templates/frontend_lib/ (types.ts, useCrudResource.ts, labels.ts)
  - Write types.ts (FieldKind, FieldConfig, CrudConfig), useCrudResource.ts (moved from frontend_crud/composables, plus options(relation)) and labels.ts (recordLabel, secondaryText, fieldLabel), each starting with the header `// django-octave:lib 1`
  - Purpose: part of the shared frontend library (requirements 1.4, 1.5)
  - _Leverage: templates/frontend_crud/composables/useCrudResource.ts.j2, ListView.vue.j2 (label logic)_
  - _Requirements: 1.4, 1.5_
  - _Prompt: Implement the task for spec frontend-shared-lib, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Frontend Developer (Vue 3, TypeScript) | Task: Write types.ts (FieldKind, FieldConfig, CrudConfig), useCrudResource.ts (moved from frontend_crud/composables, plus options(relation)) and labels.ts (recordLabel, secondaryText, fieldLabel), each starting with the header `// django-octave:lib 1` | Restrictions: Do not import vue in labels.ts; no new npm dependency; render values as text only. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts) when done, then mark it [x] | Success: Files compile under vue-tsc strict settings of the generated project and match the interfaces in design.md_

- [ ] 2. Add CrudList.vue, CrudForm.vue and CrudDetail.vue to the library templates
  - File: src/django_octave/templates/frontend_lib/ (the three components)
  - Implement the components with the props, events and slots in design.md. CrudForm renders every kind with `class="w-full"` in one grid column, loads FK options, maps ApiError.fields to fields. CrudDetail keeps the delete confirmation. Header `// django-octave:lib 1` as the first comment of each file
  - Purpose: part of the shared frontend library (requirements 1.4, 3.2, 4.1, 4.2, 4.3, 5.1)
  - _Leverage: frontend_crud/pages/*.vue.j2 (current behaviour), api/client.ts.j2_
  - _Requirements: 1.4, 3.2, 4.1, 4.2, 4.3, 5.1_
  - _Prompt: Implement the task for spec frontend-shared-lib, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Frontend Developer (Vue 3, Nuxt UI 4) | Task: Implement the components with the props, events and slots in design.md. CrudForm renders every kind with `class="w-full"` in one grid column, loads FK options, maps ApiError.fields to fields. CrudDetail keeps the delete confirmation. Header `// django-octave:lib 1` as the first comment of each file | Restrictions: Keep route names out of the library; no v-html; same behaviour as the current pages. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts) when done, then mark it [x] | Success: Components typecheck, expose the documented slots, and cover loading, empty, error and field-error states_

- [ ] 3. Generator: crud_lib.py
  - File: src/django_octave/frontend_gen/crud_lib.py
  - ensure_lib(frontend_dir) writes src/lib/* once, never overwrites, reads the header version and returns a warning when the packaged version is higher; idempotent
  - Purpose: part of the shared frontend library (requirements 1.1, 1.2, 1.3, 5.4)
  - _Leverage: frontend_gen/crud_pages.py (ensure_crud_composable)_
  - _Requirements: 1.1, 1.2, 1.3, 5.4_
  - _Prompt: Implement the task for spec frontend-shared-lib, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python Developer | Task: ensure_lib(frontend_dir) writes src/lib/* once, never overwrites, reads the header version and returns a warning when the packaged version is higher; idempotent | Restrictions: Do not touch an existing lib; no partial writes (use the project's all-or-nothing write path). Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts) when done, then mark it [x] | Success: Unit tests for fresh write, existing lib kept, older-version warning, second run changes nothing_

- [ ] 4. Per-model config and thin page templates
  - File: src/django_octave/`templates/frontend_crud/models/config.ts.j2`, pages/*.vue.j2, frontend_gen/crud_pages.py
  - Render `src/models/{plural}.ts` from ResourceSpec and replace the four page templates by 15-25 line pages using the library; remove ensure_crud_composable and the label/form/FK logic from pages
  - Purpose: part of the shared frontend library (requirements 2.1, 2.2, 2.3, 3.1, 3.3, 1.5)
  - _Leverage: frontend_gen/crud_fields.py, crud_types.py, naming.humanize_field_label_
  - _Requirements: 2.1, 2.2, 2.3, 3.1, 3.3, 1.5_
  - _Prompt: Implement the task for spec frontend-shared-lib, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python and Vue Developer | Task: Render `src/models/{plural}.ts` from ResourceSpec and replace the four page templates by 15-25 line pages using the library; remove ensure_crud_composable and the label/form/FK logic from pages | Restrictions: Keep route names `{plural}-list`, `-detail`, `-create`, `-edit`; keep --force semantics; do not change crud_wire. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts) when done, then mark it [x] | Success: Generated pages contain no primaryLabel, unwrapList or apiJson; config lists every field with kind and relation_

- [ ] 5. Wire ensure_lib into add-frontend, new --frontend and add-frontend-crud
  - File: src/django_octave/frontend_gen/crud_setup.py, the add-frontend generator, actions/add_frontend_crud.py
  - Write src/lib/ in add-frontend and in add-frontend-crud when absent; surface the version warning in the action result; dry-run lists lib, models and pages
  - Purpose: part of the shared frontend library (requirements 1.1, 1.2, 1.3, 5.2)
  - _Leverage: frontend_gen/crud_setup.py_
  - _Requirements: 1.1, 1.2, 1.3, 5.2_
  - _Prompt: Implement the task for spec frontend-shared-lib, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python Developer | Task: Write src/lib/ in add-frontend and in add-frontend-crud when absent; surface the version warning in the action result; dry-run lists lib, models and pages | Restrictions: Do not change the action arguments or the CLI parity; keep all-or-nothing. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts) when done, then mark it [x] | Success: Dry run lists every file and writes nothing; a project with old pages and the old composable still accepts a second model_

- [ ] 6. Update tests and snapshots
  - File: tests/frontend_gen/test_crud_pages.py, test_crud_setup.py, snapshots, tests for crud_lib
  - Replace the page assertions with config and thin-page assertions; add the crud_lib tests; add the add-frontend-crud dry-run and legacy-project tests
  - Purpose: part of the shared frontend library (requirements 5.1, 5.2, 5.4)
  - _Leverage: existing tests/frontend_gen/*_
  - _Requirements: 5.1, 5.2, 5.4_
  - _Prompt: Implement the task for spec frontend-shared-lib, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python Test Engineer | Task: Replace the page assertions with config and thin-page assertions; add the crud_lib tests; add the add-frontend-crud dry-run and legacy-project tests | Restrictions: Do not weaken existing assertions on routes and wiring; no network in unit tests. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts) when done, then mark it [x] | Success: uv run pytest and ruff pass_

- [ ] 7. End-to-end build and manual check
  - File: tests/e2e/ (OCTAVE_E2E=1)
  - Generate a project with text, boolean, decimal and FK fields, run pnpm install, vue-tsc -b and vite build; record a manual browser check of list, form sizing, FK select and field errors in the verification notes
  - Purpose: part of the shared frontend library (requirements 5.3, 4.1)
  - _Leverage: tests/e2e/test_mcp_generation.py_
  - _Requirements: 5.3, 4.1_
  - _Prompt: Implement the task for spec frontend-shared-lib, first run spec-workflow-guide to get the workflow guide then implement the task: Role: QA Engineer | Task: Generate a project with text, boolean, decimal and FK fields, run pnpm install, vue-tsc -b and vite build; record a manual browser check of list, form sizing, FK select and field errors in the verification notes | Restrictions: Skipped unless OCTAVE_E2E=1; do not claim a browser check that was not done. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts) when done, then mark it [x] | Success: Build passes; the manual check is recorded honestly (done or not done)_

- [ ] 8. Document the library and how to override
  - File: docs/ (frontend and CRUD pages), docs/roadmap.md, README if it lists frontend features
  - Describe src/lib/, the model config, and how to override one field (slot), one column and a whole page; move frontend-shared-lib to Already shipped
  - Purpose: part of the shared frontend library (requirements 3.4)
  - _Leverage: docs/commands/add-frontend-crud.md_
  - _Requirements: 3.4_
  - _Prompt: Implement the task for spec frontend-shared-lib, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Technical Writer | Task: Describe src/lib/, the model config, and how to override one field (slot), one column and a whole page; move frontend-shared-lib to Already shipped | Restrictions: Describe only what was verified; no marketing text. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts) when done, then mark it [x] | Success: mkdocs strict build passes and the roadmap is current_

