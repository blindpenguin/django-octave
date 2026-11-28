# django-octave — enhancement ideas

Captured for later. Aligned with `.spec-workflow/steering/product.md`.  
Current package: **0.4.0**. Pick items and open a Spec Workflow spec before implementing.

## Already shipped

### Kickstart & domain generators

| Item | Role | Spec |
|------|------|------|
| `new` | Kickstart (DRF, Spectacular, JWT, DB, optional Docker / tenancy / Celery) | `project-kickstart` |
| `add` | Domain app + stubs; optional `--model` starter name | `add-app`, `generator-heuristics` |
| `add-model` | Field DSL (`--field` / `--fields`) + stub sync (FK/O2O/M2M) | `add-model` |
| `add-serializer` | Field control; PK or `--nested` relations | `add-api-parts`, `related-serializers` |
| `add-viewset` | ModelViewSet + router; stock/local permissions | `add-api-parts` |
| `add-permission` | Local `BasePermission` presets + optional viewset wire | `add-permission` |
| `add-action` | DRF `@action` (detail/list) on existing viewset | `add-action` |
| `add-admin` | Refined ModelAdmin | `add-admin` |
| `add-test` | factory-boy + pytest API/model stubs | `add-test` |
| `add-celery` / `add-task` | Opt-in Celery+Redis, Compose workers/Beat, task stubs | `add-celery` |
| Agent integration | Skill, MCP server (`django-octave[mcp]`), `agent-install` for eight targets, `agent-schema`, `--dry-run` on every generator | `agent-integration` |

### Generator quality (benchmark-driven)

| Item | Role | Spec |
|------|------|------|
| Generator polish | Basename/`reverse`, cross-app SubFactories, AllowAny tests, class spacing | `generator-polish` |
| Generator heuristics | Nested serializer order, action tags, shared `api/` mounts, smarter `Meta.ordering`, import coalesce, `add --model` | `generator-heuristics` |
| Quiet local start | `staticfiles/.gitkeep`, local WhiteNoise finders; `UserFactory` via `factory.django.Password` | (follow-on to heuristics) |
| Reverse names | `related_name=` option; distinct generated names when relations to one target would clash; admin `list_display` without m2m fields | `related-name-option` |
| Stable `--force` | A replaced class keeps its place (permissions, serializers, viewsets, admin, models); created and regenerated files agree on blank lines | `stable-force-regeneration` |
| Project marker | `.octave.toml` records the generator version and options; `add-*` commands refuse a project from a newer django-octave; feature flags kept in step by `add-celery` / `add-frontend` | `octave-marker` |
| Config patching | `add` and `add-frontend` edit `urls.py` and `INSTALLED_APPS` with libcst, so formatted or edited files work and unsupported shapes are refused with the manual step; `add` is all-or-nothing | `libcst-config-patching` |

### Docs & release

| Item | Role | Spec |
|------|------|------|
| User docs site | MkDocs Material under `docs/`, slim README, GitHub Pages | `user-docs` |
| Docs ↔ release | Pages deploys on release publish only (master/PR = strict build CI) | (follow-on to `user-docs`) |
| GitHub Release CI | Tag → build → smoke → Release assets | `github-release-ci` |
| Conventional Commits | Claude commit rule (`CLAUDE.md`) + `scripts/release-notes.py` wired into release body | (no formal spec) |

Verified by generators-only scaffolds: recipe / support-desk (API green), multitenancy (`mt_demo`), Docker+Postgres (`docker_demo`).

### Frontend

| Item | Role | Spec |
|------|------|------|
| `add-frontend` / `new --frontend` | Vue 3 + Vite + Vue Router + Nuxt UI shell; JWT login; optional register; CORS; Compose when Docker | `vue-nuxt-ui-frontend` |
| `add-frontend-crud` / `--crud` | Full CRUD Vue pages per ModelViewSet; FK label selects; bulk on add-frontend/new | `vue-frontend-crud` |
| App shell upgrade | AuthLayout + Nuxt UI Dashboard AppLayout (sidebar/drawer, user menu, nested router, content-only pages) | `vue-app-shell` |
| Responsive CRUD lists | Gmail-style vertical list rows instead of tables on generated list pages | `responsive-crud-list` |
| List search, filters, sort, paging | Presstotask-style list toolbar, filter panel and badges driven by the viewset; page-number pagination; `in` filter on foreign keys | `frontend-filters` |
| Translation from day one | `--locale en,de`: `vue-i18n`, locale files for every text and every model/field label, language switcher, Nuxt UI texts, `Accept-Language` to the API, `.po` export/import script | `frontend-i18n` |
| Forms in a dialog | `--form-mode modal` per model: create and edit in a dialog (bottom sheet on phones) over the list and the detail page, `CrudFormModal` | `frontend-modal-forms` |
| Start script | Generated `scripts/dev.py`: first-run setup plus API and frontend in one command | `dev-start` |
| Shared frontend library | `src/lib/` (list, form, detail components) plus a per-model config; thin editable pages; consistent input sizing | `frontend-shared-lib` |

