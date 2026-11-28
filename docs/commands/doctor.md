# doctor

Check a generated project's structure and say what is wrong or missing. `check` is the same command.

It reads files only: it does **not** import your code, run Django, run the tests or the migrations, or use the network, and it **changes nothing**. A clean report is therefore not a guarantee that the project works; `manage.py check`, `makemigrations --check` and `pytest` stay the way to find that out.

## Examples

```bash
uv run django-octave doctor
uv run django-octave doctor --path ~/projects/shop
uv run django-octave doctor --strict          # warnings fail too (for CI)
uv run django-octave doctor --json | jq '.findings[] | select(.severity == "error")'
```

## Options

| Option | Default / notes |
|---|---|
| `--path` | Project root (default: `.`). A directory that is not a project is reported finding by finding, not refused |
| `--strict` | Exit `1` for warnings too (default: only errors) |
| `--json` | Print the report as JSON and nothing else |

## Exit status

| Status | Meaning |
|---|---|
| `0` | No `error` findings (and, with `--strict`, no `warning` findings either) |
| `1` | At least one finding that fails the check |
| `2` | Usage error, for example a path that is not a directory |

## Findings

Every finding has a **code**, a **severity**, the **path** it is about (relative to the project), a **message** and a **hint** that says what to do.

| Severity | Meaning |
|---|---|
| `error` | The project will break or is unsafe (an app that is not installed, a tenant-aware viewset without `TenantScopedMixin`) |
| `warning` | It drifts from what the generator writes, or something is likely missing |
| `info` | A fact that is often intentional (a model without a serializer) |

Findings are printed by area, errors first, and sorted the same way on every run. A file the doctor cannot parse (invalid Python or TOML, not UTF-8) is reported once as `file.unparsable` and the checks that need it are skipped; the others still run. Where a file has a shape the doctor cannot read statically (for example `INSTALLED_APPS = BASE + LOCAL`) it says so as an `info` and skips the checks that depend on it, instead of guessing.

Paths that resolve outside the project (a symbolic link to somewhere else) are not followed.

### The codes

| Area | Code | Severity | What to do |
|---|---|---|---|
| Layout | `layout.missing` | error | Is this the project root? Generate one with `django-octave new`. |
| Marker | `marker.missing` | warning | The project was generated before `.octave.toml` existed. Commands work without it; backfilling it is planned with `upgrade-templates`. |
| Marker | `marker.invalid` | error | Fix the file as the message says, or delete it (commands then run without it). |
| Marker | `marker.newer` | error | Upgrade django-octave and run the check again. |
| Marker | `marker.multitenancy-drift` | warning | Correct `multitenancy` in `.octave.toml` or the tenancy files, whichever is wrong. |
| Marker | `marker.frontend-drift` | warning | Run `django-octave add-frontend` to create the frontend, or correct `frontend` in `.octave.toml`. |
| Marker | `marker.celery-drift` | warning | Run `django-octave add-celery` to create the Celery files, or correct `celery` in `.octave.toml`. |
| Apps | `apps.not-installed` | error | Add "apps.{app}" to INSTALLED_APPS in config/settings/base.py. |
| Apps | `apps.stale-entry` | error | Remove "apps.{app}" from INSTALLED_APPS, or restore apps/{app}/. |
| Apps | `apps.urls-not-included` | warning | Add path("api/", include("apps.{app}.urls")) to urlpatterns in config/urls.py. |
| Apps | `apps.urls-missing-module` | error | Create apps/{app}/urls.py or remove the include from config/urls.py. |
| Apps | `apps.stub-missing` | warning | Create {file}; `django-octave add {app} --force` rewrites the app's stubs (it replaces the files it writes, so commit first). |
| Apps | `apps.settings-unreadable` | info | INSTALLED_APPS is not a plain list or tuple, so the app checks that need it were skipped. |
| Apps | `apps.urls-unreadable` | info | urlpatterns is not a plain list, so the checks of included apps were skipped. |
| API parts | `api.model-without-serializer` | info | Run `django-octave add-serializer {app} {model}` if it should have an API. |
| API parts | `api.serializer-without-viewset` | info | Run `django-octave add-viewset {app} {model}` if it should have an API. |
| Multitenancy | `tenancy.legacy-middleware` | error | Upgrade as described in docs/concepts/multitenancy.md#upgrading-an-existing-project. |
| Multitenancy | `tenancy.module-missing` | error | Add apps/core/tenancy.py as described in docs/concepts/multitenancy.md#upgrading-an-existing-project. |
| Multitenancy | `tenancy.viewset-without-mixin` | error | Put TenantScopedMixin before ModelViewSet in the bases of {viewset} (from apps.core.tenancy import TenantScopedMixin). |
| Frontend | `frontend.lib-outdated` | warning | Compare frontend/src/lib with the packaged library and merge what you want; django-octave never overwrites it. |
| Frontend | `frontend.client-no-tenant` | warning | Run `django-octave add-frontend --force` (it regenerates frontend/; commit first) or add the X-Tenant-ID header to src/api/client.ts yourself. |
| Frontend | `frontend.no-tenant-list` | warning | Run `django-octave add-frontend --force` to add GET /api/tenants/, or add TenantListView to apps/users/auth_api.py yourself. |
| Agents | `agents.files-missing` | warning | Run `django-octave agent-install --target {agent}`. |
| Reading files | `file.unparsable` | warning | Fix the file so it can be read; the checks that need it were skipped. |
| Reading files | `path.outside-project` | warning | The doctor does not follow links out of the project; the path was skipped. |
| The doctor itself | `check.failed` | warning | This check could not finish; the others ran. Please report it if it persists. |

