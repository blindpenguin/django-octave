# Design Document

## Overview

A new module `rendering/environment.py` holds `make_environment(root)`. The six places that build a Jinja environment call it. Public wrappers keep their names. A guard test keeps the count of `Environment(` calls at one.

## Steering Document Alignment

### Technical Standards (tech.md)
Jinja2 is already a runtime dependency. No new dependency, loader or extension.

### Project Structure (structure.md)
`rendering/` is documented as the home of the Jinja environment, context and writers. The factory belongs there.

## Code Reuse Analysis

### Existing Components to Leverage
- **`create_environment`, `create_frontend_environment`, `create_crud_environment`**: stay as wrappers that check their own directory and call the factory, so `rendering/writer.py`, `frontend_gen/setup.py` and `frontend_gen/crud_pages.py` do not change.
- **`render_text`'s per-directory cache**: stays in `rendering/text.py`; only the construction inside it is replaced.
- **Golden files from `test-gen-templates`**: already pin the text of generated tests.

### Integration Points
- `rendering/writer.py` (project render), `rendering/app_writer.py` (app render), `frontend_gen/setup.py`, `frontend_gen/crud_pages.py`, `frontend_gen/django_patch.py` (`render_auth_api`), `rendering/text.py`.

## Architecture

```mermaid
graph TD
    F[rendering/environment.py<br/>make_environment root] --> E[engine.create_environment]
    F --> A[app_writer.render_app]
    F --> T[text._environment cached]
    F --> S[frontend_gen.setup]
    F --> C[frontend_gen.crud_pages]
    F --> D[django_patch.render_auth_api]
```

### Modular Design Principles
- **Single File Responsibility**: the factory builds an environment and nothing else.
- **Dependency direction**: `rendering/environment.py` imports only `jinja2` and `pathlib`. It does not import any generator, so there is no cycle.

## Components and Interfaces

### `rendering/environment.py` (new, about 20 lines)
- **Interface:** `make_environment(root: Path) -> Environment`.
- **Behaviour:** raises `FileNotFoundError(f"Template directory missing: {root}")` if `root` is not a directory; otherwise returns an environment with `FileSystemLoader(root)`, `StrictUndefined`, `autoescape=select_autoescape(enabled_extensions=())`, `keep_trailing_newline=True`, `trim_blocks=True`, `lstrip_blocks=True`. These are the settings of five of the six current copies.
- **Not cached.** Callers that built an environment per call keep doing so; `render_text` keeps its own cache.

### Callers

| Caller | Change |
|---|---|
| `rendering/engine.py` `create_environment` | keeps its signature and its own directory check message; body becomes `return make_environment(TEMPLATES_ROOT)` |
| `frontend_gen/setup.py` `create_frontend_environment` | same, with `FRONTEND_TEMPLATES_ROOT` |
| `frontend_gen/crud_pages.py` `create_crud_environment` | same, with `CRUD_TEMPLATES_ROOT` |
| `rendering/app_writer.py` `render_app` | the inline `Environment(...)` becomes `make_environment(APP_TEMPLATES_ROOT)`; the existing directory check stays |
| `rendering/text.py` `_environment` | body becomes `return make_environment(root)`; `functools.cache` stays |
| `frontend_gen/django_patch.py` `render_auth_api` | becomes `make_environment(AUTH_API_TEMPLATES)` |

Each wrapper keeps its own existing error message for a missing directory (they differ slightly), so the factory's check is a second line of defence, not a change in what users see. Imports of `Environment`, `FileSystemLoader`, `StrictUndefined` and `select_autoescape` that become unused are removed from each file.

### The one behavioural difference, and why it is none
`django_patch.py` today passes no `autoescape`. Jinja's default is off. With `select_autoescape(enabled_extensions=())`, a template loaded by name (`auth_api.py.j2`) is also not escaped, because no extension is enabled and the default for named templates is off. The two would differ only for `from_string`, which no code in the package uses (checked by search). A before and after comparison of `render_auth_api` for both multitenancy values confirms it.

## Data Models

None.

## Error Handling

### Error Scenarios
1. **Template directory missing**
   - **Handling:** the wrapper or `render_app` raises its current message first; the factory raises `FileNotFoundError` naming the directory if reached directly.
   - **User Impact:** none; the messages users can see do not change.
2. **Undefined variable in a template**
   - **Handling:** `StrictUndefined`, as before.

## Testing Strategy

### Unit Testing
- `tests/rendering/test_environment.py`: strict undefined raises; trailing newline kept; a block tag on its own line leaves no blank line; a missing directory raises `FileNotFoundError` naming it.
- Guard test in the same file: walk `src/django_octave/**/*.py` with `ast`, find calls to a name or attribute `Environment`, and assert the only module containing one is `rendering/environment.py`. A real parse, not a text search, so a comment or docstring does not trip it.

### Integration Testing
- The existing suite, including `tests/test_workflows.py`, the project, frontend and CRUD render tests, and the 25 golden files.

### Output comparison (Requirement 3.2)
- A throwaway script in the scratchpad generates trees with the commit before the change and the commit after it, for these argument sets: plain; Docker; multitenancy; frontend; frontend with CRUD and `--locale en,de`; Docker, multitenancy, frontend and CRUD together. It compares the trees with `diff -r`, ignoring only the random secret values that `new` writes. The script is not committed; its result is recorded in the implementation log.
- `render_auth_api` is compared directly for both values of `use_multitenancy`.

## Order of work

1. Add the factory and its tests, including the guard test marked as expected to fail until the callers are moved.
2. Move the six callers, one commit for the `rendering/` ones and one for `frontend_gen/`.
3. Turn the guard test on, run the suite and the output comparison.
4. Update the roadmap (item 19: six places, done).
