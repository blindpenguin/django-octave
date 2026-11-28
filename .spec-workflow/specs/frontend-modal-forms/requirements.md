# Requirements Document

## Introduction

The generated CRUD pages always create and edit in a page of their own: `New` leaves the list for `/<plural>/new`, `Edit` leaves the detail page for `/<plural>/:id/edit`. For small models (a category, a tag, a status) a dialog over the list is quicker and keeps the user where they were.

This spec lets the developer choose, **per model**, whether its form opens in a page (as today) or in a dialog (`--form-mode page|modal`). The form itself is the shared `CrudForm` from `frontend-shared-lib`, so the page and the dialog show exactly the same fields, validation messages and texts.

## Alignment with Product Vision

django-octave generates a project that is usable from the first minute and whose generated code stays small and editable. A dialog variant that reuses the same form component adds a layout choice without duplicating form logic, and it keeps the generated model pages short.

## Requirements

### Requirement 1: Choosing the form mode

**User Story:** As a developer, I want to choose per model whether its form is a page or a dialog, so that small models are quick to edit and big ones keep a full page.

#### Acceptance Criteria

1. WHEN `add-frontend-crud` runs THEN the system SHALL accept `--form-mode page` or `--form-mode modal` and SHALL default to `page`, which generates exactly what it generates today.
2. WHEN `add-frontend --crud` or `new --crud` runs THEN the system SHALL accept the same option and apply it to every model it generates.
3. The option SHALL be available in the CLI, the action layer and the MCP tools (`add_frontend_crud`, `add_frontend`, `new_project`), with the same default.
4. IF the value is neither `page` nor `modal` THEN the system SHALL refuse it before writing anything and name the allowed values.
5. The chosen mode SHALL be recorded in the model's generated config (`src/models/<plural>.ts`, as `formMode`), so it is visible and editable there.

### Requirement 2: The dialog

**User Story:** As a user, I want to create and edit in a dialog over the list or the record, so that I do not lose my place.

#### Acceptance Criteria

1. WHERE a model uses `modal` THEN pressing New (the header button or the floating button) SHALL open a dialog with the form; the list SHALL stay behind it and keep its search, filters, sort and loaded pages.
2. WHERE a model uses `modal` THEN pressing Edit on the detail page SHALL open the same dialog with the record loaded.
3. WHEN the user saves successfully THEN the dialog SHALL close, a short confirmation SHALL be shown, and the list (or the detail record) SHALL show the saved data without a full reload.
4. WHEN the server rejects the form THEN the dialog SHALL stay open and show the messages under the fields and above the form, exactly as the page does.
5. WHEN the user presses Cancel, Escape, or the close button THEN the dialog SHALL close without saving; WHILE a save is running THEN the system SHALL NOT let an outside click close it.
6. WHEN the screen is at least 1024px wide THEN the form SHALL open as a centered dialog; WHEN it is narrower THEN as a bottom sheet, like the filter panel.
7. The dialog SHALL have a title ("New Note", "Edit Note") from the locale files, and its focus SHALL move into the dialog and return to the button that opened it.

### Requirement 3: What is and is not generated

**User Story:** As a developer, I want the project to hold only the files that mode needs, so that nothing dead is left behind.

#### Acceptance Criteria

1. WHERE a model uses `modal` THEN the system SHALL generate the list page and the detail page and SHALL NOT generate `CreateView.vue` or `EditView.vue`, and SHALL NOT register the `-create` and `-edit` routes.
2. WHERE a model uses `page` THEN the system SHALL generate and register all four pages and routes as today.
3. WHEN `add-frontend-crud --force` changes a model from `page` to `modal` THEN the system SHALL remove that model's generated `CreateView.vue` and `EditView.vue` and their routes; WHEN it changes from `modal` to `page` THEN it SHALL create them.
4. The route names of the models that remain unchanged SHALL stay `<plural>-list` and `<plural>-detail`.
5. WHEN the page templates are generated THEN a model's pages SHALL still be short, plain Vue files that use library components (`CrudList`, `CrudDetail`, `CrudFormModal`) and can be edited or replaced.

### Requirement 4: Shared and customizable

**User Story:** As a developer, I want to reuse the dialog in my own pages, so that I can open a model's form from anywhere.

#### Acceptance Criteria

1. The library SHALL provide one component, `CrudFormModal`, that wraps `CrudForm` for a model's config; it takes `open` (two-way), `config` and an optional `id`, and emits `saved`.
2. `CrudFormModal` SHALL pass the slots of `CrudForm` through (`field-<name>`, `actions`), so one field can be replaced in the dialog as in the page.
3. `CrudList` and `CrudDetail` SHALL expose a `reload` method so a parent can refresh after a save.
4. The library version header SHALL be raised, so projects with an older library get the existing version warning.
5. All texts of the dialog (titles, the saved message) SHALL come from the locale files, with English and German translations bundled.

### Requirement 5: Existing projects and verification

**User Story:** As a maintainer, I want the change to be safe for what exists and checked as far as it can be.

#### Acceptance Criteria

1. WHEN a project has an older `src/lib/` THEN `add-frontend-crud --form-mode modal` SHALL warn that the library must be updated (library version 4) and SHALL NOT overwrite it.
2. WHEN `--dry-run` is used THEN the system SHALL list the files it would create, change or remove.
3. A model config without `formMode` (generated earlier) SHALL behave as `page` in the library.
4. The generated frontend SHALL pass `vue-tsc -b` and `vite build` with a page model and a modal model side by side.
5. The documentation SHALL state that the dialog's appearance and behaviour (focus, bottom sheet, confirmation) have been checked only by build and tests, not in a browser, unless that check has been done.

## Non-Functional Requirements

### Code Architecture and Modularity
- **Single Responsibility Principle**: `CrudFormModal` only wraps and presents; form logic stays in `CrudForm`.
- **Modular Design**: the mode decision lives in the generator and the model config; library components do not read the CLI option.
- **Dependency Management**: no new npm dependency (Nuxt UI provides `UModal`, `UDrawer` and `useToast`).
- **Clear Interfaces**: the props, events and exposed methods are typed.

### Performance
- The dialog loads its form only when opened; a closed dialog costs nothing but its component.

### Security
- Texts are rendered as text; the dialog sends the same requests as the page and nothing more.

### Reliability
- A failed save never closes the dialog or drops what the user typed; opening the dialog again for a new record starts empty.

### Usability
- The dialog is usable by keyboard (Tab order inside, Escape closes, Enter submits) and at phone width without horizontal scrolling.