`{app}`, `{model}`, `{file}`, `{viewset}` and `{agent}` in a hint are filled in with the name from the finding.

## What it checks

- **Layout and marker**: `manage.py`, `apps/`, `config/settings/base.py`, `config/urls.py`; `.octave.toml` present, readable, not from a newer django-octave, and in step with the files (multitenancy, frontend, Celery).
- **Apps**: every `apps/<name>/` is in `INSTALLED_APPS` (`apps.name` and `apps.name.apps.NameConfig` both count), every `apps.<name>` entry has a directory, each app's `urls.py` is included in `config/urls.py`, and each domain app has `models.py`, `serializers.py`, `views.py` and `urls.py`. `core` and `users` are not held to the domain-app stubs.
- **API parts**: a model without a serializer, or a serializer without a viewset, as `info`. Abstract models are ignored.
- **Multitenancy**: no legacy tenant middleware, `apps/core/tenancy.py` present, and every viewset of a tenant-aware model has `TenantScopedMixin` in front of its `ModelViewSet` base (a mixin inherited from a viewset in the same file counts; `OwnerScopedMixin` first is fine).
- **Frontend** (when `frontend/package.json` exists): the shared library is not older than the one this django-octave ships; with multitenancy, the API client sends `X-Tenant-ID` and the user API has the tenant list. See [Multitenancy](../concepts/multitenancy.md#the-tenant-picker-in-the-spa).
- **Agents**: each agent recorded in `.octave.toml` (see [new](new.md#agents-from-the-start)) still has the files it was set up with. Only that the files exist is checked, not their content.

A project freshly generated by `new`, with any combination of the options, has no `error` and no `warning`.

## Over MCP

The same report is available to agents as the read-only tool `check_project` (arguments `path` and `strict`), confined to the server's root like every other tool. See [Agents](../agents/index.md#the-mcp-server).

## Not in this version

- A fix mode (`doctor --fix`): the hints name the command to run.
- Backfilling `.octave.toml` into projects generated before it existed (planned with `upgrade-templates`).
- Settings, Docker or deployment checks, and anything that needs the project to run.
