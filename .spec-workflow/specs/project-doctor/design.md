# Design Document

## Overview

`doctor` is a new package, `django_octave/doctor/`, with one function that turns a project directory into a `Report`: `diagnose(root, *, strict=False) -> Report`. A report is a list of `Finding`s plus a summary. Three entry points share it: the CLI command `doctor` (alias `check`), the read-only query `check_project` (MCP and `agent-schema`) and the tests.

Each check is a small function over a `ProjectFiles` object that reads and parses files lazily and remembers files it could not read. A catalog holds every finding code with its severity and hint, so the report, the documentation and the tests cannot disagree about a code.

## Steering Document Alignment

### Technical Standards (tech.md)
Frozen dataclasses, `StrEnum`, libcst for Python files (no regex on code where a tree is available), Rich for text output, no new dependency, one shared implementation behind CLI and MCP.

### Project Structure (structure.md)
`src/django_octave/doctor/` (checks), `actions/check_project.py` (the query), `commands/doctor.py` (the CLI), `docs/commands/doctor.md`.

## Code Reuse Analysis

### Existing Components to Leverage
- **`read_marker`, `check_compatible`, `MarkerError`**: marker findings.
- **`project/cst_edit.py`** (`parse_source`, `find_sequence`, `sequence_of`, `sequence_strings`, `string_value`) and the `include(...)` visitor idea from `project/patch.py`: `INSTALLED_APPS` and `urlpatterns` are read the way `add` reads them.
- **`inspect/model_fields.py`** (`list_model_names`, `inspect_model_fields`, `has_tenant_aware`): the models of an app and which are tenant-aware.
- **`frontend_gen/crud_lib.py`** (`_read_version`, `packaged_version`): the library version check.
- **`agent_install` targets** (`Target.plan`): the files a recorded agent should have, so doctor does not keep a second list.
- **`actions/sandbox.resolve_inside`**: files that resolve outside the project are not read.
- **`inspect_project`** (a `Query`): the pattern for a read-only tool in the registry, MCP and `agent-schema`.

### Integration Points
- **Action registry**: `check_project` is a `QUERY` module, so MCP and `agent-schema` list it with no extra wiring.
- **CLI discovery**: `commands/doctor.py` is picked up automatically; `doctor` joins `NON_ACTION_COMMANDS` in the parity test (it is a command over a query, not a generator).

## Architecture

```mermaid
graph TD
    CLI[doctor / check] --> DG[diagnose]
    Q[check_project query] --> DG
    DG --> PF[ProjectFiles: lazy reads, parse cache, unreadable list]
    DG --> CH[checks: layout, marker, apps, api_parts, tenancy, frontend, celery, agents]
    CH --> CAT[catalog: code to severity and hint]
    CH --> F[Finding]
    DG --> R[Report: findings, summary, ok]
    R --> TXT[Rich text]
    R --> JSON[JSON]
```

### Modular Design Principles
- **Single File Responsibility**: `findings.py` (types), `catalog.py` (codes), `files.py` (reading and parsing), `checks/<area>.py` (one area each), `report.py` (diagnose, ordering, summary), `render.py` (text).
- **Component Isolation**: a check only asks `ProjectFiles` for files; it never opens a path itself, so confinement and "unparsable file" handling live in one place.

## Components and Interfaces

### `doctor/findings.py`
- `Severity(StrEnum)`: `ERROR`, `WARNING`, `INFO`.
- `Finding` (frozen): `code`, `severity`, `path` (relative, POSIX), `message`, `hint`.
- `Report` (frozen): `findings: tuple[Finding, ...]`, `summary` (counts), `ok(strict)`; `as_dict()` gives the JSON shape `{ok, strict, summary: {error, warning, info}, findings: [...], note}`.

### `doctor/catalog.py`
A mapping `code -> CodeInfo(severity, area, hint)`; `finding(code, path, message)` builds a `Finding` from it. Adding a code means adding a line here; a test checks every code used in a check exists, and that `docs/commands/doctor.md` lists exactly the catalog's codes.

### `doctor/files.py` – `ProjectFiles`
`text(rel)`, `exists(rel)`, `is_dir(rel)`, `module(rel)` (parsed libcst module or `None`), `listing(rel)`. Paths that resolve outside the root are treated as missing and reported once (`path.outside-project`, `warning`). A file that is not UTF-8 or does not parse is recorded and reported once (`file.unparsable`, `warning`); checks that need it are skipped. Reads are cached.

### Checks (`doctor/checks/*.py`)
Each module has `check(files, project) -> list[Finding]`; `report.CHECKS` lists them in order. `project` is a small `Facts` object computed once (marker or `None`, whether multitenancy is present, domain apps, whether `frontend/` exists).

| Area | Codes (severity) |
|---|---|
| layout | `layout.missing` (error: `manage.py`, `apps/__init__.py`, `config/settings/base.py`, `config/urls.py`) |
| marker | `marker.missing` (warning), `marker.invalid` (error), `marker.newer` (error), `marker.multitenancy-drift`, `marker.frontend-drift`, `marker.celery-drift` (warning) |
| apps | `apps.not-installed` (error), `apps.stale-entry` (error), `apps.urls-not-included` (warning), `apps.urls-missing-module` (error), `apps.stub-missing` (warning), `apps.settings-unreadable` and `apps.urls-unreadable` (info) |
| api_parts | `api.model-without-serializer`, `api.serializer-without-viewset` (info) |
| tenancy | `tenancy.legacy-middleware` (error), `tenancy.module-missing` (error), `tenancy.viewset-without-mixin` (error) |
| frontend | `frontend.lib-outdated` (warning), `frontend.client-no-tenant` (warning), `frontend.no-tenant-list` (warning) |
| celery | covered by `marker.celery-drift` |
| agents | `agents.files-missing` (warning) |
| files | `file.unparsable`, `path.outside-project` (warning) |

