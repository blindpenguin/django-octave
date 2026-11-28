# Tasks Document

- [ ] 1. Generator: locales.py (parse, base texts, model entries, merge)
  - File: src/django_octave/frontend_gen/locales.py, templates/frontend/src/locales/en.json, de.json
  - parse_locales with validation and default en; base_texts (en, de, other codes get English); model_entry with a small German table of standard words; merge_into_files (existing values win, overwrite for --force, key order kept, invalid JSON refused with the file name, all files read before any is written); existing_locales and fallback_locale; preserve and restore locale files around the wipe of add-frontend --force
  - Purpose: translation from the first day (requirements 1.1-1.4, 3.1-3.5)
  - _Leverage: frontend_gen/crud_lib.py, naming.humanize_field_label and pluralize_
  - _Requirements: 1.1-1.4, 3.1-3.5_
  - _Prompt: Implement the task for spec frontend-i18n, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python Developer | Task: parse_locales with validation and default en; base_texts (en, de, other codes get English); model_entry with a small German table of standard words; merge_into_files (existing values win, overwrite for --force, key order kept, invalid JSON refused with the file name, all files read before any is written); existing_locales and fallback_locale; preserve and restore locale files around the wipe of add-frontend --force | Restrictions: No new dependency; never drop a key it does not know; en.json and de.json must have identical keys. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: Unit tests for parsing, merging, placeholders and key parity pass_

- [ ] 2. Frontend base: i18n.ts, main.ts, App.vue, vue-i18n dependency, switcher
  - File: src/django_octave/templates/frontend/src/i18n.ts.j2, main.ts.j2, App.vue.j2, package.json.j2, api/client.ts.j2, templates/frontend_lib/LocaleSwitcher.vue
  - createI18n from the chosen locales (initial locale: stored, browser, fallback), setLocale, localeOptions via Intl.DisplayNames, uiLocale mapping to @nuxt/ui/locale, UApp locale prop, Accept-Language header in the API client, LocaleSwitcher that renders nothing for one language
  - Purpose: translation from the first day (requirements 2.1, 4.1-4.5, 5.1)
  - _Leverage: presstotask frontend/src/i18n.ts_
  - _Requirements: 2.1, 4.1-4.5, 5.1_
  - _Prompt: Implement the task for spec frontend-i18n, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Frontend Developer (Vue 3, vue-i18n) | Task: createI18n from the chosen locales (initial locale: stored, browser, fallback), setLocale, localeOptions via Intl.DisplayNames, uiLocale mapping to @nuxt/ui/locale, UApp locale prop, Accept-Language header in the API client, LocaleSwitcher that renders nothing for one language | Restrictions: No v-html; set the html lang attribute; store the choice in localStorage inside try/catch. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: The app builds with one and with several languages_

