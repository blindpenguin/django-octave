# Requirements Document

## Introduction

Six places build the same Jinja environment by hand: `rendering/engine.py`, `rendering/app_writer.py`, `rendering/text.py`, `frontend_gen/setup.py`, `frontend_gen/crud_pages.py` and `frontend_gen/django_patch.py`. Five are identical apart from the template directory. The sixth, `django_patch.py`, leaves out the `autoescape` argument. No code in the package uses `from_string`, so autoescaping is off in all six in practice.

This spec replaces the six constructions with one function, `make_environment(root)`. It is a refactor: no generated file changes. It follows from item 19 of `docs/roadmap.md` (a follow-up of `test-gen-templates`) and corrects that item, which named three places, not six.

## Alignment with Product Vision

`product.md` asks for predictable output. One definition of the template settings means a change such as a new filter or a different whitespace rule is made once, and every generated file gets it.

## Requirements

### Requirement 1 — One environment factory

**User Story:** As a maintainer, I want one function that builds the template environment, so that the settings are written once.

#### Acceptance Criteria

1. WHEN the refactor is complete THEN `rendering/` SHALL contain one function, `make_environment(root: Path) -> Environment`, and it SHALL be the only place in `src/django_octave/` that calls `Environment(`.
2. WHEN `make_environment` builds an environment THEN it SHALL use a file system loader on `root`, `StrictUndefined`, `keep_trailing_newline`, `trim_blocks`, `lstrip_blocks` and no autoescaping, exactly as five of the six places do today.
3. IF `root` is not a directory THEN `make_environment` SHALL raise `FileNotFoundError` naming the directory, as the existing wrappers do.

### Requirement 2 — Callers use it and keep their interfaces

**User Story:** As a maintainer, I want the six callers to use the factory without changing their public names, so that nothing else has to move.

#### Acceptance Criteria

1. WHEN `create_environment`, `create_frontend_environment` and `create_crud_environment` are used by other modules or tests THEN they SHALL keep their names and return type, and call `make_environment` with their own template directory.
2. WHEN `render_auth_api` (in `django_patch.py`) and the app writer render a template THEN they SHALL get their environment from `make_environment`.
3. WHEN `render_text` needs an environment THEN it SHALL keep its per-directory cache, and build the environment with `make_environment`.

### Requirement 3 — Output is unchanged

**User Story:** As a user of the generator, I want nothing to change, so that I can ignore this refactor.

#### Acceptance Criteria

1. WHEN the full test suite runs THEN it SHALL pass with no test weakened, including the 25 golden files from `test-gen-templates`.
2. WHEN `new`, `add`, `add-frontend` and `add-frontend-crud` run against the same inputs as before THEN the generated files SHALL be byte-identical; this is checked by a before and after comparison of generated trees for a project with and without Docker, multitenancy, a frontend, CRUD pages and a locale.
3. WHEN `render_auth_api` is called THEN its result SHALL equal the result before the change, for both values of `use_multitenancy`.

### Requirement 4 — A guard against a seventh copy

**User Story:** As a maintainer, I want a test that fails when someone builds another environment by hand, so that the copies do not come back.

#### Acceptance Criteria

1. WHEN the test suite runs THEN a test SHALL fail if any module under `src/django_octave/` other than the factory's own module calls `Environment(`.
2. WHEN `make_environment` is tested THEN tests SHALL cover the settings in 1.2 (strict undefined variables, preserved trailing newline, block-tag whitespace) and the error in 1.3.

## Non-Functional Requirements

### Code Architecture and Modularity
- **Single Responsibility Principle**: the factory only builds an environment; the callers decide which directory and what to render.
- **Dependency Management**: `rendering/` may be imported by `frontend_gen/` (it already is, for context types); the factory module SHALL NOT import from `frontend_gen/` or any generator.
- **Clear Interfaces**: one function, one argument.

### Performance
- No measurable change. Environments are built as often as before; the cache in `render_text` stays.

### Security
- No change. No template string is built from user input, and no new loader or extension is added.

### Reliability
- A missing template directory raises before any file is written, as today.

### Usability
- No change visible to a user of the CLI, the MCP server or the generated project.
