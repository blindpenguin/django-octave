# Requirements Document

## Introduction

Today a person (or an agent) finds out that a generated project is out of shape only when an `add-*` command refuses it, or when something fails at run time: an app that is not in `INSTALLED_APPS`, a viewset on a tenant-aware model without `TenantScopedMixin`, a frontend whose API client does not send `X-Tenant-ID`, a marker that says "frontend" when `frontend/` is gone. Each of these has its own message in its own place, and some have none.

This spec adds `django-octave doctor` (also callable as `check`): a **read-only** command that looks at a project's files, reports what is wrong or missing with a code, a severity and what to do about it, and exits with a status a script or CI can use. It never changes a file, never imports project code, never runs Django and never uses the network.

## Alignment with Product Vision

django-octave generates code that stays plain and editable, so projects drift from what the generator would write. A doctor makes the drift visible, in the same terms the generators use (apps, models, serializers, viewsets, tenancy, frontend, agents), and points at the command that fixes it. It is also the base that `upgrade-templates` (roadmap item 8) will need.

## Requirements

### Requirement 1: The command

**User Story:** As a developer, I want one command that tells me whether my project is in good shape.

#### Acceptance Criteria

1. WHEN `django-octave doctor` runs THEN the system SHALL inspect the project at `--path` (default `.`), print a report, and write **nothing**; `check` SHALL be accepted as the same command.
2. WHEN the path is not a django-octave project (no `apps/`, `config/settings/base.py` or `config/urls.py`) THEN the system SHALL report the missing layout parts as findings instead of stopping with one error, as far as it can.
3. The exit status SHALL be `0` when there are no findings of severity `error`, and `1` when there is at least one; `--strict` SHALL also make `warning` findings exit `1`. A usage error (bad path, bad option) SHALL exit `2`, as the other commands do.
4. The command SHALL NOT import or execute project code, SHALL NOT run `manage.py`, and SHALL NOT use the network; it reads files only.
5. The command SHALL be available in the CLI, the action layer as a read-only query (`check_project`) for the MCP server and `agent-schema`, with the same arguments, and SHALL be confined to the server's root there.

### Requirement 2: Findings

**User Story:** As a developer, I want each problem named, ranked and explained, so that I know what to do.

#### Acceptance Criteria

1. Every finding SHALL have a stable code (for example `apps.not-installed`), a severity (`error`, `warning` or `info`), the file or directory it is about (relative to the project), a one-line message, and a hint saying what to do (a command, or the file to edit).
2. `error` SHALL mean the project will break or is unsafe (an app that is not installed, a tenant-aware viewset without the mixin); `warning` SHALL mean it drifts from what the generator writes or something is likely missing; `info` SHALL mean a fact worth knowing that is often intentional (a model without a serializer).
3. WHEN a check cannot decide because a file has a shape it cannot read statically (for example `INSTALLED_APPS = DJANGO_APPS + LOCAL_APPS`) THEN the system SHALL report an `info` finding saying so and SHALL NOT report the checks that depend on it as failed.
4. The report SHALL group findings by area and print a one-line summary (counts per severity); WHEN there are no findings it SHALL say so.
5. `--json` SHALL print the same findings as JSON (code, severity, path, message, hint) and the summary, and nothing else on stdout.
6. Findings SHALL be ordered by area, then path, then code, so two runs on the same tree print the same report.

### Requirement 3: What it checks (first version)

**User Story:** As a developer, I want the checks that matter most, covering what the generators create.

#### Acceptance Criteria

