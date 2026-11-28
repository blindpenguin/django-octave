# Tasks Document

- [x] 1. Backend: pagination class, settings and FK `in` filters
  - File: src/django_octave/templates/project/apps/core/pagination.py.j2 (or plain .py), templates/project/config/settings/base.py.j2, src/django_octave/api_parts/viewset_gen.py
  - Add StandardPagination (page_size 25, page_size_query_param page_size, max_page_size 100) to apps/core and set DEFAULT_PAGINATION_CLASS; make generated viewsets use the dict form of filterset_fields with exact and in when a filtered field is a foreign key, and keep the list form otherwise
  - Purpose: list search, filters, sorting and paging (requirements 6.1, 6.2, 6.6)
  - _Leverage: inspect/model_fields.py, api_parts/viewset_gen.py_
  - _Requirements: 6.1, 6.2, 6.6_
  - _Prompt: Implement the task for spec frontend-filters, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python/Django Developer | Task: Add StandardPagination (page_size 25, page_size_query_param page_size, max_page_size 100) to apps/core and set DEFAULT_PAGINATION_CLASS; make generated viewsets use the dict form of filterset_fields with exact and in when a filtered field is a foreign key, and keep the list form otherwise | Restrictions: Never touch existing projects; keep add-viewset --filter behaviour for non-FK fields; keep stable --force regeneration. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: New projects paginate; a viewset with an FK filter has the dict form; existing viewset tests updated; no change to old projects_

- [x] 2. Generator: read viewset lists and derive filters, search and sorts
  - File: src/django_octave/frontend_gen/crud_discover.py, crud_types.py, crud_fields.py
  - Parse filterset_fields (list or dict), search_fields and ordering_fields with ast into ResourceSpec; add CrudFilter and build_crud_filters (fk->multi with __in, bool->single Yes/No, others skipped, warning only for number/UUID), sorts in both directions, search flag
  - Purpose: list search, filters, sorting and paging (requirements 4.1, 4.2, 4.3, 4.5)
  - _Leverage: crud_fields.build_crud_fields, naming.humanize_field_label_
  - _Requirements: 4.1, 4.2, 4.3, 4.5_
  - _Prompt: Implement the task for spec frontend-filters, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python Developer | Task: Parse filterset_fields (list or dict), search_fields and ordering_fields with ast into ResourceSpec; add CrudFilter and build_crud_filters (fk->multi with __in, bool->single Yes/No, others skipped, warning only for number/UUID), sorts in both directions, search flag | Restrictions: Treat non-literal values as absent; do not change form generation; no warning for text fields covered by search. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: Unit tests cover list/dict/non-literal forms and each field type; missing lists give no controls_

- [x] 3. Library: filters.ts, messages.ts and extended types
  - File: src/django_octave/templates/frontend_lib/filters.ts, messages.ts, types.ts
  - Pure filter helpers (isFilterActive, filterBadgeLabel, emptyFilterValue, visibleFilterOptions, constants), the messages module with t(key, params), and FilterConfig/SortOption/CrudConfig additions; raise the library header to version 2 in every file
  - Purpose: list search, filters, sorting and paging (requirements 2.3, 3.4, 7.2, 7.4)
  - _Leverage: presstotask utils/listFilters.ts (port, no toggle/remote)_
  - _Requirements: 2.3, 3.4, 7.2, 7.4_
  - _Prompt: Implement the task for spec frontend-filters, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Frontend Developer (TypeScript) | Task: Pure filter helpers (isFilterActive, filterBadgeLabel, emptyFilterValue, visibleFilterOptions, constants), the messages module with t(key, params), and FilterConfig/SortOption/CrudConfig additions; raise the library header to version 2 in every file | Restrictions: No Vue imports in filters.ts and messages.ts; no new dependency. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: Typechecks; helpers behave as specified when run under node type stripping_

