# Multitenancy

Row-level multitenancy is **opt-in at create time only** (`--multitenancy` / `--no-multitenancy`). There is no CLI to retrofit an existing project.

## What you get

- First-party tenant primitives (not django-tenants / schema-based)
- `Tenant`, `Membership` and the tenant-aware base `TenantAwareModel` in `apps/core/models.py`
- `apps/core/tenancy.py` with `TenantScopedMixin`, which binds the current tenant for each API request
- Generated viewsets for tenant-aware models inherit the mixin
- Permission preset `tenant_member` via [`add-permission`](../commands/add-permission.md)
- API tests from [`add-test`](../commands/add-test.md) with `tenant` / `tenant_client` fixtures

## How requests are scoped

Clients send a normal JWT **and** the tenant they are acting for:

```http
GET /api/notes/
Authorization: Bearer <access token>
X-Tenant-ID: 2f0c8a54-6b0e-4b8e-9d52-0a8f1b1c9f3e
```

`TenantScopedMixin` runs right after DRF authenticates the request. It looks up the tenant by that id **and** the user's membership, binds it for the request, and clears it afterwards. Reads and writes then only touch that tenant's rows.

| Request | Result |
|---------|--------|
| Valid header, user is a member | Scoped to that tenant |
| Header missing, malformed, unknown tenant, or user not a member | `403` with the same body for all four, so tenant existence is not revealed |
| Not authenticated | `401` (normal DRF behaviour) |
| Other tenant's object by id | `404` |

Clients cannot choose a tenant through the payload: generated serializers never expose `tenant`, and saving a row for a tenant other than the current one raises `PermissionDenied`.

Views that are not tenant-scoped (token endpoints, the OpenAPI schema, the admin) do not need the header.

## The user list

`GET /api/users/` (created by `add-frontend`) lists only users who are members of the current tenant, with the same `X-Tenant-ID` rules as any other tenant endpoint. Without multitenancy it lists all users to any authenticated user, as before.

## The tenant picker in the SPA

With `--multitenancy --frontend` the generated SPA knows about tenants:

- `GET /api/tenants/` (in `apps/users/auth_api.py`) lists the tenants the signed-in user belongs to, ordered by name, each as `id`, `name`, `slug` and the user's own `role`. It needs a login but **not** the `X-Tenant-ID` header, is not paginated, and never shows a tenant the user is not a member of.
- After sign-in the app loads that list. It keeps the tenant remembered in `localStorage` (`octave_tenant`) if it is still in the list, takes the only tenant automatically, or shows a "Choose a tenant" screen when there are several. A user without any membership sees a message instead of pages that fail with `403`. Logging out forgets the choice.
- The current tenant is shown in the top bar next to the language switcher; with several tenants it opens a menu to switch. Switching reloads the pages for the new tenant.
- `src/api/client.ts` sends `X-Tenant-ID` on every API call except the sign-in, token and `/api/tenants/` calls. If the server answers `403` because the tenant is not accepted any more (for example the membership was removed), the SPA forgets it and asks again.

The code is in `frontend/src/tenant/` (`id.ts`, `store.ts`, `TenantPicker.vue`, `TenantGate.vue`) and in `layouts/AppLayout.vue`. A project without multitenancy gets none of it.

!!! note "Not checked in a browser"
    The picker builds and typechecks, its generation is tested and `GET /api/tenants/` is tested against a generated project, but how it looks and behaves (the menu, the choose screen, switching) has not been checked in a browser.

!!! warning "Existing projects"
    `add-frontend --force` regenerates `frontend/` (your edits to generated frontend files are lost, as always) and updates `apps/users/auth_api.py` and `config/urls.py` with the tenant list. Without `--force`, a project that already has a frontend is left alone.

## Writing your own viewset

Put the mixin **first** in the bases. Keep `queryset = Model.objects.all()`; the mixin rebuilds it for each request.

```python
from apps.core.tenancy import TenantScopedMixin


class NoteViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = Note.objects.all()

    def get_queryset(self):
        return super().get_queryset().filter(archived=False)
```

`Model.objects` is the tenant-scoped manager and returns nothing when no tenant is bound. `Model.all_objects` is **unscoped**: use it only in admin or maintenance code, never in request handling.

The `tenant_member` permission preset needs the mixin on the viewset. `add-permission --viewset` warns if it is missing.

## Known limitations

- The Django admin uses a browser session and cannot send `X-Tenant-ID`, so tenant-aware models show no rows there. Use `all_objects` in a custom admin `get_queryset` if you need it.
- Registration (`add-frontend --register`) does not create a membership; a new user needs one before they can use tenant endpoints (the SPA tells them they are not a member of any tenant yet).

## Upgrading an existing project

Projects generated before `TenantScopedMixin` existed bound the tenant in Django middleware, which runs before JWT authentication. In those projects tenant endpoints returned errors or empty lists for JWT clients. `add`, `add-model` and `add-viewset` refuse to run on them until you migrate:

1. Copy `apps/core/tenancy.py` from a freshly generated `--multitenancy` project into `apps/core/`.
2. Delete `apps/core/middleware.py` and remove `"apps.core.middleware.TenantMiddleware"` from `MIDDLEWARE` in `config/settings/base.py`.
3. In `apps/core/models.py`, add the foreign-tenant check to `TenantAwareModel.save()` (compare with a freshly generated project).
4. In every viewset for a tenant-aware model, add `TenantScopedMixin` as the first base class and `from apps.core.tenancy import TenantScopedMixin`.
5. Replace skipped API tests with the ones from `django-octave add-test <app> <Model> --force`.
6. Optional: change the `related_name` of `TenantAwareModel.tenant` to `"%(app_label)s_%(class)s_set"`, so two apps can have a tenant-aware model with the same class name. Django will then generate one harmless `AlterField` migration per tenant-aware model (no database change).
7. If you used `add-frontend` before: run `add-frontend --force` to regenerate `apps/users/auth_api.py` with the tenant-scoped user list and login/register rate limits. It overwrites that file, so keep your own edits elsewhere.

## Practical notes

- Choose carefully at `new` — switching later is a manual migration.

!!! warning
    Multitenancy is create-time only in v1. Do not expect `django-octave` to add it to an already generated tree.
