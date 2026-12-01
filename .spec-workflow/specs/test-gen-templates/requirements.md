# Requirements Document

## Introduction

Item 6 of section 3 of `docs/code-audit-2026-11-23.md` ("Large modules") says that `api_parts/test_gen.py` (685 lines), `models_gen/cst_util.py` (600), `celery_gen/task_gen.py` (345), `api_parts/serializer_gen.py` (348) and `api_parts/viewset_gen.py` (387) build source with string concatenation and f-strings, and that moving more of it to Jinja or libcst would shrink the modules and make the output reviewable.

Reading the five modules shows that the finding fits one of them well:

- **`test_gen.py`** is mostly literal Python (factory modules, API test modules, model tests, `conftest` fixtures) inside f-strings, with doubled braces (`{{`, `}}`) and branches for tenant, owner and anonymous access. Roughly 400 of its lines are text. This is the case the audit describes.
- **`serializer_gen.py`, `viewset_gen.py` and `task_gen.py`** each build one small class or header from an f-string. The rest of each file is validation, merging and ordering logic, which a template does not replace.
- **`cst_util.py`** already uses libcst. Its size comes from edit logic, not from string building, so templates do not apply.

This spec therefore moves the generated **test and factory text** out of `test_gen.py` into Jinja templates, and leaves the other four modules unchanged. It does not change any generated output.

## Alignment with Product Vision

`product.md` favours output a developer can read and trust. A template that looks like the file it produces can be reviewed by reading it; an f-string with escaped braces cannot. It also puts the test stubs on the same mechanism as every other generated file (`templates/`), and `AUTH_API_MODULE` was moved the same way (`harden-generated-project`).

## Requirements

### Requirement 1 — Golden output captured before any change

**User Story:** As a maintainer, I want the current output of every test-gen builder recorded first, so that I can show the refactor changed nothing.

#### Acceptance Criteria

1. BEFORE any code moves THEN the test suite SHALL contain golden files (or inline snapshots) for each public builder, taken from the current code: `build_model_factory_source`, `build_tenant_factory_source`, `build_user_factory_source`, `build_api_test_source`, `build_model_test_source` and `ensure_test_fixtures`.
2. WHEN the golden cases are chosen THEN they SHALL cover every branch: plain, tenant-aware, owner-scoped, tenant and owner together, anonymous list allowed and denied, and each field kind that `_field_factory_line` handles.
3. WHEN the goldens are taken THEN they SHALL be generated from the unmodified code and committed in their own commit, before the refactor commit.

### Requirement 2 — Test and factory text lives in templates

**User Story:** As a maintainer, I want the text of generated tests and factories in Jinja templates, so that I can read and review it as the file it produces.

#### Acceptance Criteria

1. WHEN the refactor is complete THEN the factory, API test, model test and `conftest` fixture text SHALL be rendered from `.j2` files under `src/django_octave/templates/`, and `test_gen.py` SHALL contain no multi-line Python source in string literals.
2. WHEN a template needs a branch (tenant, owner, anonymous) THEN it SHALL use Jinja conditionals, not several near-copies of the same template.
3. WHEN the templates are rendered THEN they SHALL use the shared environment settings (`StrictUndefined`, no autoescape, `keep_trailing_newline`, `trim_blocks`, `lstrip_blocks`) from `rendering/`, so an undefined variable is an error.
4. WHEN the wheel is built THEN the new templates SHALL be included in it (checked the way the existing templates are).

### Requirement 3 — Output is byte-identical

**User Story:** As a user of the generator, I want nothing to change, so that I can ignore this refactor.

#### Acceptance Criteria

1. WHEN every golden case is rendered after the refactor THEN the result SHALL equal the golden text byte for byte, with the same blank-line and trailing-newline behaviour.
2. WHEN `add-test` runs with `--force` or on an existing file THEN it SHALL behave as before, including `ensure_test_fixtures` leaving an existing `conftest.py` unchanged where it does today.
3. WHEN the full test suite runs THEN it SHALL pass with no test weakened. Tests may be added or moved.
4. WHEN the opt-in end-to-end suite runs (`OCTAVE_E2E=1`) THEN the generated tests SHALL still pass inside a generated project.

### Requirement 4 — Logic stays in Python

**User Story:** As a maintainer, I want only text in the templates and decisions in Python, so that the templates stay simple.

#### Acceptance Criteria

1. WHEN a value needs computing (the factory line for a field, the owner keyword, the viewset's anonymous access) THEN Python SHALL compute it and pass it to the template as a plain value or list.
2. WHEN the public function names and signatures of `test_gen.py` are used by other modules or tests THEN they SHALL stay unchanged.

### Requirement 5 — The other four modules are left alone, with the reason written down

**User Story:** As a maintainer, I want the audit item closed honestly, so that nobody later wonders why `cst_util` is still 600 lines.

#### Acceptance Criteria

1. WHEN this spec is done THEN `docs/code-audit-2026-11-23.md` item 6 SHALL be updated to say what was moved (`test_gen`) and why `cst_util`, `serializer_gen`, `viewset_gen` and `task_gen` were not (logic, not text), with the line counts before and after.
2. WHEN a single builder in those modules is found to be mostly text THEN it MAY be listed as a follow-up, but SHALL NOT be changed in this spec.

## Non-Functional Requirements

### Code Architecture and Modularity
- **Single Responsibility Principle**: `test_gen.py` decides what to generate and writes files; templates hold the text.
- **Modular Design**: rendering goes through one small helper, shared with the existing template code where possible, not a new Jinja environment per module.
- **Dependency Management**: no new runtime dependency (Jinja2 is already one).
- **Clear Interfaces**: builders keep their current names, keyword arguments and return type (`str`).

### Performance
- No measurable change to command run time.

### Security
- Names that reach a template (app, model, field names) SHALL still come from the validated values the builders receive today; the refactor SHALL NOT add a path from raw user input into a template.

### Reliability
- Rendering failures (a missing template, an undefined variable) SHALL raise an error, never produce partial output.

### Usability
- No change visible to a user of the CLI, the MCP server or the generated project.