- [x] 4. Library: useListQuery.ts, useCrudList.ts and extended useCrudResource.ts
  - File: src/django_octave/templates/frontend_lib/useListQuery.ts, useCrudList.ts, useCrudResource.ts
  - URL state with validation, apiParams, activeCount, update and clear; paged loading with request guard, loadMore, plain-array fallback; list(params) returning items/count/next and options() following next with page_size=100
  - Purpose: list search, filters, sorting and paging (requirements 5.1-5.4, 6.3-6.5)
  - _Leverage: presstotask composables/useProjectFilters.ts, useQueryFilters.ts_
  - _Requirements: 5.1-5.4, 6.3-6.5_
  - _Prompt: Implement the task for spec frontend-filters, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Frontend Developer (Vue 3, TypeScript) | Task: URL state with validation, apiParams, activeCount, update and clear; paged loading with request guard, loadMore, plain-array fallback; list(params) returning items/count/next and options() following next with page_size=100 | Restrictions: Use router.replace; keep unrelated query keys; drop invalid values; ignore stale responses. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: State round-trips through the URL, stale responses are ignored, old array APIs work_

- [x] 5. Library: toolbar, search, filter button, filter panel, active filters, sort button
  - File: src/django_octave/templates/frontend_lib/CrudToolbar.vue, CrudSearchInput.vue, CrudFilterButton.vue, CrudFilterPanel.vue, CrudActiveFilters.vue, CrudSortButton.vue
  - Port the presstotask components to plain Vue with explicit imports and messages.ts: popover at lg and up, UDrawer below, two-step panel with command palette, badges with edit/remove/clear, sort dropdown with checked option, 300 ms search debounce
  - Purpose: list search, filters, sorting and paging (requirements 1.3, 1.5, 2.1-2.4, 3.1-3.3)
  - _Leverage: presstotask frontend/src/components/list/*_
  - _Requirements: 1.3, 1.5, 2.1-2.4, 3.1-3.3_
  - _Prompt: Implement the task for spec frontend-filters, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Frontend Developer (Vue 3, Nuxt UI 4) | Task: Port the presstotask components to plain Vue with explicit imports and messages.ts: popover at lg and up, UDrawer below, two-step panel with command palette, badges with edit/remove/clear, sort dropdown with checked option, 300 ms search debounce | Restrictions: Render values as text; every control gets an accessible name; no horizontal scroll at phone width. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: Components typecheck and build; controls absent when the config has none_

- [x] 6. Library: CrudList composition and slots
  - File: src/django_octave/templates/frontend_lib/CrudList.vue
  - Compose header, toolbar, badges, list, 'x of y shown' and Load more using useListQuery/useCrudList; floating New button below lg; empty vs no-matches states; keep slots row/primary/secondary/actions/empty and add toolbar/active-filters/footer; keep error visible with toolbar
  - Purpose: list search, filters, sorting and paging (requirements 1.1, 1.2, 1.4, 6.4, 7.1, 7.3)
  - _Leverage: frontend_lib/CrudList.vue (current)_
  - _Requirements: 1.1, 1.2, 1.4, 6.4, 7.1, 7.3_
  - _Prompt: Implement the task for spec frontend-filters, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Frontend Developer (Vue 3) | Task: Compose header, toolbar, badges, list, 'x of y shown' and Load more using useListQuery/useCrudList; floating New button below lg; empty vs no-matches states; keep slots row/primary/secondary/actions/empty and add toolbar/active-filters/footer; keep error visible with toolbar | Restrictions: Do not break existing slot names or events (open, create). Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: A list page shows all parts and the existing slots still work_

- [x] 7. Config template, wiring and library upgrade warning
  - File: src/django_octave/templates/frontend_crud/models/config.ts.j2, frontend_gen/crud_pages.py, crud_lib.py, crud_setup.py
  - Render filters, search and sorts into the model config; pass the filters and warnings through; make the library-version warning say that a config with filters needs library version 2
  - Purpose: list search, filters, sorting and paging (requirements 4.1-4.4, 7.4)
  - _Leverage: frontend_gen/crud_lib.py_
  - _Requirements: 4.1-4.4, 7.4_
  - _Prompt: Implement the task for spec frontend-filters, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python Developer | Task: Render filters, search and sorts into the model config; pass the filters and warnings through; make the library-version warning say that a config with filters needs library version 2 | Restrictions: Keep --force semantics and route names. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: Generated config validates against the library types; an older library gets the warning_

- [x] 8. Python tests and TypeScript helper tests
  - File: tests/frontend_gen/, tests/api_parts/, tests/project/, tests/frontend_gen/test_lib_filters_js.py
  - Unit tests per the design: discovery, filter derivation, config rendering, viewset dict form, pagination in new projects and not in old, library files and version header; node type-stripping tests for filters.ts and messages.ts (skip when Node is older than 22.6)
  - Purpose: list search, filters, sorting and paging (requirements 4.1-4.5, 6.1, 6.2, 6.6, 2.3, 3.4)
  - _Leverage: existing tests in the same folders_
  - _Requirements: 4.1-4.5, 6.1, 6.2, 6.6, 2.3, 3.4_
  - _Prompt: Implement the task for spec frontend-filters, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python Test Engineer | Task: Unit tests per the design: discovery, filter derivation, config rendering, viewset dict form, pagination in new projects and not in old, library files and version header; node type-stripping tests for filters.ts and messages.ts (skip when Node is older than 22.6) | Restrictions: No network in unit tests; update snapshots deliberately. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: uv run pytest and ruff pass_

- [x] 9. End-to-end: API behaviour and frontend build
  - File: tests/e2e/test_list_api.py, tests/e2e/test_frontend_build.py (OCTAVE_E2E=1)
  - Generate a project with an FK and a boolean, create 60 rows and check count, page size, page_size=100, field__in, search and ordering over HTTP; extend the build test with a filtered FK, a boolean and sorts; record in the verification notes that the browser layout was not checked
  - Purpose: list search, filters, sorting and paging (requirements 6.1-6.3, 1.1)
  - _Leverage: tests/e2e/test_frontend_build.py_
  - _Requirements: 6.1-6.3, 1.1_
  - _Prompt: Implement the task for spec frontend-filters, first run spec-workflow-guide to get the workflow guide then implement the task: Role: QA Engineer | Task: Generate a project with an FK and a boolean, create 60 rows and check count, page size, page_size=100, field__in, search and ordering over HTTP; extend the build test with a filtered FK, a boolean and sorts; record in the verification notes that the browser layout was not checked | Restrictions: Skipped unless OCTAVE_E2E=1; do not claim a browser check that was not done. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: Both tests pass_

- [x] 10. Docs and roadmap
  - File: docs/commands/add-frontend-crud.md, docs/commands/add-viewset.md, docs/concepts, docs/roadmap.md
  - Document the list layout, where filters come from, the URL query, pagination, the upgrade note for old projects, and how to edit filters in the model config; mark roadmap items 12 and 16 (filters) done
  - Purpose: list search, filters, sorting and paging (requirements 7.1, 4.4, 6.5, 6.6)
  - _Leverage: docs/commands/add-frontend-crud.md_
  - _Requirements: 7.1, 4.4, 6.5, 6.6_
  - _Prompt: Implement the task for spec frontend-filters, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Technical Writer | Task: Document the list layout, where filters come from, the URL query, pagination, the upgrade note for old projects, and how to edit filters in the model config; mark roadmap items 12 and 16 (filters) done | Restrictions: Describe only verified behaviour; state that the browser layout is not verified. Set the task to in progress in tasks.md first, log it with log-implementation (with artifacts and statistics) when done, then mark it [x] | Success: mkdocs strict build passes and the roadmap is current_