**Not** full Nuxt. React / GraphQL / SSR remain out of scope. M2M editors are deferred.

## Suggested next work

### Multitenancy DX (from `mt_demo`)

1. ~~**Tenant-aware factories & smoke tests**~~ — done (`fix-multitenancy-jwt`)  
2. ~~**Tenant test fixtures**~~ — done (`fix-multitenancy-jwt`)  

### Kickstart / project quality

3. **Hardening pack** — DRF throttling / rate limiting; tighten security defaults where needed  
4. **Observability** — optional Sentry wiring  
5. **Health/readiness endpoints** — simple ops routes in `apps.core`  
6. **CI for generated projects** — GitHub Actions (pytest/ruff) template when opted in  

### Generator DX

7. **`check` / `doctor`** — validate an octave project (layout, `INSTALLED_APPS`, missing stubs)  
8. **`upgrade-templates`** — refresh generated files from newer octave versions (diff-based / careful) The generator-version marker (`.octave.toml`) it needs is in place (`octave-marker`); what remains is the upgrade itself and a way to backfill the marker into projects generated before it.  
9. **Publish to PyPI (Trusted Publishing)** — follow-on to GitHub Release CI. The package is not on PyPI yet (checked 2026-11-28), and the default command that `agent-install` writes, `uvx --from 'django-octave[mcp]' django-octave-mcp`, installs from there, so the [agent setup](agents/index.md) only works with a custom `--server-command` until the first publish. Once published, check that default command in a client (it has been tried only with a local checkout) and remove the warning on the agents overview.  

### Known gaps (found during the security review)

None of these is a vulnerability; each is something users will run into. The list is ordered by how likely that is.

10. **SPA tenant picker** — with `--multitenancy --frontend` the generated SPA never sends `X-Tenant-ID`, so every tenant endpoint it calls (CRUD pages, the user list) answers `403`. Needs a way to list the user's tenants (for example `GET /api/tenants/` from the memberships), a picker in the app layout, the chosen tenant remembered in the client, and the header added in `api/client.ts`. Today this is only documented in `docs/concepts/multitenancy.md` ("Known limitations").  
11. ~~**`related_name` in the field syntax**~~ — done (`related-name-option`)  
12. ~~**Pagination for list endpoints**~~ — done (`frontend-filters`): new projects page every list (25 rows, up to 100 per request) and the SPA list has Load more. Projects generated before keep returning every row until their settings get `DEFAULT_PAGINATION_CLASS` by hand.  
13. ~~**Blank-line churn when a class is re-inserted**~~ — done (`stable-force-regeneration`). The original description (one extra blank line on every run) did not reproduce. What really happened: `--force` moved the regenerated class to the end of the file, and `add-permission`, `add-task` and `add-test` wrote one blank line above a definition instead of two. Both are fixed; a replaced class now stays where it is.

14. **Deploy the docs site automatically after a release** — `.github/workflows/docs.yml` deploys on `release: published`, but the release is created by the release workflow with `GITHUB_TOKEN`, and events created that way do not trigger other workflows. So the site is never redeployed by a release; it has to be dispatched by hand (`gh workflow run Docs -f tag=vX.Y.Z`, as done for v0.3.0). Evidence: the Docs run list has no `release` event, and the last Pages deployment predates the release. Suggested fix: trigger the deploy from the release workflow's completion instead (`on: workflow_run: workflows: [Release], types: [completed]`, deploy only when `conclusion == 'success'`, check out the tag from `github.event.workflow_run.head_branch`), keeping `workflow_dispatch`. Alternative: `on: push: tags: ['v*']`, simpler but it would not wait for the release gate. Whichever is chosen, extend `tests/test_workflows.py` and update `docs/development/releases.md`.  
15. **Ask about agent setup in `new`** — `django-octave new` could ask which AI coding agents (if any) the project should be set up for and run `agent-install` for them, so the MCP server entry and the skill exist from the first commit instead of needing a second command. Open points:
    - a multi-select prompt plus a flag for non-interactive use (for example `--agent claude --agent vibe`), skipped by default so existing scripts and snapshots do not change;
    - the targets that write only into the project are easy; LM Studio and the user-level files (`--user-config`) must stay opt-in and explicit, since they touch files outside the project;
    - an `opencode` target does not exist yet: a project `opencode.jsonc` with `mcp.servers.<name>` (`type: "local"`, `command: [...]`) worked to parse in OpenCode 2.4.2, but the working directory of a local server is undocumented, so the entry needs an absolute `--root`, and a connection through a real session was not checked;
    - the server command depends on how django-octave is installed (a global `uv tool install`, `uvx` once it is on PyPI, or a local checkout), so the prompt has to ask for it or detect it;
    - record the choice in `.octave.toml` so `add` commands and a later `agent-install` can reuse it.  
