# Design Document

## Overview

The list page of the shared library (`CrudList`) grows a toolbar, a filter panel, active-filter badges, sorting, URL-backed state and server-side paging. The pieces are ported from the presstotask frontend (a Nuxt app) to the plain Vue + Vue Router + Nuxt UI setup of generated projects: explicit imports instead of auto-imports, `vue-router` composables, and a `messages.ts` module instead of `vue-i18n`.

The generator derives each model's filters, search and sort options from its viewset (`filterset_fields`, `search_fields`, `ordering_fields`) and writes them into the model config. The backend gets bounded page-number pagination and `__in` filtering on foreign keys.

## Steering Document Alignment

### Technical Standards (tech.md)
Generation stays template-based and all-or-nothing. No new npm dependency. Python generator code is typed and covered by unit tests; the TypeScript helpers that hold logic are plain modules, tested by running them under Node's type stripping.

### Project Structure (structure.md)
Generator: `frontend_gen/` (discovery and config) and `api_parts/viewset_gen.py` (viewset format). Library templates: `templates/frontend_lib/` (version 2). Project template: `templates/project/apps/core/pagination.py.j2` and the settings template.

## Code Reuse Analysis

### Existing Components to Leverage
- **`frontend_gen/crud_discover.py`** reads viewsets from source; extended to read the three lists with `ast`.
- **`frontend_gen/crud_fields.py`** already knows each field's kind and FK relation; filter kinds are derived from it.
- **`inspect/model_fields.py`** (`filterable_names`, `searchable_names`, `default_ordering_names`) already picks the lists the viewset generator writes; unchanged.
- **`frontend_lib/CrudList.vue`, `useCrudResource.ts`, `labels.ts`** from `frontend-shared-lib` are extended, and their slots kept.
- **`crud_lib.ensure_lib`** and its version header handle the library upgrade warning.

### Integration Points
- **DRF filter backends** (`DjangoFilterBackend`, `SearchFilter`, `OrderingFilter`) already enabled in the project settings: `field=v`, `field__in=a,b`, `search=text`, `ordering=-field`.
- **DRF pagination**: `?page=N&page_size=M`, response `{count, next, previous, results}`.

## Architecture

```mermaid
graph TD
    CFG[models/notes.ts: filters, search, sorts] --> CL[CrudList.vue]
    CL --> LQ[useListQuery.ts: URL state]
    CL --> LD[useCrudList.ts: pages, request guard]
    CL --> TB[CrudToolbar.vue]
    TB --> SI[CrudSearchInput.vue]
    TB --> FB[CrudFilterButton.vue]
    FB --> FP[CrudFilterPanel.vue]
    TB --> SB[CrudSortButton.vue]
    CL --> AF[CrudActiveFilters.vue]
    LQ --> FT[filters.ts: pure helpers]
    FP --> FT
    AF --> FT
    CL --> MSG[messages.ts]
    LD --> RES[useCrudResource.ts]
```

### Modular Design Principles
- **Single File Responsibility**: `filters.ts` (types and pure functions), `messages.ts` (text), `useListQuery.ts` (URL ↔ state), `useCrudList.ts` (loading), one component per control.
- **Component Isolation**: controls take definitions and values as props and emit changes; only `CrudList` talks to the router and the API.
- **Utility Modularity**: `filters.ts` and `messages.ts` import nothing from Vue.

## Components and Interfaces

### `lib/types.ts` (extended)
```ts
export interface FilterOption { value: string; label: string }
export interface FilterConfig {
  /** Query key in the URL and name in the UI list. */
  key: string
  label: string
  kind: 'single' | 'multi'
  /** API parameter: `status`, or `category__in` for several values. */
  param: string
  /** Fixed options (boolean: yes/no) or the rows of a related collection. */
  options?: FilterOption[]
  relation?: RelationConfig
}
export interface SortOption { value: string; label: string }   // value: 'title' or '-title'
CrudConfig += { filters: FilterConfig[]; search: boolean; sorts: SortOption[] }
```

### `lib/filters.ts`
- **Purpose:** the filter model and its pure rules.
- **Interfaces:** `FilterDefinition` (a `FilterConfig` plus current `value` and resolved `options`), `isFilterActive`, `filterBadgeLabel` (`"Status: Open, Done"`, unknown values `…`), `emptyFilterValue`, `visibleFilterOptions(options, selected, term, limit=10)`, constants `FILTER_SEARCH_MIN = 8`, `FILTER_RESULT_LIMIT = 10`.
- **Reuses:** logic of presstotask's `utils/listFilters.ts`, minus toggle and remote search (not needed: the panel searches the loaded options).

### `lib/messages.ts`
- **Purpose:** every text of the list controls in one object (`filter`, `filterActive`, `sortBy`, `searchPlaceholder`, `clear`, `edit`, `remove`, `done`, `back`, `noMatches`, `shown`, `loadMore`, `moreResults`, `new`, `loading`, `empty`) and `t(key, params)`; the translation spec replaces the backing object.

### `lib/useListQuery.ts`
- **Purpose:** URL query ↔ list state.
- **Interfaces:** `useListQuery(config)` returns `state` (`q`, `filters: Record<string, string[]>`, `sort`), `apiParams` (computed: `search`, filter params, `ordering`), `activeCount`, `update(changes)`, `clear()`.
- **Rules:** keys are the filter keys, `q` and `sort`; several values are comma-joined; empty values are omitted; values of a filter with fixed options must be in them, relation values must match `^[\w-]+$`, a sort must be one of the config's; others are dropped. Uses `router.replace`, keeps unrelated query keys.