1. **Layout**: `manage.py`, `apps/__init__.py`, `config/settings/base.py`, `config/urls.py` exist (`error`); `.octave.toml` is missing (`warning`, hint: marker backfill comes with `upgrade-templates`); `.octave.toml` is unreadable or from a newer django-octave (`error`).
2. **Apps**: for every `apps/<name>/` with an `__init__.py`: not listed in `INSTALLED_APPS` (`error`); its `urls.py` not included in `config/urls.py` (`warning`); `models.py`, `serializers.py`, `views.py`, `urls.py` missing (`warning`, hint names the command). For every `apps.<name>` entry of `INSTALLED_APPS` with no directory (`error`), and every `include("apps.<name>.urls")` whose module is missing (`error`).
3. **API parts**: a model class in `models.py` with no serializer, or a serializer with no viewset, is reported as `info` (hint: `add-serializer`, `add-viewset`).
4. **Multitenancy** (when the project has it): a viewset of a tenant-aware model that does not have `TenantScopedMixin` first among its bases (`error`); the legacy middleware layout from before `TenantScopedMixin` (`error`, hint: the upgrade steps in the multitenancy docs); a missing `apps/core/tenancy.py` (`error`).
5. **Frontend** (when `frontend/` exists or the marker says so): the marker and the files disagree (`warning`); `src/lib/` has an older library version than this django-octave ships (`warning`, same wording as the existing library warning); in a multitenancy project the API client does not send `X-Tenant-ID` or `apps/users/auth_api.py` has no `TenantListView` (`warning`, hint: `add-frontend --force`).
6. **Celery**: the marker says Celery but `config/celery.py` is missing, or the files exist and the marker says no (`warning`).
7. **Agents**: an agent recorded in the marker whose files are missing (`warning`, hint: `agent-install --target …`).
8. Each check SHALL have a test with a project that triggers it and one that does not, and a project freshly generated by `new` (with every option combination used in the tests) SHALL produce **no** `error` and no `warning`.

### Requirement 4: Honest limits

**User Story:** As a maintainer, I want the doctor to say what it does not check, so that "no findings" is not read as "no bugs".

#### Acceptance Criteria

1. The report SHALL end with a one-line note that it checks structure by reading files and does not run Django, the tests or the migrations (`manage.py check`, `makemigrations --check` and `pytest` stay the way to do that).
2. The documentation SHALL list every check with its code, severity and hint, and SHALL say that a clean report is not a guarantee.
3. A finding SHALL NEVER be raised from a guess about a file the doctor could not parse; an unparsable Python file SHALL be one `warning` (`file.unparsable`) and SHALL NOT stop the other checks.

### Requirement 5: Documentation and verification

**User Story:** As a user, I want to find the command and trust it.

#### Acceptance Criteria

1. `docs/commands/doctor.md`, the commands index, the skill command reference (generated), the agents overview mention and the roadmap SHALL describe the command; the roadmap SHALL mark item 7 done and leave a fix mode (`doctor --fix`) and the marker backfill as items of their own.
2. Tests SHALL cover: each check on and off; the exit codes with and without `--strict`; `--json`; read-only behaviour (the tree is byte-identical afterwards); a fresh project of every option combination is clean; a project with several problems reports all of them; a file that does not parse; the MCP tool and its confinement; CLI/action parity and the help and schema snapshots.
3. The doctor SHALL run on the projects the e2e tests already generate, and report no `error`.

## Non-Functional Requirements

### Code Architecture and Modularity
- One small function per check returning findings, registered in one list, so a check is added by adding a function and a test.
- Reuse the existing readers (`detect_project`, `read_marker`, the libcst helpers `sequence_strings` and `find_sequence`, the model and API discovery used by `inspect_project`); no second parser.

### Performance
- A project of a few hundred files is checked in well under a second; no check reads a file more than needed.

### Security
- Read-only; never executes project code; paths are confined to the project (and to the MCP root); symlinks that leave the project are not followed.

### Usability
- The default output fits a terminal, reads top to bottom (errors first within an area) and every finding has a next step.

## Out of Scope
- `doctor --fix` and any other writing mode.
- Backfilling `.octave.toml` into old projects, and `upgrade-templates`.
- Running `manage.py check`, the tests or the migrations.
- Checks of third-party packages, Docker, deployment settings or secrets.