16. ~~**Frontend foundation and conveniences**~~ — all five specs done (the browser check is open) — (from a first real use, 2026-11-28) — the generated CRUD pages are copies per model, so each wish below needs the same change in several templates. The groundwork is one shared library. Decided: *config-driven* (a shared `src/lib/` plus a per-model config), but every page stays a plain, editable file with slots to override one field or column; translation locale files are chosen at generation (`--locale en,de`); model and field labels come from the locale files, not from the API. Specs, in order:
    - `frontend-shared-lib` — shared list, form and detail components, per-model config, consistent input sizing (**done**, apart from a browser check of the rendering, which is still open);
    - `frontend-filters` — **done**: search, Filter popover/sheet, Sort, badges, URL state, Load more, bounded pagination (see [add-frontend-crud](commands/add-frontend-crud.md#the-list-page)); the browser layout has not been checked by eye;
    - `frontend-i18n` — **done**: `--locale`, `vue-i18n`, locale files per model and field, language switcher, `.po` export and import (see [Translation](concepts/i18n.md)); the visible result in a browser has not been checked by eye;
    - `frontend-modal-forms` — **done**: `--form-mode page|modal` per model, `CrudFormModal` around the same form component (see [Forms in a dialog](commands/add-frontend-crud.md#forms-in-a-dialog)); not checked in a browser;
    - `dev-start` — **done**: generated `scripts/dev.py` (see [Starting the project](concepts/dev-start.md)); not yet added to projects generated earlier without a frontend.  
17. **Agent guidance gaps found while testing with local models** — done: the generated instructions and the skill now say to run Python through `uv run`. Open: an `opencode` target for `agent-install` (see item 15), and an `agent-install` check or warning when the server command is not on `PATH`.  

18. **VS Code extension** — an idea, not yet scoped. A plugin that puts the generators inside the editor, so a developer does not need the terminal or an AI agent for the common steps. Points to settle before a spec:
    - what it offers: command-palette entries for the generators (`add`, `add-model`, `add-viewset`, `add-frontend-crud`, …) with forms for their options, the field syntax with completion for `name:type:option=value`, and a project view built from `inspect_project` (apps, models, options from `.octave.toml`);
    - **preview first**: every generator already has `--dry-run` with a diff per file, so the extension can show that diff in the editor's diff view and write only after confirmation;
    - how it talks to django-octave: the CLI (`django-octave ... --dry-run`), or the MCP server (`django-octave-mcp`), whose tools and JSON results already have a schema (`agent-schema`) the forms could be generated from, so the extension does not repeat the options by hand;
    - how it finds the tool: a global `uv tool install`, `uvx`, or the project's own environment (the PyPI item above matters here);
    - whether it also writes the VS Code files for AI assistants that `agent-install` already knows (Copilot and the MCP entry in `.vscode/`), and whether it starts `scripts/dev.py` from a task;
    - scope and upkeep: a separate repository or `editors/vscode/` in this one, the publishing route and account for the extension marketplace, and who maintains it. None of these has been checked.  

## Suggested priority

1. `doctor` / `check` · hardening · Sentry / health  
2. PyPI Trusted Publishing (the agent setup depends on it) · Generated-project CI · `upgrade-templates`  
3. SPA tenant picker (item 10) · a browser check of the new frontend (lists, dialogs, translation)  

Approvals: `./scripts/spec-dashboard.sh` → Spec Workflow dashboard.

## Explicit non-goals (still)

- Cloud deploy generators  
- GraphQL  
- Admin UI themes  
- Schema-based multitenancy packages  
- Adding multitenancy to an already-generated project  
- Full Nuxt as the frontend host  
- React / non-Vue SPA frameworks  
- Celery as a **required** default (optional `add-celery` is in scope)  

## How to use this list

1. Choose one item (or a tight pair).  
2. Create a Spec Workflow spec (`requirements` → `design` → `tasks`).  
3. Implement via MCP tasks; move finished items into **Already shipped** and refresh priority.  
4. Prefer Conventional Commits (`feat` / `fix` / `docs` / …) so release notes stay extractable.
