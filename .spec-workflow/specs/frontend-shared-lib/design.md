# Design Document

## Overview

Move the logic that today is copied into every generated CRUD page into a small library, `frontend/src/lib/`, written once per project. Each model gets a typed configuration file (`src/models/<plural>.ts`) and four thin page files that pass the configuration to library components. The pages stay ordinary Vue files the developer owns; the library components take slots so a single field, column or action can be replaced.

This spec changes structure and input sizing only. It leaves the extension points that the follow-on specs need (filter definitions in the config, a `CrudForm` that works in a page or a dialog, label keys that a translation layer can replace) but implements none of them.

## Steering Document Alignment

### Technical Standards (tech.md)
Generation stays template-based (Jinja2, `StrictUndefined`) and all-or-nothing, with the action layer's dry-run on a temporary copy. The frontend keeps its stack (Vue 3, Vue Router, Nuxt UI 4, TypeScript); no npm dependency is added.

### Project Structure (structure.md)
Generator code stays in `src/django_octave/frontend_gen/`; templates go in `src/django_octave/templates/frontend_crud/` (per-model) and a new `templates/frontend_lib/` (shared). Tests mirror the package under `tests/`.

## Code Reuse Analysis

### Existing Components to Leverage
- **`crud_pages.render_crud_pages` and `ensure_crud_composable`**: the "write the shared file once, refuse existing pages without `--force`" behaviour is kept and generalised to a set of library files.
- **`crud_fields.enrich_resource`**: already computes field kinds, FK targets and the label field; its output feeds the configuration file unchanged.
- **`crud_wire`**: router and navigation wiring is untouched. Route names (`<plural>-list|detail|create|edit`) stay.
- **`api/client.ts` (`apiJson`, `ApiError`)**: the library calls the API only through it.

### Integration Points
- **`.octave.toml`**: unchanged. The library's version is read from a header comment in the files themselves.
- **Router and layout**: no change; pages keep their paths and names.

## Architecture

Library components are generic over a `CrudConfig`; they know nothing about a particular model.

```mermaid
graph TD
    Page[pages/notes/ListView.vue] --> Cfg[models/notes.ts: CrudConfig]
    Page --> CL[lib/CrudList.vue]
    CL --> RES[lib/useCrudResource.ts]
    CL --> LBL[lib/labels.ts]
    FormPage[pages/notes/CreateView.vue, EditView.vue] --> CF[lib/CrudForm.vue]
    CF --> RES
    DetailPage[pages/notes/DetailView.vue] --> CD[lib/CrudDetail.vue]
    CD --> RES
    RES --> API[api/client.ts]
```

### Modular Design Principles
- **Single File Responsibility**: `types.ts` (contracts), `useCrudResource.ts` (HTTP), `labels.ts` (display text), one component per view.
- **Component Isolation**: a component receives `config` and optional `id`, and emits `saved`, `deleted` and `error`. It never imports a router route by name; the page passes callbacks.
- **Utility Modularity**: `labels.ts` has no Vue import so it can be unit tested and reused.

## Components and Interfaces

### `lib/types.ts`
- **Purpose:** the contracts.
- **Interfaces:**
  ```ts
  export type FieldKind = 'string' | 'text' | 'number' | 'decimal' | 'boolean'
    | 'date' | 'datetime' | 'email' | 'slug' | 'fk' | 'readonly'
  export interface FieldConfig {
    name: string
    kind: FieldKind
    label: string            // English default; the i18n spec swaps the source
    required: boolean
    relation?: { collection: string; labelField: string }  // kind === 'fk'
  }
  export interface CrudConfig {
    name: string             // 'Note'
    route: string            // 'notes' (route names are `${route}-list` ...)
    collection: string       // '/api/notes/'
    fields: FieldConfig[]
    list: { primary: string; secondary: string[] }
  }
  ```
- **Dependencies:** none.

### `lib/useCrudResource.ts`
- **Purpose:** list, retrieve, create, update, remove, and `options(relation)` for FK selects.
- **Interfaces:** `useCrudResource(collection)`; `unwrapList`; `CrudRecord`.
- **Dependencies:** `api/client.ts`.
- **Reuses:** the current `composables/useCrudResource.ts`, moved and extended with `options`.

