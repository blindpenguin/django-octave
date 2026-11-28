# Design Document

## Overview

A multitenancy project gets three additions that a project without multitenancy never sees: `GET /api/tenants/` in `apps/users/auth_api.py`, a small tenant module in the SPA (`src/tenant/`), and a picker in `AppLayout`. `apiFetch` adds `X-Tenant-ID` from that module. The generator decides with one flag, `use_multitenancy`, read from the project (`detect_project(root).use_multitenancy`); templates branch on it, so output without multitenancy stays identical.

## Steering Document Alignment

### Technical Standards (tech.md)
Template-based generation with Jinja `{% if use_multitenancy %}` blocks (the pattern `auth_api.py.j2` already uses), libcst for `config/urls.py`, no new npm dependency (`UDropdownMenu`, `UButton`, `UAlert` come with Nuxt UI), text from the locale files.

### Project Structure (structure.md)
Generator in `frontend_gen/` (`setup.py`, `django_patch.py`); SPA templates in `templates/frontend/src/`; Django template in `templates/frontend_django/`.

## Code Reuse Analysis

### Existing Components to Leverage
- **`auth_api.py.j2`**: already switches on `use_multitenancy`; `TenantListView` goes in the same file.
- **`_patched_urls` / `patch_urls`**: wires `api/users/` after the refresh route; `api/tenants/` is added the same way, only when multitenancy is on.
- **`tokens.ts` pattern**: `localStorage` keys and a clear-on-logout function; the tenant module follows it.
- **`LocaleSwitcher.vue` / `AppLayout.vue`**: the picker sits next to the locale switcher.
- **`messages.ts` `t()` and the locale merge**: new texts go in `en.json` and `de.json`; the key-parity tests cover them.

### Integration Points
- **`useCrudList`, `CrudDetail`, `CrudForm`**: unchanged. They load on mount, so a keyed `RouterView` remounts them for a new tenant.
- **`logout()`** in `useAuth.ts`: also clears the tenant.

## Architecture

```mermaid
graph TD
    LV[AppLayout] --> TP[TenantPicker]
    LV --> TG{tenant chosen?}
    TG -->|yes| RV[RouterView :key=tenantId]
    TG -->|no| GATE[TenantGate: choose / none / error]
    TP --> TS[tenant/store.ts]
    GATE --> TS
    TS -->|GET /api/tenants/| API[(Django)]
    CL[api/client.ts apiFetch] -->|X-Tenant-ID| TS
    CL -->|403 tenant_required| TS
```

### Modular Design Principles
- **Single File Responsibility**: `store.ts` holds state and the list call; `TenantPicker.vue` shows and switches; `TenantGate.vue` handles the "no tenant chosen" states; `client.ts` only reads the id.
- **Component Isolation**: pages never import the tenant module.

## Components and Interfaces

### Backend: `TenantListView` (in `auth_api.py`, multitenancy only)
- `ListAPIView`, `IsAuthenticated`, **no** `TenantScopedMixin`, `pagination_class = None` (the user's own list is small and the SPA reads a plain array).
- Queryset: `Tenant.objects.filter(memberships__user=request.user)` ordered by name. `TenantListSerializer` returns `id`, `name`, `slug`, `role`, where `role` is the user's membership role (annotated with `Subquery`/`F("memberships__role")` on the filtered join so it is the caller's own row and no other).
- Route: `path("api/tenants/", TenantListView.as_view(), name="tenant_list")`, added by `patch_urls(..., use_multitenancy=True)` after the users route. The managed import block gains `TenantListView` only then.
- `Tenant.objects` is the plain manager (`Tenant` is not tenant-aware), so no tenant has to be bound.
- `write_auth_api` upgrades an older `auth_api.py` in place when it lacks `class TenantListView` in a multitenancy project (same rule as the `get_label` check today).

### SPA: `src/tenant/store.ts` (new, multitenancy only)
- State (module-level `ref`s): `tenants: Tenant[]`, `tenantId: string | null`, `status: 'idle' | 'loading' | 'ready' | 'error'`.
- `getTenantId()` (plain function, no Vue dependency, used by `client.ts`), `setTenant(id)`, `clearTenant()`, `loadTenants()`, `useTenant()` (reactive view for components).
- `loadTenants()` calls `apiJson('/api/tenants/')`, then applies the rule: remembered id still present → keep; else exactly one → select it; else `tenantId = null`.
- The id is stored under `octave_tenant` in `localStorage` (reads and writes wrapped in try/catch).
- Called once from `AppLayout` on mount (the layout only exists for signed-in users).