How the less obvious ones decide:
- **Domain apps**: directories of `apps/` with an `__init__.py` that are not `core` or `users`. Stub and API-part checks apply only to them, so a fresh project is clean.
- **`apps.not-installed`**: the dotted name (`apps.<name>`) is not a string element of any list or tuple in `settings/base.py`, the same rule `add` uses. **`apps.stale-entry`**: an `apps.<name>` string in the `INSTALLED_APPS` sequence with no `apps/<name>/` directory. If `INSTALLED_APPS` is not a plain sequence, one `apps.settings-unreadable` info replaces both.
- **`apps.urls-not-included` / `apps.urls-missing-module`**: `include("apps.<name>.urls")` calls are collected from `config/urls.py`; an app with a `urls.py` that is never included, or an include whose module file does not exist. Unreadable `urlpatterns` gives `apps.urls-unreadable` info.
- **`tenancy.viewset-without-mixin`**: for each class in a domain app's `views.py` whose bases include a name ending in `ViewSet`, find `queryset = <Model>.…`; if `<Model>` in that app's `models.py` has `TenantAwareModel` among its bases, `TenantScopedMixin` must be among the viewset's bases and come before the `…ViewSet` base (Python's method order). Only in multitenancy projects.
- **`frontend.*`**: only when `frontend/` exists. `frontend.lib-outdated` compares the highest `django-octave:lib <n>` header in `src/lib/` with `packaged_version()`. The two tenant codes apply only to multitenancy projects: `api/client.ts` lacks `X-Tenant-ID`, or `apps/users/auth_api.py` lacks `class TenantListView`.
- **`agents.files-missing`**: for each name in the marker, `get_target(name).plan(...)` gives the project files; the missing ones are listed in one finding per agent. User-level files are ignored.

### `doctor/report.py`
`diagnose(root: Path, *, strict: bool = False) -> Report`: builds `ProjectFiles` and `Facts`, runs every check inside a guard that turns an unexpected `OctaveError` of one check into a `check.failed` warning (so one broken check never hides the others), sorts findings by (area order, path, code) and counts them.

### `commands/doctor.py`
`doctor` with `--path`, `--strict`, `--json`; `check` is registered from the same function (hidden in help). Text output: a heading per area with findings (errors first), each as `severity  code  path` with message and hint beneath, then the summary line and the limits note. `--json` prints only the JSON. Exit status: `1` when `not report.ok(strict)`, else `0`; usage errors `2` through the existing `handle_errors`.

### `actions/check_project.py`
`QUERY = Query(name="check_project", args=CheckProjectArgs(path, strict), run=…)` returning `Report.as_dict()`. The MCP server already resolves the query's `path` under its root; nothing in `diagnose` writes or follows links out.

## Data Models

```python
@dataclass(frozen=True, slots=True)
class Finding:
    code: str; severity: Severity; path: str; message: str; hint: str
```

JSON: `{"ok": false, "strict": false, "summary": {"error": 1, "warning": 0, "info": 2}, "findings": [{"code": "...", "severity": "error", "path": "...", "message": "...", "hint": "..."}], "note": "Checks structure by reading files; it does not run Django, the tests or the migrations."}`

## Error Handling

1. **Not a project / parts missing**: each missing part is a finding; the checks that need it are skipped, so the report stays useful.
2. **Unparsable or non-UTF-8 file**: one `file.unparsable` warning; dependent checks skipped; others run.
3. **Marker unreadable or newer**: `marker.invalid` / `marker.newer` error; marker-dependent checks (drift, agents) skipped.
4. **Unexpected failure inside one check**: `check.failed` warning naming the check; the others run. Bugs of other kinds are not hidden: only `OctaveError` and parse/OS errors are caught.
5. **Symlink out of the project**: treated as missing, one `path.outside-project` warning.

## Testing Strategy

### Unit tests
- Catalog: every code used exists, severities as specified, hints non-empty; `docs/commands/doctor.md` lists exactly the catalog codes.
- `ProjectFiles`: confinement, caching, unparsable file recorded once.
- Each check on a small tree that triggers it and one that does not (parametrized where they share a shape).
- Report: ordering, summary, `ok` with and without `strict`, JSON shape.

### Integration tests
- A project generated by `new` for each combination of multitenancy × frontend (with CRUD) × celery × agents (and one Docker project) is clean: no `error` and no `warning`.
- A project with several injected problems reports all of them (one run), and the command exits `1`; `--strict` turns a warning-only project to `1`; `--json` output is only JSON.
- Read-only: a recursive byte snapshot of the tree is identical before and after.
- `check` and `doctor` print the same; help and parity (`NON_ACTION_COMMANDS`), `agent-schema` snapshots and the generated skill reference are updated deliberately.
- MCP: `check_project` through `call_tool`, confined to the root, no absolute path in the result.
- The e2e-generated projects (existing opt-in suites) are run through `diagnose` with no `error`.

### Not covered
Whether the project actually runs; the doctor does not execute it, and says so.

## Documentation
`docs/commands/doctor.md` (options, exit codes, every code with severity and hint, limits), commands index, agents overview line, roadmap (item 7 done; `doctor --fix` and the marker backfill stay open).
