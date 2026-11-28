# Tasks Document

- [ ] 1. Library: CrudFormModal, saving event, reload methods, formMode type, version 4
  - File: src/django_octave/templates/frontend_lib/CrudFormModal.vue, CrudForm.vue, CrudList.vue, CrudDetail.vue, types.ts, all headers
  - New CrudFormModal (UModal from lg, UDrawer below, form only while open, title from crud.new/crud.edit, toast crud.saved via useToast imported from @nuxt/ui/composables, not dismissible while saving, slots passed through); CrudForm emits saving; CrudList and CrudDetail expose reload; CrudConfig.formMode; raise every header to version 4
  - Purpose: forms in a dialog (requirements 2.1-2.7, 4.1-4.4, 5.3)
  - _Leverage: frontend_lib/CrudFilterButton.vue (matchMedia pattern), CrudForm.vue_
  - _Requirements: 2.1-2.7, 4.1-4.4, 5.3_
  - _Prompt: Implement the task for spec frontend-modal-forms, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Frontend Developer (Vue 3, Nuxt UI 4) | Task: New CrudFormModal (UModal from lg, UDrawer below, form only while open, title from crud.new/crud.edit, toast crud.saved via useToast imported from @nuxt/ui/composables, not dismissible while saving, slots passed through); CrudForm emits saving; CrudList and CrudDetail expose reload; CrudConfig.formMode; raise every header to version 4 | Restrictions: No new dependency; text only through t(); keep slots and events of existing components. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: Library typechecks and builds; closed dialog renders nothing_

- [ ] 2. Locale texts
  - File: src/django_octave/templates/frontend/src/locales/en.json, de.json
  - Add crud.saved in English and German
  - Purpose: forms in a dialog (requirements 4.5)
  - _Leverage: existing locale files_
  - _Requirements: 4.5_
  - _Prompt: Implement the task for spec frontend-modal-forms, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python Developer | Task: Add crud.saved in English and German | Restrictions: Keep en and de keys identical; same placeholders. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: Parity tests pass_

- [ ] 3. Generator: form mode in config, pages, wiring and plumbing
  - File: src/django_octave/frontend_gen/crud_types.py, crud_pages.py, crud_setup.py, crud_wire.py, templates/frontend_crud/models/config.ts.j2, pages/ListView.vue.j2, DetailView.vue.j2, actions/add_frontend_crud.py, add_frontend.py, new_project.py, commands/*.py
  - parse_form_mode (page or modal, error names both); ResourceSpec.form_mode; config formMode; ListView and DetailView templates with a modal variant; CreateView and EditView only in page mode; --force switching removes or creates them and reports removals; build_routes_body follows files on disk; form_mode argument and --form-mode option (default page) on add-frontend-crud, add-frontend and new; library warning names a modal model on an older library
  - Purpose: forms in a dialog (requirements 1.1-1.5, 3.1-3.5, 5.1, 5.2)
  - _Leverage: crud_pages.py, crud_wire.py, actions_
  - _Requirements: 1.1-1.5, 3.1-3.5, 5.1, 5.2_
  - _Prompt: Implement the task for spec frontend-modal-forms, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python Developer | Task: parse_form_mode (page or modal, error names both); ResourceSpec.form_mode; config formMode; ListView and DetailView templates with a modal variant; CreateView and EditView only in page mode; --force switching removes or creates them and reports removals; build_routes_body follows files on disk; form_mode argument and --form-mode option (default page) on add-frontend-crud, add-frontend and new; library warning names a modal model on an older library | Restrictions: Page mode output must equal today's; keep CLI/action parity; all-or-nothing; refuse a bad mode before any write. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: Both modes generate the right files and routes; dry run lists creations and removals_

- [ ] 4. Tests
  - File: tests/frontend_gen/, tests/commands/, tests/agent_assets, snapshots
  - Unit and integration tests per the design incl. mode validation, files and routes in both modes, switching with --force, config formMode, template scan covers the new component, locale parity, parity and schema, help snapshots and skill sync updated deliberately
  - Purpose: forms in a dialog (requirements 1-5)
  - _Leverage: existing tests in the same folders_
  - _Requirements: 1-5_
  - _Prompt: Implement the task for spec frontend-modal-forms, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python Test Engineer | Task: Unit and integration tests per the design incl. mode validation, files and routes in both modes, switching with --force, config formMode, template scan covers the new component, locale parity, parity and schema, help snapshots and skill sync updated deliberately | Restrictions: No network in unit tests. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: uv run pytest and ruff pass_

- [ ] 5. End-to-end build
  - File: tests/e2e/test_frontend_build.py (OCTAVE_E2E=1)
  - pnpm build of a project with one page model and one modal model; record that the dialog was not checked in a browser
  - Purpose: forms in a dialog (requirements 5.4, 5.5)
  - _Leverage: tests/e2e/test_frontend_build.py_
  - _Requirements: 5.4, 5.5_
  - _Prompt: Implement the task for spec frontend-modal-forms, first run spec-workflow-guide to get the workflow guide then implement the task: Role: QA Engineer | Task: pnpm build of a project with one page model and one modal model; record that the dialog was not checked in a browser | Restrictions: Skipped unless OCTAVE_E2E=1; do not claim a browser check that was not done. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: Build passes_

- [ ] 6. Docs and roadmap
  - File: docs/commands/add-frontend-crud.md, add-frontend.md, new.md, docs/roadmap.md
  - Document --form-mode, what each mode generates, switching with --force, CrudFormModal and its slots, that the dialog has not been checked in a browser, and move frontend-modal-forms to shipped
  - Purpose: forms in a dialog (requirements 5.5)
  - _Leverage: docs/commands/add-frontend-crud.md_
  - _Requirements: 5.5_
  - _Prompt: Implement the task for spec frontend-modal-forms, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Technical Writer | Task: Document --form-mode, what each mode generates, switching with --force, CrudFormModal and its slots, that the dialog has not been checked in a browser, and move frontend-modal-forms to shipped | Restrictions: Describe only verified behaviour. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: mkdocs strict build and sync tests pass_

