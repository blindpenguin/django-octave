# Requirements Document

## Introduction

The generated Vue frontend writes every CRUD page in full, once per model. `ListView`, `CreateView`, `EditView` and `DetailView` each carry their own label logic (`primaryLabel`, `secondaryText`), form layout, error handling and foreign-key loading. Each wish below therefore has to be implemented in several templates, and a fix reaches an existing project only by regenerating it:

- the form inputs are sized inconsistently;
- forms should sometimes open in a modal instead of a page;
- the lists need search, filters and ordering;
- the UI needs translation from the first day.

This spec is the foundation for those four: a small shared library (`src/lib/`) that every generated project gets once, and per-model pages that shrink to a configuration plus a thin, editable page. It changes structure and consistent sizing only. Filters, modals and translation are separate specs that build on it (`frontend-filters`, `frontend-modal-forms`, `frontend-i18n`).

## Alignment with Product Vision

django-octave generates an opinionated, working project so developers start from conventions instead of boilerplate. A shared library keeps the generated code short and the same in every project, so a developer, or an agent with a limited context, reads one component instead of a copy per model. The generated pages must stay ordinary Vue files the developer owns.

## Requirements

### Requirement 1: One shared library per project

**User Story:** As a developer, I want the reusable frontend parts in one place, so that a fix or improvement is made once instead of in every model's pages.

#### Acceptance Criteria

1. WHEN `add-frontend` or `new --frontend` generates the frontend THEN the system SHALL write `src/lib/` with the shared components and composables.
2. WHEN `add-frontend-crud` runs on a project that has no `src/lib/` THEN the system SHALL write it first, so older projects can adopt it.
3. WHEN `add-frontend-crud` runs on a project that already has `src/lib/` THEN the system SHALL NOT overwrite it, and SHALL tell the user when the packaged version differs.
4. The shared library SHALL contain at least a list component, a form component, a resource composable and a label helper.
5. No generated per-model file SHALL contain label, error-mapping or foreign-key-loading logic that also exists in `src/lib/`.

### Requirement 2: Per-model configuration

**User Story:** As a developer, I want each model described by a short configuration, so that I can see and change what a model's pages show without reading template code.

#### Acceptance Criteria

1. WHEN `add-frontend-crud` generates pages for a model THEN the system SHALL write one configuration file per model (fields, their kinds, labels, list columns, foreign-key targets).
2. The configuration SHALL be plain, typed TypeScript that the library components consume.
3. WHEN a model changes and `add-frontend-crud --force` runs THEN the system SHALL regenerate the configuration and the pages as it does today (`--force` semantics unchanged).

### Requirement 3: Pages stay customizable

**User Story:** As a developer, I want to change any generated page freely, so that the shared library never limits how my screens look.

#### Acceptance Criteria

1. The system SHALL still generate one page file per CRUD view, written in plain Vue single-file-component syntax that renders the library components and can be edited.
2. The library components SHALL accept slots for the cell content, form fields and actions, so one field or column can be replaced without replacing the whole component.
3. WHERE a developer replaces a page with a hand-written one THEN the router and the other pages SHALL keep working, because the pages depend only on the library's public props and events.
4. The documentation SHALL describe how to override a single field, a single column and a whole page.

### Requirement 4: Consistent form inputs

**User Story:** As a user of the generated app, I want form inputs of a consistent size, so that forms look tidy.

#### Acceptance Criteria

1. WHEN the form component renders fields THEN every input, select, textarea and date field SHALL fill the width of its column and use the same control size.
2. The form component SHALL lay out the fields in a single column on narrow screens and SHALL NOT let any control overflow its container.
3. IF a field has a server-side error THEN the form component SHALL show the message under that field and the general message above the form.
4. WHEN a form's pages and its dialogs (future spec) are built THEN both SHALL use the same form component.

### Requirement 5: Behaviour does not regress

**User Story:** As a developer with existing generated projects, I want the generated pages to keep their current behaviour, so that adopting the library changes structure only.

#### Acceptance Criteria

1. WHEN the new pages run THEN list, detail, create, edit and delete SHALL behave as the current ones (routes, route names, redirects, foreign-key selects, API error display).
2. WHEN `add-frontend-crud --dry-run` runs THEN the system SHALL list every file it would write, including `src/lib/`.
3. The generated frontend SHALL pass `vue-tsc -b` and `vite build`.
4. WHEN the same options are given twice THEN the second run SHALL change nothing.

## Non-Functional Requirements

### Code Architecture and Modularity
- **Single Responsibility Principle**: one library file per concern (list, form, resource, labels); no file mixes them.
- **Modular Design**: the library depends on Vue, Vue Router and Nuxt UI only, never on a particular model.
- **Dependency Management**: no new npm dependency in this spec.
- **Clear Interfaces**: the props, events and slots of each library component are typed and documented in the generated code.

### Performance
- The library SHALL add no runtime dependency beyond those already in `package.json`; the production build size SHALL NOT grow by more than the library's own code.

### Security
- Components SHALL render values as text (no `v-html`), and the library SHALL NOT store tokens or call the API except through `api/client.ts`.

### Reliability
- Generation SHALL be all-or-nothing, like the other generators, and SHALL refuse a project whose `.octave.toml` is from a newer django-octave.

### Usability
- A developer SHALL be able to find where a field's label, input and column are defined by reading the model's configuration file.
