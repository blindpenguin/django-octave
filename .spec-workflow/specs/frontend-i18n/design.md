# Design Document

## Overview

Translation is built into the generated frontend with `vue-i18n`. A generated frontend has `src/locales/<code>.json` for each chosen language and a `src/i18n.ts`; every text of the pages, layouts and library components is a key lookup. Model and field labels are keys in the same files (`models.<route>.…`), and the model configs hold no English. A generated `scripts/i18n.py` converts the locale files to and from gettext `.po` files for translators. New projects also get Django's locale middleware so API validation errors follow the chosen language.

## Steering Document Alignment

### Technical Standards (tech.md)
Generation stays template-based and all-or-nothing (the action layer's dry-run copy, `rollback_on_error`). One new npm dependency, `vue-i18n` (the author uses 11.x in presstotask). The generated script is Python standard library only, formatted for the oldest Python a project may pin (no 3.14-only syntax; the grammar test from `dev-start` is reused).

### Project Structure (structure.md)
Generator code in `frontend_gen/locales.py` (new). Templates under `templates/frontend/` (i18n, locales, script) and `templates/frontend_lib/` (library, version 3). Settings under `templates/project/config/settings/`.

## Code Reuse Analysis

### Existing Components to Leverage
- **`render_frontend` / `setup_frontend`**: render the SPA tree; extended with the locale list and the locale files.
- **`crud_pages.render_crud_pages` and `crud_setup`**: write each model's config; extended to merge its entry into the locale files.
- **`crud_wire.build_nav_body`**: writes the sidebar entries; extended to emit a key.
- **`naming.humanize_field_label` and `pluralize`**: still produce the English texts, now written into the locale files instead of the config.
- **`frontend-filters` library**: `messages.ts` becomes a thin wrapper over `vue-i18n`; `filters.ts` stays pure.
- **`dev.py` pattern** (a plain, stdlib-only script copied into the project) for `scripts/i18n.py`.

### Integration Points
- **`@nuxt/ui/locale`**: exports one locale object per language (checked in the installed package: `de`, `en`, `pt_br`, `zh_cn`, …) and `UApp` takes it as its `locale` prop.
- **Django `LocaleMiddleware`** and `LANGUAGES` for API messages.

## Architecture

```mermaid
graph TD
    CLI[--locale en,de] --> PL[locales.parse_locales]
    PL --> RF[render_frontend: i18n.ts, locales/*.json, i18n.py]
    PL --> ST[settings: LANGUAGES, LocaleMiddleware]
    CRUD[add-frontend-crud] --> ME[locales.model_entry]
    ME --> MG[locales.merge_into_files]
    MG --> JS[src/locales/*.json]
    JS --> I18N[src/i18n.ts: createI18n]
    I18N --> T[lib/messages.ts t]
    T --> C[pages, layouts, lib components]
    I18N --> UI[UApp locale]
    JS <--> PO[scripts/i18n.py: .po]
```

### Modular Design Principles
- **Single File Responsibility**: `locales.py` reads, validates, merges and writes locale files and builds model entries; nothing else touches them.
- **Component Isolation**: components call `t(key, params)` only; none imports a JSON file.
- **Utility Modularity**: `i18n.py` is independent of the generator and of the frontend code.

## Components and Interfaces

### Generator: `frontend_gen/locales.py`
- `parse_locales(text: str | None) -> list[str]`: splits on commas, trims, checks each against `^[a-z]{2,3}(-[A-Za-z]{2,4})?$`, de-duplicates, defaults to `["en"]`; an invalid code raises `LocaleError` naming it.
- `base_texts(code) -> dict`: the packaged texts (`templates/frontend/src/locales/en.json`, `de.json`); any other code gets a copy of the English ones.
- `model_entry(spec, code) -> dict`: `{"name", "plural", "fields": {...}}` for one model. English comes from `humanize_field_label` and `pluralize`; German from a small table of standard words (ID, Created At, Updated At, Title, Name, Description, …); any other word stays English, which the docs call out.
- `merge_into_files(frontend_dir, entries_by_code, *, overwrite: bool)`: reads every locale file first (invalid JSON raises `LocaleError` with the file name), then writes the merged result. Existing keys win unless `overwrite` (set by `--force` for that model's entry); key order is kept, new keys are appended; files are written with 2-space indent, `ensure_ascii=False` and a trailing newline.
- `existing_locales(frontend_dir) -> list[str]` (from `src/locales/*.json`) and `fallback_locale(frontend_dir)` (read from `i18n.ts`) so `add-frontend-crud` needs no marker entry.
- `add-frontend --force` wipes `frontend/`: the locale files are read before the wipe and merged back afterwards (existing values win), so translations survive a refresh.

### Locale file layout
```json
{
  "common": { "yes": "Yes", "no": "No", "save": "Save", "cancel": "Cancel", "loading": "Loading…", "edit": "Edit", "delete": "Delete" },
  "auth": { "signIn": "Sign in", "createAccount": "Create account", "email": "Email", "password": "Password", "logOut": "Log out", "...": "..." },
  "nav": { "home": "Home", "welcome": "Welcome", "language": "Language" },
  "list": { "filter": "Filter", "sortBy": "Sort: {name}", "sortAsc": "{field} (A to Z)", "sortDesc": "{field} (Z to A)", "shown": "{shown} of {total} shown", "...": "..." },
  "crud": { "new": "New {name}", "edit": "Edit {name}", "detail": "{name} detail", "deleteConfirm": "Delete this {name}? This cannot be undone.", "...": "..." },
  "models": { "notes": { "name": "Note", "plural": "Notes", "fields": { "title": "Title", "created_at": "Created At" } } }
}
```
Filters and sorts reuse the field labels (`models.<route>.fields.<field>`) and the shared `list.sortAsc/sortDesc` texts, so a label is translated in one place. The approved requirement 3.1 lists filter and sort labels as separate entries; this design keeps one entry per field instead and says so in the docs. The `.po` and merge rules are unaffected.

### Frontend: `src/i18n.ts` (template)
`createI18n({ legacy: false, locale: initialLocale(), fallbackLocale: '<first code>', messages: { en, de } })` with one import per chosen language. `initialLocale()` takes the stored choice, then the browser language, then the fallback; `setLocale(code)` switches, stores the choice, sets `<html lang>`. `localeOptions` lists `{ code, name }` with `name` from `Intl.DisplayNames`. `uiLocale(code)` picks the Nuxt UI locale object: the export named by the code lower-cased with `-` replaced by `_` (`pt-BR` to `pt_br`), else the base language (`pt`), else `en`.

### Frontend: library (version 3)
- **`messages.ts`**: `t(key, params)` calls `i18n.global.t`; `has(key)`. The English object is gone.
- **`types.ts`**: `CrudConfig` gets `i18n: string` (the base key, `models.notes`) and loses `name` and every `label` (`FieldConfig.label`, `FilterConfig.label`, `SortOption.label`). Fixed filter options carry `labelKey` (`common.yes`).
- **`labels.ts`**: `modelName(config)`, `modelPlural(config)`, `fieldLabel(config, field)`; a missing key falls back to the field's name.
- **`CrudList`, `CrudForm`, `CrudDetail` and the list controls**: every text through `t`; `New`/`Edit`/`Detail` headings use `crud.*` with the model name.
- **`LocaleSwitcher.vue`**: a dropdown with the languages and a globe icon; renders nothing with one language.

### Frontend: pages and layouts
`LoginView`, `RegisterView`, `HomeView`, `AppLayout` and `AuthLayout` use `t`. `AppLayout` and `AuthLayout` show the switcher. `App.vue` becomes `<UApp :locale="uiLocale(locale)">`. `api/client.ts` sends `Accept-Language` with the current language. The sidebar entries written by `crud_wire` become `{ label: 'Recipes', labelKey: 'models.recipes.plural', to: '/recipes' }`: a new `AppLayout` prefers the key, an older one still shows the English `label`.

### `scripts/i18n.py` (template, stdlib only)
- `export`: for each `src/locales/<code>.json` writes `locales-po/<code>.po` (flattened dotted keys; header with `Language`, UTF-8 and `Content-Type`; `#.` comment with the fallback language's text; `msgid` the key; `msgstr` the value; strings escaped).
- `import`: parses `.po` (handles `msgid`/`msgstr` continuation lines, ignores other comments, skips `fuzzy` entries and reports them), updates the JSON files: a non-empty `msgstr` replaces the value, an empty one keeps it, an unknown key is reported. Everything is parsed and validated before any file is written.
- Round trip leaves files unchanged because values (including `{param}` and `|` plurals) are carried verbatim.

### Backend (new projects only)
`NewProjectArgs.locale` (string, default `en`) feeds the settings template: `LANGUAGE_CODE` is the first code, `LANGUAGES` lists all, `django.middleware.locale.LocaleMiddleware` sits after `SessionMiddleware`. `add-frontend` on an existing project does not touch settings.

### Action, CLI, prompts, MCP
`locale: str = "en"` on `AddFrontendArgs` and `NewProjectArgs` (so the schema, CLI parity test and MCP tools pick it up), a `--locale` option with the same default in both commands, and a prompt when a terminal is attached and the frontend is requested.

## Data Models

`LocaleError(OctaveError, ValueError)`; the locale file layout above; the existing config types with the changes listed.

## Error Handling

### Error Scenarios
1. **Invalid language code** (`--locale en,x1`): refused before anything is written, naming the code.
2. **Locale file is not valid JSON**: `LocaleError` with the file name; nothing written.
3. **A key is missing in a language**: `vue-i18n` falls back to the first language, then shows the key.
4. **`.po` file is malformed**: `i18n.py import` reports file and line and writes nothing.
5. **Older library with a new config**: the version warning from `ensure_lib` says that configs with `i18n` need library version 3.

## Testing Strategy

### Unit Testing
- `locales.py`: parsing and rejection of codes, defaults, merge keeps existing values and order, `overwrite`, invalid JSON, placeholders for other codes, `en.json` and `de.json` have the same keys, every key the templates use exists in `en.json`.
- Templates: a test scans the generated `.vue` files (pages, layouts, library) and fails on a literal English text node or a literal text in `label`, `title`, `placeholder` or `aria-label` attributes; no `v-html`.
- `i18n.py`: loaded as a module; round trip, escapes, multi-line strings, empty `msgstr`, unknown keys, fuzzy entries, malformed files.
- CLI parity and schema for `locale`; settings render with `LANGUAGES` and the middleware.

### Integration Testing
`add-frontend --locale en,de` writes both files and the script; `add-frontend-crud` for two models merges both entries and keeps a hand-edited value; `--force` of `add-frontend` keeps translations; dry run lists the locale files.

### End-to-End Testing
Under `OCTAVE_E2E=1`: `pnpm build` of a project generated with `--locale en,de,fr` and two models; export then import round trip on that project; API check that a POST with `Accept-Language: de` returns the German "required field" message. The language switcher and the visible translations are a manual browser check, not automated.