### SPA: `api/client.ts`
- Imports `getTenantId` and sets `X-Tenant-ID` when an id exists, unless the path is one of the exempt auth/tenant paths (`/api/auth/` prefix and `/api/tenants/`).
- On a `403` whose body has `code: "tenant_required"` it calls `clearTenant()` once and still returns the response (the caller shows its error; the layout swaps to the gate). DRF's `PermissionDenied` body carries `detail` with a `code`; `TenantRequired` already sets `default_code = "tenant_required"` but DRF's default JSON body is only `{"detail": "..."}`. So `TenantRequired.default_detail` stays and the check uses the **detail text** `"A valid X-Tenant-ID header is required."` as the stable marker. (Alternative considered: a custom exception handler; rejected as it touches project settings.)
- Both changes sit in `{% if use_multitenancy %}` blocks.

### SPA: `layouts/AppLayout.vue`
- `{% if use_multitenancy %}`: calls `loadTenants()` on mount, renders `<TenantPicker />` before `LocaleSwitcher`, and renders `<TenantGate v-if="!tenantId" />` / `<RouterView v-else :key="tenantId" />`.
- Without multitenancy the file is unchanged.

### SPA: `components/TenantPicker.vue` and `TenantGate.vue` (new, multitenancy only)
- **TenantPicker**: one tenant → `UBadge`-like label with the name; several → `UDropdownMenu` of tenant names with the current one checked; selecting calls `setTenant`. Works at phone width (name truncated, icon-only below `sm`).
- **TenantGate**: `loading` → spinner; `error` → message with Retry; `ready` and no tenants → "You are not a member of any tenant yet"; `ready` and several → a list of buttons to choose.
- Both use `t()` keys `tenant.*`.

### Locale keys (en/de)
`tenant.label`, `tenant.choose`, `tenant.none`, `tenant.loadFailed`, `tenant.retry`, `tenant.switch`.

## Data Models

```ts
type Tenant = { id: string; name: string; slug: string; role: 'owner' | 'member' }
```

No database or migration change.

## Error Handling

1. **`/api/tenants/` fails (network, 5xx)** → `status = 'error'`, gate shows Retry; the remembered id is kept.
2. **Remembered tenant removed server-side** → `loadTenants()` finds it missing and re-selects or asks; a later `403` marker response clears it too.
3. **Membership removed during a session** → a tenant call answers the `403` marker, the id is cleared, the gate appears, `loadTenants()` runs again.
4. **`localStorage` unavailable** → the choice lasts for the page session only.
5. **Switching mid-request** → the `:key` remount discards old components; late responses from the old tenant land in unmounted components and are dropped.

## Testing Strategy

### Unit tests (Python, template rendering)
- `auth_api.py` rendering with and without multitenancy (view present only with it; no `TenantScopedMixin` on it).
- `patch_urls` adds the tenants route and import only with multitenancy, is idempotent, and leaves hand-written routes alone.
- Rendered `client.ts`, `AppLayout.vue`, `locales/*.json` with and without multitenancy; new files absent without it; en/de key parity.
- JS logic of `store.ts` and the header rule, run with node as `test_lib_filters_js.py` does today (selection rules, exempt paths, marker handling).

### Integration / e2e
- Extend `tests/e2e/tenancy_jwt_scenarios.py.tmpl`: `/api/tenants/` returns only the caller's tenants with their own role, empty list, `401` anonymous, works without `X-Tenant-ID`.
- `test_frontend_build.py`: `vue-tsc -b` and `vite build` with multitenancy on and off.

### Not covered
Picker appearance and behaviour in a browser; documented as such.

## Existing projects and docs
- `add-frontend --force` regenerates `frontend/` (as today) and upgrades `auth_api.py` and `config/urls.py`; edits to `AppLayout.vue` are lost with `--force`, as for every generated frontend file, and the docs say so.
- Update `docs/concepts/multitenancy.md` (remove the known limitation, describe the picker and `GET /api/tenants/`), `docs/commands/add-frontend.md`, `docs/concepts/security.md`, `docs/roadmap.md` (mark item 10 done), and the agent skill reference if it mentions the limitation.
