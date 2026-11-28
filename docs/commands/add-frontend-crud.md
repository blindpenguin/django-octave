# add-frontend-crud

Generate **list / detail / create / edit** Vue pages (plus delete-with-confirm on detail) for a DRF `ModelViewSet`, wired into the SPA router and nav.

List pages use a **Gmail-style vertical list** (full-width tappable rows with primary + secondary text) instead of a data table, so they stay usable on phones.

Requires an existing `frontend/` from [add-frontend](add-frontend.md) and a discoverable viewset (see [add-viewset](add-viewset.md)).

## Examples

```bash
uv run django-octave add-frontend-crud recipes Recipe
uv run django-octave add-frontend-crud recipes Recipe --force
uv run django-octave add-frontend-crud recipes Recipe --path /path/to/project
```

Bulk (all ModelViewSets) via the shell:

```bash
uv run django-octave add-frontend --no-register --crud
uv run django-octave new myapi -d sqlite --no-docker --no-multitenancy \
  --frontend --no-register --crud
```

## Prerequisites

- `frontend/` present (`django-octave add-frontend`)
- `ModelViewSet` for `APP.MODEL` with `router.register` in `apps/<app>/urls.py`
- Model fields inspectable via libcst (no Django runtime at generate time)

## Owner-scoped viewsets