### `lib/labels.ts`
- **Purpose:** the display text that `ListView` computes today.
- **Interfaces:** `recordLabel(row, config)` (API `label`, else the primary field, else `#id`), `secondaryText(row, config)`, `fieldLabel(field)`.
- **Dependencies:** `types.ts`.

### `lib/CrudList.vue`
- **Purpose:** the vertical-row list with loading, empty and error states and the New button.
- **Interfaces:** prop `config`; emits `open(id)`; slots `row` (whole row), `primary`, `secondary`, `actions`, `empty`.
- **Dependencies:** `useCrudResource`, `labels`, Nuxt UI.

### `lib/CrudForm.vue`
- **Purpose:** one form for create and edit. Renders every writable field with the control for its kind, loads FK options, maps `ApiError.fields` to the matching field, shows the general error above.
- **Interfaces:** props `config`, `id?` (edit when set), `initial?`; emits `saved(record)`, `cancel`; slots `field-<name>` (replace one field), `actions`.
- **Dependencies:** `useCrudResource`, `ApiError`, Nuxt UI `UForm`/`UFormField`.
- **Sizing:** every control gets `class="w-full"` and the form uses one grid column (`grid-cols-1`); the same classes apply for every kind, so no input is sized differently from another.

### `lib/CrudDetail.vue`
- **Purpose:** the definition list, with Edit and Delete (confirmation dialog) as today.
- **Interfaces:** props `config`, `id`; emits `deleted`; slots `field-<name>`, `actions`.

### Generated per model
- `src/models/<plural>.ts`: exports `config: CrudConfig`. Fields, labels and list columns live here.
- `src/pages/<plural>/{List,Detail,Create,Edit}View.vue`: about 15 to 25 lines each; import the config and one library component, and pass callbacks that navigate with the existing route names.

### Generator (`frontend_gen`)
- `crud_lib.py` (new): `ensure_lib(frontend_dir)` writes `src/lib/*` from `templates/frontend_lib/`. Files carry the header `// django-octave:lib <n>`. If `src/lib/` exists, nothing is overwritten; if the packaged `<n>` is higher, a warning names the difference (requirement 1.3).
- `crud_pages.py`: renders `models/<plural>.ts` and the four pages from smaller templates; the label and form logic is removed from them.
- `ensure_crud_composable` is removed; a project that already has `composables/useCrudResource.ts` keeps it (older pages still import it).

## Data Models

`CrudConfig` / `FieldConfig` above is the only new structure. It is built from the existing `ResourceSpec` and `CrudField`; `humanize_field_label` still provides the default English label.

## Error Handling

### Error Scenarios
1. **`src/lib/` exists with an older version**
   - **Handling:** leave it alone; return a warning naming both versions and the file to compare.
   - **User Impact:** a message in the command output; nothing breaks.
2. **A page of the model already exists** (as today)
   - **Handling:** `FileExistsError` without `--force`; with `--force`, the pages and the model config are rewritten, the library never is.
   - **User Impact:** the same message as now.
3. **API error on save**
   - **Handling:** `CrudForm` shows `ApiError.message` above the form and each entry of `ApiError.fields` under its field.
   - **User Impact:** unchanged from today.

## Testing Strategy

### Unit Testing
- `crud_lib`: writes every library file, skips an existing library, warns on an older header, is idempotent.
- `crud_pages`: the model config lists every field with its kind and FK relation; the pages contain no `primaryLabel`, `unwrapList` or `apiJson` (requirement 1.5).
- Snapshot tests for the generated config and one page of each kind, replacing the current page snapshots.

### Integration Testing
- `add-frontend-crud` dry run lists `src/lib/*`, `src/models/*` and the pages, and writes nothing.
- A project that has the old pages and composable still passes `add-frontend-crud` for a second model.

### End-to-End Testing
- Under `OCTAVE_E2E=1`: generate a project with a model that has a text, a boolean, a decimal and an FK field, run `pnpm install`, `vue-tsc -b` and `vite build`. Rendering in a browser is checked by hand and recorded in the verification notes, since there is no browser test setup.