- [ ] 3. Frontend pages and layouts use keys
  - File: src/django_octave/templates/frontend/src/pages/*.j2, layouts/*.j2, templates/frontend_crud/pages/*.j2, crud_wire.py
  - Replace every literal text in LoginView, RegisterView, HomeView, AppLayout, AuthLayout and the CRUD page templates by t(key); put the switcher in both layouts; crud_wire nav entries carry label and labelKey and AppLayout prefers the key
  - Purpose: translation from the first day (requirements 2.2, 4.1, 6.1)
  - _Leverage: frontend templates_
  - _Requirements: 2.2, 4.1, 6.1_
  - _Prompt: Implement the task for spec frontend-i18n, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Frontend Developer (Vue 3) | Task: Replace every literal text in LoginView, RegisterView, HomeView, AppLayout, AuthLayout and the CRUD page templates by t(key); put the switcher in both layouts; crud_wire nav entries carry label and labelKey and AppLayout prefers the key | Restrictions: Keep route names and behaviour; keep the English label next to the key in nav entries. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: No literal English remains in the templates; build passes_

- [ ] 4. Library version 3: messages, types, labels and components
  - File: src/django_octave/templates/frontend_lib/*
  - messages.ts calls vue-i18n (t, has); CrudConfig gets i18n and loses name and labels; labels.ts gets modelName, modelPlural, fieldLabel with fallback to the field name; fixed filter options use labelKey; CrudList, CrudForm, CrudDetail and the list controls use keys incl. sortAsc and sortDesc; raise every header to version 3
  - Purpose: translation from the first day (requirements 2.2, 2.3, 3.2, 6.2)
  - _Leverage: frontend_lib (version 2)_
  - _Requirements: 2.2, 2.3, 3.2, 6.2_
  - _Prompt: Implement the task for spec frontend-i18n, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Frontend Developer (TypeScript, Vue 3) | Task: messages.ts calls vue-i18n (t, has); CrudConfig gets i18n and loses name and labels; labels.ts gets modelName, modelPlural, fieldLabel with fallback to the field name; fixed filter options use labelKey; CrudList, CrudForm, CrudDetail and the list controls use keys incl. sortAsc and sortDesc; raise every header to version 3 | Restrictions: No English strings left in lib; keep slots and events; filters.ts stays pure. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: Library builds; a missing key shows the key, not a blank_

- [ ] 5. Locale content: keys for every text and the model entries in config and CRUD generation
  - File: src/django_octave/templates/frontend/src/locales/en.json, de.json, frontend_crud/models/config.ts.j2, frontend_gen/crud_pages.py, crud_setup.py, setup.py
  - Write the full English and German texts for common, auth, nav, list and crud; config.ts.j2 emits i18n and keys only (no labels); render_crud_pages and generate_crud(_all) merge model entries into every locale file (force overwrites that model's entry); setup_frontend writes the locale files; the library-upgrade warning mentions version 3 and i18n; collect locale warnings (placeholders)
  - Purpose: translation from the first day (requirements 1.3, 2.1, 3.1-3.4, 6.1)
  - _Leverage: frontend_gen/crud_setup.py_
  - _Requirements: 1.3, 2.1, 3.1-3.4, 6.1_
  - _Prompt: Implement the task for spec frontend-i18n, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python Developer | Task: Write the full English and German texts for common, auth, nav, list and crud; config.ts.j2 emits i18n and keys only (no labels); render_crud_pages and generate_crud(_all) merge model entries into every locale file (force overwrites that model's entry); setup_frontend writes the locale files; the library-upgrade warning mentions version 3 and i18n; collect locale warnings (placeholders) | Restrictions: All-or-nothing with the command's other files; do not translate custom field words; do not claim translations that do not exist. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: Two models merge into en/de/fr files, hand edits survive, placeholders are reported_

- [ ] 6. Action, CLI, prompts and backend settings
  - File: src/django_octave/actions/add_frontend.py, new_project.py, commands/*.py, prompts/*.py, templates/project/config/settings/base.py.j2, rendering/context.py
  - Add locale: str = en to AddFrontendArgs and NewProjectArgs and a --locale option with the same default; prompt when a terminal is attached; settings get LANGUAGE_CODE, LANGUAGES and LocaleMiddleware for new projects; add-frontend never touches settings
  - Purpose: translation from the first day (requirements 1.1, 1.4, 1.5, 5.2, 5.3)
  - _Leverage: actions/base.py arg_field, tests/actions/test_action_cli_parity.py_
  - _Requirements: 1.1, 1.4, 1.5, 5.2, 5.3_
  - _Prompt: Implement the task for spec frontend-i18n, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python Developer | Task: Add locale: str = en to AddFrontendArgs and NewProjectArgs and a --locale option with the same default; prompt when a terminal is attached; settings get LANGUAGE_CODE, LANGUAGES and LocaleMiddleware for new projects; add-frontend never touches settings | Restrictions: Keep CLI/action parity; keep golden settings files updated deliberately; old projects untouched. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: Parity, schema and MCP tests pass; settings render for new projects_

- [ ] 7. scripts/i18n.py (.po export and import)
  - File: src/django_octave/templates/frontend/scripts/i18n.py, project/frontend_i18n_script.py or setup.py
  - Stdlib-only script: export flattens locale JSON to locales-po/CODE.po with the key as msgid and the fallback text as a #. comment; import parses all .po files first, applies non-empty msgstr, reports unknown keys and fuzzy entries, refuses malformed files naming file and line; round trip leaves files unchanged
  - Purpose: translation from the first day (requirements 7.1-7.7)
  - _Leverage: dev.py pattern (stdlib script copied verbatim)_
  - _Requirements: 7.1-7.7_
  - _Prompt: Implement the task for spec frontend-i18n, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python Developer | Task: Stdlib-only script: export flattens locale JSON to locales-po/CODE.po with the key as msgid and the fallback text as a #. comment; import parses all .po files first, applies non-empty msgstr, reports unknown keys and fuzzy entries, refuses malformed files naming file and line; round trip leaves files unchanged | Restrictions: No syntax newer than the project's minimum Python; no npm dependency. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: Round trip, escapes, multi-line strings and errors covered by tests_

- [ ] 8. Tests
  - File: tests/frontend_gen/test_locales.py, test_i18n_templates.py, tests/project/test_i18n_script.py, existing page and lib tests
  - Unit tests per the design incl. the no-literal-English template scan, key parity of en/de, merge rules, CLI and schema parity, settings, script grammar for older Python; update snapshots deliberately; replace the messages.ts node tests
  - Purpose: translation from the first day (requirements 1-7)
  - _Leverage: existing tests in the same folders_
  - _Requirements: 1-7_
  - _Prompt: Implement the task for spec frontend-i18n, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python Test Engineer | Task: Unit tests per the design incl. the no-literal-English template scan, key parity of en/de, merge rules, CLI and schema parity, settings, script grammar for older Python; update snapshots deliberately; replace the messages.ts node tests | Restrictions: No network in unit tests. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: uv run pytest and ruff pass_

- [ ] 9. End-to-end and verification
  - File: tests/e2e/test_i18n.py, tests/e2e/test_frontend_build.py (OCTAVE_E2E=1)
  - pnpm build with --locale en,de,fr and two models; i18n.py export/import round trip on that project; API returns the German required-field message for Accept-Language: de; record that the visible translations and the switcher were not checked in a browser
  - Purpose: translation from the first day (requirements 1-5, 7)
  - _Leverage: tests/e2e/test_frontend_build.py_
  - _Requirements: 1-5, 7_
  - _Prompt: Implement the task for spec frontend-i18n, first run spec-workflow-guide to get the workflow guide then implement the task: Role: QA Engineer | Task: pnpm build with --locale en,de,fr and two models; i18n.py export/import round trip on that project; API returns the German required-field message for Accept-Language: de; record that the visible translations and the switcher were not checked in a browser | Restrictions: Skipped unless OCTAVE_E2E=1; do not claim a browser check that was not done. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: Tests pass and the verification notes say what was not checked_

- [ ] 10. Docs, agent text and roadmap
  - File: docs/commands/add-frontend.md, add-frontend-crud.md, new.md, docs/concepts/i18n.md, mkdocs.yml, shared_skill.py, SKILL.md, docs/roadmap.md
  - Document --locale, the locale file layout, adding a language, editing a label, placeholders, the .po workflow and its plural limit, and the upgrade notes; say in the agent instructions and skill that texts live in src/locales; move frontend-i18n to shipped and update item 16
  - Purpose: translation from the first day (requirements 6.3, 6.4, 7.6)
  - _Leverage: docs/concepts/dev-start.md_
  - _Requirements: 6.3, 6.4, 7.6_
  - _Prompt: Implement the task for spec frontend-i18n, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Technical Writer | Task: Document --locale, the locale file layout, adding a language, editing a label, placeholders, the .po workflow and its plural limit, and the upgrade notes; say in the agent instructions and skill that texts live in src/locales; move frontend-i18n to shipped and update item 16 | Restrictions: Describe only verified behaviour; name .po editors only as examples. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: mkdocs strict build and the skill sync tests pass_