When the viewset uses `OwnerScopedMixin` (see [Per-owner access](../concepts/security.md#per-owner-access)), its `owner_field` is shown read-only in the detail page and is not part of the create and edit forms: the server sets the owner. Other foreign keys to the user stay editable.

## Flags

| Option | Notes |
|--------|--------|
| `APP` / `MODEL` | Required (prompted interactively) |
| `--force` | Overwrite existing `frontend/src/pages/<plural>/` |
| `--form-mode page\|modal` | Where create and edit open: `page` (default, a page of their own) or `modal` (a dialog). See [Forms in a dialog](#forms-in-a-dialog) |
| `--fk-label FIELD=ATTR` | Optional; repeatable. Override which related field labels a FK select (e.g. `--fk-label author=email`) |
| `--path` | Project root (default: `.`) |

## What it writes

- the model's texts (name, plural, field labels) merged into every `frontend/src/locales/<code>.json`: existing values are kept, `--force` rewrites that model's entry only. A frontend without `src/i18n.ts` (made before translation support) is refused; refresh it with `add-frontend --force` first

- `frontend/src/models/<plural>.ts` — the model's configuration: fields, kinds, labels, FK relations and list columns
- `frontend/src/pages/<plural>/` — `ListView` (responsive inbox-style rows → detail), `DetailView`, `CreateView`, `EditView`: short files that pass the configuration to the shared components
- `frontend/src/lib/` — the shared library (once per project, see below)
- Nested router **child** routes under `AppLayout` + sidebar `crudNavItems` entries (JS marker regions)

### Foreign keys

FK fields render as a **select** loaded from the related model’s list API (`/api/<related-plural>/`) when that resource has a registered ModelViewSet.

**Dropdown labels** (in order):

1. API field `label` when the list serializer exposes it (recommended: `SerializerMethodField` → `str(instance)` so Django `__str__` wins at runtime)
2. Else a generate-time pick: simple `__str__` like `return self.name` / `return str(self.email)`, else heuristic (`name` → `title` → `email` → `slug` → first string field)
3. Else `--fk-label FIELD=ATTR` override
4. Else `id`

`users.User` FKs use **`GET /api/users/`** (`id`, `email`, `label=str(user)`). Other FKs without a list route fall back to a **numeric PK** input. Many-to-many editors are **not** generated in v1.

## Forms in a dialog

By default New and Edit open a page of their own. With `--form-mode modal` the form of that model opens in a dialog instead (a bottom sheet below 1024px, like the filter panel):

```bash
uv run django-octave add-frontend-crud shop Tag --form-mode modal
uv run django-octave add-frontend --crud --form-mode modal   # every model at once
```

- **New** (the header button or the floating button) opens the dialog over the list, which keeps its search, filters, sort and loaded pages. **Edit** on the detail page opens the same dialog with the record. After a successful save the dialog closes, "Saved" appears as a toast, and the list or the record refreshes.
- A rejected form stays open with the messages under the fields. Cancel, Escape and the close button close it; an outside click does not while a save runs.
- The dialog is the library's `CrudFormModal` around the same `CrudForm` the pages use, so fields, errors, texts and slots are the same. Use it in your own pages: `<CrudFormModal v-model:open="open" :config="config" :id="id" @saved="..." />`.
- A modal model gets only `ListView.vue` and `DetailView.vue`, no `CreateView.vue` or `EditView.vue`, and no `-create` and `-edit` routes. `formMode: 'modal'` is written into `src/models/<plural>.ts`.
- **Switching** with `--force` removes (to `modal`) or creates (to `page`) those two pages and their routes, and the command lists what it removed. Other models are not touched.
- A model config without `formMode` (generated earlier) behaves as `page`. The dialog needs library version 4 (`src/lib/`); an older library is kept and the command warns.

!!! note "Not checked in a browser"
    The dialog builds and typechecks and its generation is tested, but focus handling, the bottom sheet, the toast and the close rules have not been checked in a browser.

## The list page

The list page has the layout of a typical inbox: the title with a New button (a floating button on phones), then one toolbar row with **search**, **Filter** and **Sort**, the active filters as badges, the list, and "x of y shown" with **Load more**.

- **Where the controls come from.** The viewset. `filterset_fields` gives the filters, `search_fields` the search box and `ordering_fields` the sort options (both directions each). A control is left out when the viewset has nothing for it. The generated list is written into `frontend/src/models/<plural>.ts` (`filters`, `search`, `sorts`); edit that file to add, remove or relabel a control.
- **Filter kinds.** A foreign key offers the related rows (several values at once when the viewset allows the `in` lookup, which generated viewsets do), a boolean offers Yes and No. Text is covered by search; a number field gets no filter, and the command says so.
- **Filter panel.** A popover on wide screens, a bottom sheet on phones. Pick a filter, then its values; more than 8 values get a search field, and at most 10 are listed at a time.
- **State in the URL.** Search, filters and sort are kept in the query string (`?category=1,2&active=true&sort=-title`), so a reload, a shared link or the back button keep them. Invalid values are ignored.
- **Paging.** New projects page every list (25 rows by default, up to 100 with `?page_size=`). **Load more** appends the next page.
- **Texts.** All control texts are in `frontend/src/lib/messages.ts`.

### Projects generated earlier

Nothing is changed in an existing project's settings. Without pagination the list shows its rows as one page and no Load more. Foreign-key filters take one value until the viewset has `filterset_fields = {"category": ["exact", "in"]}`. The library (`src/lib`, version 2) is written once; for an older library the command warns that the new model configs need it, and you merge it by hand.

## The shared library

`frontend/src/lib/` holds the parts every model uses: `CrudList` (with the toolbar, filter panel, badges and sort button), `CrudForm`, `CrudDetail`, `useCrudResource` (the API calls), `useListQuery` and `useCrudList` (URL state and paging), `filters` and `labels` (pure helpers), `messages` (texts) and the `CrudConfig` types. `add-frontend` writes it, and `add-frontend-crud` writes it when it is missing, so a project from an older version gets it on the next run.

It is written **once and never overwritten**. Edit it freely; the files start with `django-octave:lib <n>`, and when a newer django-octave ships a higher number the command prints a warning and leaves your files alone. Compare and merge by hand.

All form inputs fill the width of their column and share one size, so no field looks different from another.

### Customizing

Every page is a plain Vue file in your project. Three levels, from smallest to largest:

- **One field.** Give `CrudForm` a `field-<name>` slot (or `CrudDetail`, for the display):

  ```vue
  <CrudForm :config="config" @saved="...">
    <template #field-price="{ values, error }">
      <UFormField label="Price (EUR)" :error="error">
        <UInput v-model="values.price" type="number" step="0.01" class="w-full" />
      </UFormField>
    </template>
  </CrudForm>
  ```

- **One column or row.** `CrudList` has `primary`, `secondary` and `row` slots, each receiving the row; `actions`, `empty`, `toolbar`, `active-filters` and `footer` replace the header button, the empty message, the toolbar, the badges and the "x of y shown" footer.
- **A whole page.** Replace the file with your own. The router and the other pages keep working, because a page depends only on the component props and events (`config`, `id`; `saved`, `cancel`, `open`, `create`, `edit`, `deleted`). The route names stay `<plural>-list`, `-detail`, `-create` and `-edit`.

`--force` rewrites the model's configuration and its four pages, so keep your edits in a copy or in version control before using it. The library is never part of `--force`.

## Auth & API

Pages are behind the SPA auth guard. Mutations use the existing JWT `apiFetch` / `apiJson` client against `/api/<plural>/` (list, create, retrieve, PATCH, DELETE).

## Related

- [add-frontend](add-frontend.md)
- [add-viewset](add-viewset.md)
- [new](new.md)