### `lib/useCrudList.ts`
- **Purpose:** load and append pages.
- **Interfaces:** `useCrudList(collection, params)` returns `items`, `total`, `hasMore`, `loading`, `loadingMore`, `error`, `loadMore()`.
- **Rules:** a change of `params` resets to page 1; each request carries a counter and a response of an older request is ignored; a plain-array response sets `total = items.length`, `hasMore = false`; the error is kept and the previous items stay visible.

### `lib/useCrudResource.ts` (extended)
- `list(params?)` returns `{ items, count, next }` (array responses wrapped), `page(params, page)`; `options(relation)` fetches `page_size=100` and follows `next` for up to 5 pages, so FK selects and filters are not cut off by pagination.

### Components
- **`CrudToolbar.vue`:** search, Filter, Sort in one row; renders only what the config has (1.3).
- **`CrudSearchInput.vue`:** 300 ms debounce, `maxlength=100`.
- **`CrudFilterButton.vue`:** count badge in its accessible name; popover at `lg` and up, `UDrawer` below; `open(key?)` for the badges.
- **`CrudFilterPanel.vue`:** step 1 lists inactive filters, step 2 the values in a `UCommandPalette` (single: apply and close; multi: apply each change, Done closes); search field above 8 options; 10 shown at once, selected first, "n more" hint.
- **`CrudActiveFilters.vue`:** badge per active filter (press to edit, × to remove), "Clear filters".
- **`CrudSortButton.vue`:** dropdown with the checked current option; icon only on phones.
- **`CrudList.vue`:** header (title; New button from `lg`, floating New button below), toolbar, badges, list, "x of y shown" and Load more. Slots kept (`row`, `primary`, `secondary`, `actions`, `empty`); new slots `toolbar`, `active-filters`, `footer`. Empty state differs for filtered and unfiltered lists.

### Generator
- **`crud_discover`**: `ResourceSpec` gains `filterset_fields`, `search_fields`, `ordering_fields`, read with `ast` from the viewset class (a list, or a dict of `field: lookups`); anything not a literal is treated as absent.
- **`crud_fields`**: `build_crud_filters(info, spec, fields)` returns `CrudFilter` entries and warnings. Kinds: foreign key → `multi`, `param = f"{name}__in"`, relation as the form uses it; boolean → `single`, options Yes/No, values `true`/`false`; others (text, numbers, UUID, slug, email) → no filter; a warning only for a number or UUID field, since text is covered by search. `sorts` = both directions of every ordering field present on the model (labels from `humanize_field_label`); `search` = `search_fields` is non-empty.
- **`config.ts.j2`**: renders `filters`, `search`, `sorts`.
- **`api_parts/viewset_gen.py`**: when a filtered field is a foreign key the viewset gets `filterset_fields = {"category": ["exact", "in"], "active": ["exact"]}` (dict form); without foreign keys the list form stays as it is.
- **Project template**: `apps/core/pagination.py` with `StandardPagination` (`page_size = 25`, `page_size_query_param = "page_size"`, `max_page_size = 100`) and `REST_FRAMEWORK["DEFAULT_PAGINATION_CLASS"]` pointing to it. Existing projects are not touched.

## Data Models

The TypeScript definitions above; on the Python side `CrudFilter(key, label, kind, param, options, relation_plural, relation_label_field)` and three tuples on `ResourceSpec`.

## Error Handling

### Error Scenarios
1. **List request fails**
   - **Handling:** keep toolbar and previous items, show the error above the list; changing a filter retries.
   - **User Impact:** an alert, no blank page.
2. **Stale response** (the query changed while loading)
   - **Handling:** ignored by the request counter.
3. **Invalid value in the URL**
   - **Handling:** dropped silently; the list shows the rest.
4. **Old library with a new config**
   - **Handling:** `add-frontend-crud` warns that the config needs library version 2 and names `src/lib`; nothing is overwritten.
5. **Old API** (plain array, no `__in`)
   - **Handling:** shown as one page; a multi-value FK filter then has no effect on that API, which the docs state next to the upgrade note.

## Testing Strategy

### Unit Testing
- Python: discovery of list and dict forms and non-literals; filter derivation per field type incl. warnings; sorts and search; config rendering; viewset dict form only with FKs; `add-viewset --filter` unchanged for non-FK; pagination class and setting in a new project and absent from an old one.
- TypeScript: `filters.ts` and `messages.ts` run under `node --experimental-strip-types` (skipped when Node is older than 22.6): active state, badge label with unknown values, option limiting with selected first.

### Integration Testing
`add-frontend-crud` output for a model with FK, boolean, text, int fields; dry run lists the new files; library version warning for an older `src/lib`.

### End-to-End Testing
Under `OCTAVE_E2E=1`: (a) generate a project, create 60 rows, and check `count`, page size, `page_size=100`, `field__in=a,b` and `search`/`ordering` over HTTP; (b) `pnpm build` of a project with FK, boolean and text fields. A manual browser check of the layout (popover, bottom sheet, badges, Load more, URL state) is listed in the verification notes and is **not** automated.
