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
| `--fk-label FIELD=ATTR` | Optional; repeatable. Override which related field labels a FK select (e.g. `--fk-label author=email`) |
| `--path` | Project root (default: `.`) |

## What it writes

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

## The shared library

`frontend/src/lib/` holds the parts every model uses: `CrudList`, `CrudForm`, `CrudDetail`, `useCrudResource` (the API calls), `labels` (row titles) and the `CrudConfig` types. `add-frontend` writes it, and `add-frontend-crud` writes it when it is missing, so a project from an older version gets it on the next run.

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

- **One column or row.** `CrudList` has `primary`, `secondary` and `row` slots, each receiving the row; `actions` and `empty` replace the header button and the empty message.
- **A whole page.** Replace the file with your own. The router and the other pages keep working, because a page depends only on the component props and events (`config`, `id`; `saved`, `cancel`, `open`, `create`, `edit`, `deleted`). The route names stay `<plural>-list`, `-detail`, `-create` and `-edit`.

`--force` rewrites the model's configuration and its four pages, so keep your edits in a copy or in version control before using it. The library is never part of `--force`.

## Auth & API

Pages are behind the SPA auth guard. Mutations use the existing JWT `apiFetch` / `apiJson` client against `/api/<plural>/` (list, create, retrieve, PATCH, DELETE).

## Related

- [add-frontend](add-frontend.md)
- [add-viewset](add-viewset.md)
- [new](new.md)
