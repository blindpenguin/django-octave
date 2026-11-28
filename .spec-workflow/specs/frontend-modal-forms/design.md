# Design Document

## Overview

A model's form can open in a dialog instead of a page. The generator decides this per model (`--form-mode page|modal`), writes the decision into the model config as `formMode`, and generates different page files for it. The dialog itself is one library component, `CrudFormModal`, which wraps the existing `CrudForm`, so the page and the dialog share every field, message and text.

The decision lives in the generator and the config; library components never read the CLI option.

## Steering Document Alignment

### Technical Standards (tech.md)
Template-based generation, all-or-nothing writes (the action layer's dry-run copy and `rollback_on_error`), no new npm dependency (`UModal`, `UDrawer` and `useToast` come with Nuxt UI, `useToast` imported from `@nuxt/ui/composables` so that `vue-tsc` does not depend on the generated `auto-imports.d.ts`).

### Project Structure (structure.md)
Generator in `frontend_gen/`; library templates in `templates/frontend_lib/` (version 4); page templates in `templates/frontend_crud/pages/`; locale texts in `templates/frontend/src/locales/`.

## Code Reuse Analysis

### Existing Components to Leverage
- **`CrudForm`** (create or edit, field errors, slots): the dialog content, unchanged apart from a `saving` event.
- **`CrudFilterButton`**: its matchMedia choice between a popover (lg and up) and a drawer is the pattern for dialog versus bottom sheet.
- **`CrudList` / `useCrudList.reload` and `CrudDetail`**: gain an exposed `reload`.
- **`render_crud_pages`, `generate_crud`, `generate_crud_all`, `wire_crud`**: carry the mode and wire only the routes of pages that exist.
- **Locale merge** (`frontend-i18n`): the new texts are added to `en.json` and `de.json`; the key-parity tests cover them.

### Integration Points
- **Router markers**: `build_routes_body` decides per model which routes to write.
- **Action layer**: `form_mode` is one more string argument, so the schema, the CLI parity test and the MCP tools pick it up.

## Architecture

```mermaid
graph TD
    OPT[--form-mode] --> GEN[generate_crud / generate_crud_all]
    GEN --> CFG[models/notes.ts: formMode]
    GEN --> PG[pages: ListView, DetailView, + CreateView, EditView in page mode]
    GEN --> RT[wire_crud: routes of existing pages]
    LV[ListView modal] --> CL[CrudList]
    LV --> FM[CrudFormModal]
    DV[DetailView modal] --> CD[CrudDetail]
    DV --> FM
    FM --> CF[CrudForm]
    FM --> TOAST[useToast]
```

### Modular Design Principles
- **Single File Responsibility**: `CrudFormModal` presents (dialog or sheet, title, close rules, toast); `CrudForm` holds the form logic.
- **Component Isolation**: the modal knows `config` and `id` only; the page decides when it opens and what to refresh.
- **Utility Modularity**: validation of the mode is one small function in the generator.

## Components and Interfaces

### `lib/CrudFormModal.vue` (new)
- **Props / model:** `open` (`v-model:open`), `config`, `id?` (edit when set).
- **Events:** `saved(record)`.
- **Behaviour:** below 1024px it renders `UDrawer`, otherwise `UModal`, both bound to `open`. The form is rendered only while `open` is true, so a new record always starts empty and a closed dialog costs nothing. The title is `crud.new` or `crud.edit` with the model name. On `saved` it closes, shows a toast (`crud.saved`) and re-emits. `dismissible` is `false` while `CrudForm` reports `saving`, so an outside click cannot close a running save. Cancel and the close button close it.
- **Slots:** `field-<name>` and `actions` are passed to `CrudForm`.

### `lib/CrudForm.vue` (small change)
Emits `saving(boolean)` when a save starts and ends.

### `lib/CrudList.vue`, `lib/CrudDetail.vue`
`defineExpose({ reload })`. `CrudDetail` moves its load into a function that `onMounted` and `reload` both call.

### `lib/types.ts`
`CrudConfig.formMode?: 'page' | 'modal'`; absent means `page`.

### Generated pages (one template each, `form_mode` decides)
- **`ListView.vue`**
  - page: as today (navigates to `-create`).
  - modal: holds `const creating = ref(false)` and a `CrudList` ref; `@create` sets `creating`; `<CrudFormModal v-model:open="creating" :config="config" @saved="list?.reload()" />`.
- **`DetailView.vue`**
  - page: as today (navigates to `-edit`).
  - modal: `editing` ref; `@edit` sets it; `<CrudFormModal v-model:open="editing" :config :id @saved="detail?.reload()" />`.
- **`CreateView.vue`, `EditView.vue`:** generated only in page mode.

### Generator
- `crud_types.ResourceSpec` gains `form_mode: str = "page"`; `config.ts.j2` renders `formMode: '<mode>'`.
- `crud_pages.parse_form_mode(text) -> str` returns `page` or `modal` and raises `CrudSetupError` naming the allowed values; called before anything is written.
- `render_crud_pages` selects the page templates by mode. With `force`, when the mode is `modal` it deletes that model's `CreateView.vue` and `EditView.vue` if present and reports them as removed; when the mode is `page` it writes them.
- `crud_wire.build_routes_body(specs, frontend_dir=None)` writes the `-create` and `-edit` routes only when `frontend_dir` is given and the files exist (without `frontend_dir`, all four as before). `wire_crud` passes the directory, so routes follow what is on disk.
- `generate_crud`, `generate_crud_all` and the three actions take `form_mode` (default `page`).
- `crud_lib` raises the packaged version to 4; the existing warning covers older libraries. A modal model on an older library is warned about by name.

### Locale texts (`en.json`, `de.json`)
New key `crud.saved` ("Saved" / "Gespeichert"). The dialog titles reuse `crud.new` and `crud.edit`.

## Data Models

`formMode` in the model config; `form_mode` on `ResourceSpec` and in the three argument classes. No other data.

## Error Handling

### Error Scenarios
1. **Invalid `--form-mode`:** refused before any write, naming `page` and `modal`.
2. **Server rejects the form:** the dialog stays open and shows what `CrudForm` shows.
3. **Network error on save:** `CrudForm`'s general error appears above the form; the typed values stay.
4. **Mode switched with `--force`:** the pages of the other mode are removed or created; the command lists the removals.
5. **Older library:** warning, nothing overwritten.

## Testing Strategy

### Unit Testing
- `parse_form_mode` accepts both values and refuses others.
- Page mode output equals today's (the existing page tests stay as they are); modal mode writes no `CreateView.vue` or `EditView.vue`, uses `CrudFormModal` in list and detail pages, sets `formMode: 'modal'`.
- `build_routes_body` follows the files on disk; switching mode with `--force` removes or creates files and routes, and the other models are untouched.
- Library: the new files exist with version 4; `crud.saved` exists in both languages (parity test); the no-literal-English template scan covers the new component.
- Action, CLI parity, schema and help snapshots for `form_mode`.

### Integration Testing
`add-frontend-crud --form-mode modal` for one model and the default for another in one project: files, routes, config; `--dry-run` lists creations and removals; `new --crud --form-mode modal` applies it to all.

### End-to-End Testing
`OCTAVE_E2E=1`: `pnpm build` (vue-tsc and Vite) of a project with a page model and a modal model. The dialog in a browser (focus, bottom sheet, toast, close rules) is a manual check that is **not** automated and is stated as unchecked in the docs.
