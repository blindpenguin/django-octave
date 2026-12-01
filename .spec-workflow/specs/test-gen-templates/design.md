# Design Document

## Overview

`api_parts/test_gen.py` mixes two jobs: deciding what to generate (which fields get which factory line, whether the viewset is owner-scoped, tenant-aware or open to anonymous users) and holding the text of eight generated files. The text moves into Jinja templates under `src/django_octave/templates/tests/`. The decisions stay in Python and reach the templates as plain values. Output is byte-identical, proved by golden files taken from the current code before anything moves.

## Steering Document Alignment

### Technical Standards (tech.md)
Jinja2 is already a runtime dependency and is how every other generated file is produced. Ruff excludes `src/django_octave/templates`, so `.j2` files are not linted as Python. No new dependency.

### Project Structure (structure.md)
Templates live under `src/django_octave/templates/`, rendering helpers under `rendering/`, tests mirror the package (`tests/api_parts/`).

## Code Reuse Analysis

### Existing Components to Leverage
- **`rendering/engine.py` and `rendering/app_writer.py`**: both build an `Environment` with the same settings (`StrictUndefined`, no autoescape, `keep_trailing_newline`, `trim_blocks`, `lstrip_blocks`). The new helper uses the same settings.
- **`templates/app/*.j2`**: the existing convention for a generated Python file as a template.
- **`tests/agent_assets/test_wheel_contents.py`**: the pattern for checking that data files end up in the built wheel.
- **Existing tests** `tests/api_parts/test_test_gen.py`, `test_test_gen_polish.py`, `test_test_gen_owner.py`: stay as they are and keep passing; they are a second check next to the goldens.

### Integration Points
- `commands/add_test.py`, `add_model` and the `new` flow call `write_tests`, `build_*_source` and `ensure_test_fixtures`. Their names and signatures do not change.

## Architecture

```mermaid
graph TD
    W[write_tests] --> D[decisions in Python:<br/>field lines, owner kw,<br/>anonymous, tenant]
    D --> R[render_text name, **values]
    R --> E[shared Jinja Environment<br/>templates/tests/*.j2]
    E --> S[str, same bytes as before]
    S --> F[format_written_python]
```

### Modular Design Principles
- **Single File Responsibility**: `test_gen.py` decides and writes; `.j2` files hold text; `rendering/text.py` renders.
- **Utility Modularity**: one render function, no per-module environments.

## Components and Interfaces

### `rendering/text.py` (new, about 25 lines)
- **Purpose:** render one named template from `templates/tests/` to a string.
- **Interface:** `render_text(name: str, **values: object) -> str`. It builds the environment once (`functools.cache`) with the settings above.
- **Reuses:** the environment settings of `rendering/engine.py`. It does not edit `engine.py` or `app_writer.py`; making those two use the same factory is a possible follow-up, not part of this spec (no drive-by refactors).
- **Errors:** a missing template or an undefined variable raises (`TemplateNotFound`, `UndefinedError`); nothing is written partially, because rendering happens before any file is written.

### Templates (new), in `src/django_octave/templates/tests/`

| Template | Replaces | Variables |
|---|---|---|
| `model_factory.py.j2` | `build_model_factory_source` text | `app_name`, `model_name`, `factory_name`, `needs_user`, `field_lines` (list of strings, tenant line first when present) |
| `tenant_factory.py.j2` | `build_tenant_factory_source` | none |
| `user_factory.py.j2` | `build_user_factory_source` | none |
| `api_test.py.j2` | `_build_api_test_source`, the import patching in `build_api_test_source`, and `_owner_tests_source` | `app_name`, `model_name`, `snake`, `stem`, `factory_name`, `tenant_aware`, `anonymous_list_ok`, `owner_field`, `owner_kw`, plus the derived `factory_call`, `mine`, `theirs`, `client`, `manager`, `args`, `other_args` |
| `model_test.py.j2` | `build_model_test_source` | `app_name`, `model_name`, `stem`, `factory_name`, `snake` |
| `conftest_base.py.j2` | the `"""Pytest configuration."""` skeleton in `ensure_test_fixtures` | none |
| `conftest_fixtures.py.j2` | `_FIXTURE_BLOCK` | none |
| `conftest_tenant_fixtures.py.j2` | `_TENANT_FIXTURE_BLOCK` | none |

Points that need care:

1. **Literal braces.** The generated tests contain `{...}` (for example `kwargs={"pk": obj.pk}` and `{status.HTTP_401_UNAUTHORIZED, ...}`). In a template those lines are wrapped in `{% raw %}…{% endraw %}`, so no `{{ "{" }}` noise. Values that already contain braces (the factory lines such as `factory.Sequence(lambda n: f"name-{n}")`) are passed as variables and are not re-parsed by Jinja.
2. **One API template, not two.** Today there are two near-copies (tenant-aware and plain) plus a string-patching step for the owner case (`replace("import pytest\n", "import factory\nimport pytest\n")` and so on). The template has one import block with `{% if owner_field %}` lines in the same order the patched output has now, and `{% if tenant_aware %}` for the tenant tests. The owner tests are an `{% if owner_field %}` section at the end. The `assert marker in source` disappears with the patching.
3. **Whitespace.** The goldens, not reasoning, decide the blank lines. The current output has two blank lines between some blocks and one or two in others (for example after `{list_anon}`); the template reproduces whatever the goldens say, using `-` whitespace control only where needed.
4. **`_field_factory_line`, `_owner_factory_kw`, `detect_viewset_allows_anonymous`** stay in Python. They compute values.
5. The branch that does `lines.insert(0, tenant = ...)` and the `pass` fallback for an empty factory become `field_lines` plus `{% if field_lines %}…{% else %}    pass{% endif %}`.

### `api_parts/test_gen.py` (changed)
- Each `build_*_source` becomes: compute the values, call `render_text`, return the string. Public names, keyword arguments and return type stay the same. `_build_api_test_source`, `_owner_tests_source`, `_FIXTURE_BLOCK` and `_TENANT_FIXTURE_BLOCK` are removed.
- `ensure_test_fixtures` keeps its logic (what is missing, what is appended) and reads its text from the three conftest templates.
- Expected size: about 685 lines down to about 330.

## Data Models

No new data model. The template values are plain `str`, `bool` and `list[str]`.

## Golden tests (new)

- **Where:** `tests/api_parts/golden/<case>.txt`, read by `tests/api_parts/test_test_gen_golden.py`.
- **Cases** (each is a call with fixed arguments and a fixed `ModelFieldInfo`):
  - model factory: no fields; every field kind handled by `_field_factory_line` (char, slug, email, text, bool, the integer family, uuid, the date family, decimal, float, unknown, omitted types, `m2m`); FK to a User; FK to another app; FK with no resolvable target (the TODO branch); tenant-aware;
  - tenant factory; user factory;
  - API test: plain; anonymous list allowed; tenant-aware; owner-scoped (plain); owner-scoped and tenant-aware; owner keyword without owner scoping; tenant-aware with an owner keyword;
  - model test;
  - `ensure_test_fixtures`: no `conftest.py`, an existing one without `pytest` imported, one that already has the fixtures, with and without multitenancy.
- **How they are made:** a throwaway script (kept out of the repository) calls the *unmodified* builders and writes the files; they are committed in a commit of their own (`test(add-test): record the generated test text`) before the refactor commit. The test then asserts equality, so any later change to generated text shows up as a golden diff to review.
- **Not covered by goldens:** the ruff pass in `write_tests` (`format_written_python`); it is unchanged and covered by the existing tests and the e2e suite.

## Error Handling

### Error Scenarios
1. **Template missing from the wheel**
   - **Handling:** `TemplateNotFound` at first use.
   - **Prevention:** a wheel test asserts every file in `templates/tests/` is in the built wheel.
   - **User Impact:** none if the test passes.
2. **Undefined variable in a template**
   - **Handling:** `StrictUndefined` raises before any file is written.
   - **User Impact:** none; caught by the golden tests.

## Testing Strategy

### Unit Testing
- The golden test above, plus the existing `test_test_gen*.py` tests unchanged.
- A small test for `render_text`: unknown template raises, missing variable raises.

### Integration Testing
- Existing `add-test` and `add-model` command tests, and `tests/test_workflows.py`.
- The wheel-contents test is extended to list the new templates.

### End-to-End Testing
- `OCTAVE_E2E=1`: the generated project's own tests, which include the generated API tests, must still pass.

## Order of work

1. Goldens from the unmodified code, own commit.
2. `render_text` and its test.
3. Move the simple templates (tenant, user, model test, conftest blocks); goldens stay green.
4. Move the model factory.
5. Move the API test template (the hard one); goldens stay green.
6. Wheel test, size check, update audit item 6 and the roadmap.

Each step is a separate commit with the goldens green, so a failure points at one template.
