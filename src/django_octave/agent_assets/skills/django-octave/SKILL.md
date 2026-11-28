---
name: django-octave
description: Generate and extend Django REST API projects with django-octave. Use it to create a project, add apps, models, serializers, viewsets, permissions, custom actions, admin classes, tests, Celery tasks or a Vue frontend, and to inspect what a generated project contains. Applies to projects created by django-octave (they contain a .octave.toml file) and to starting a new one.
---

# django-octave

django-octave is an opinionated generator for Django REST API projects: Django, DRF, drf-spectacular, JWT auth, pytest, Ruff and uv. Use its generators instead of writing the same boilerplate by hand, so new code matches what the rest of the project expects.

## Call it in one of two ways

**1. As tools (preferred).** If tools such as `add_model` and `inspect_project` are available (django-octave's MCP server), use them. Every tool that writes files **previews by default** (`dry_run` is true) and returns the files it would create or change, with a diff for each changed file. Pass `dry_run=false` to write. The `path` argument names the project directory, relative to the root the server was started in.

**2. As a command.** Otherwise run the CLI. `uvx django-octave <command> ...` works anywhere; inside a project that has django-octave as a dependency, `uv run django-octave <command> ...` works too. Add `--dry-run` to preview, then run the same command without it to write. A command prompts when a required value is missing and you have no terminal, so pass every option (it stops with exit code 2 otherwise). The table below gives each tool's command: `add_model` is `add-model`, `new_project` is `new`, `add_app` is `add`.

## Work in this order

1. **Look first.** Call `inspect_project` (or read `.octave.toml` and the `apps/` folder) to see the apps, models and options. Call `list_field_types` (or read [references/fields.md](references/fields.md)) for the field syntax.
2. **Preview.** Run the generator as a preview and read what it would change.
3. **Write.** Repeat with `dry_run=false` (CLI: without `--dry-run`).
4. **Follow up.** The result lists `next_steps` (CLI: the printed "Next steps"). They are commands for you or the user to run, such as `makemigrations` and `migrate`, then the project's tests with `uv run pytest`. The generators never run them.

Frontend texts are translated: every user-facing text lives in `frontend/src/locales/*.json` and is shown with `t('key')`. Add new texts to those files, not as literal text in a component. `new` and `add_frontend` take `locale` (for example `en,de`).

A generated project is a uv project. Run its Python through uv (`uv run python manage.py check`, `uv run pytest`, `uv add <package>`), never the bare `python`, `pip` or `pytest`: the system Python does not have the project's packages. To start the project, run `uv run python scripts/dev.py`: it does the missing setup (`.env`, migrations, frontend packages) and starts the API and, if there is one, the frontend.

## Commands

<!-- generated:commands -->
| Tool | CLI command | Use it to |
|---|---|---|
| `add_action` | `django-octave add-action` | Add a DRF @action stub to an existing ModelViewSet. |
| `add_admin` | `django-octave add-admin` | Create or refresh a Django ModelAdmin for an existing model. |
| `add_app` | `django-octave add` | Add a domain app with DRF API stubs under apps/. |
| `add_celery` | `django-octave add-celery` | Configure Celery, Redis broker settings, and optional Compose services. |
| `add_frontend` | `django-octave add-frontend` | Scaffold a Vue 3 + Vite + Nuxt UI frontend wired to JWT auth. |
| `add_frontend_crud` | `django-octave add-frontend-crud` | Generate list/detail/create/edit Vue pages for a DRF ModelViewSet. |
| `add_model` | `django-octave add-model` | Add a Django model with fields and keep API stubs in sync. |
| `add_permission` | `django-octave add-permission` | Create or refresh a DRF BasePermission subclass in permissions.py. |
| `add_serializer` | `django-octave add-serializer` | Create or refresh a DRF ModelSerializer for an existing model. |
| `add_task` | `django-octave add-task` | Create or refresh a Celery shared_task in apps/<app>/tasks.py. |
| `add_test` | `django-octave add-test` | Create factory-boy factory and pytest stubs for a model. |
| `add_viewset` | `django-octave add-viewset` | Create or refresh a DRF ModelViewSet and ensure router registration. |
| `check_project` | none | Check a generated project's structure by reading its files: layout, INSTALLED_APPS and URLs, API parts, multitenancy, the frontend and recorded agents. Each finding has a code, a severity (error, warning, info), a path, a message and a hint. Changes nothing, runs no project code. |
| `inspect_project` | none | Describe a django-octave project: the generator version and options recorded in .octave.toml, whether it has multitenancy, a frontend and Celery, and each app with its models, fields and relations. Changes nothing. |
| `list_field_types` | none | List the field types and options accepted in model field declarations (name:type[:options]), with an example of each. |
| `new_project` | `django-octave new` | Create a production-ready Django REST API project. |
<!-- /generated:commands -->

Every argument, default and CLI flag: [references/commands.md](references/commands.md).

## Rules that prevent mistakes

- **Do not overwrite by habit.** If something already exists, the generator stops and says so. `force=true` (CLI `--force`) replaces it, so preview first and read the diff.
- **`.octave.toml` describes the project.** It records the django-octave version that generated it and the options chosen (database, Docker, multitenancy, and whether the frontend and Celery are set up). Commit it. A command refuses a project generated by a newer django-octave than the one running.
- **Some choices are final.** Docker and multitenancy are chosen when the project is created and cannot be added to an existing project.
- **Fields use one syntax:** `name:type[:option=value]`, for example `title:char:max=200` or `author:fk:to=Author`. Relations (`fk`, `o2o`, `m2m`) need `to=`. The types are <!-- generated:field-types -->`char`, `text`, `int`, `bool`, `decimal`, `date`, `datetime`, `email`, `url`, `slug`, `uuid`, `fk`, `o2o`, `m2m`<!-- /generated:field-types -->. See [references/fields.md](references/fields.md) for options and examples.
- **`add_model` keeps related files in step.** It also updates the serializer, admin, viewset and router for the model, so do not run those generators for a new model unless you want different options.
- **Names:** apps are snake_case (`catalog`); models and permission classes are PascalCase (`Product`, `IsOwner`).

## Example

Create a project, add an app, then add a model, as commands:

```bash
uvx django-octave new shop -d sqlite --no-docker --no-multitenancy --no-frontend
cd shop
uvx django-octave add catalog
uvx django-octave add-model catalog Product --fields title:char:max=200,price:decimal,active:bool:default=true --dry-run
uvx django-octave add-model catalog Product --fields title:char:max=200,price:decimal,active:bool:default=true
```

With tools, the same steps are `new_project`, `add_app` and `add_model`; call each once with the default preview, read the result, then call it again with `dry_run=false`.

## Smaller models

This is a recommendation, not a measured result: a model that follows free-form command-line flags less reliably usually does better with the tools, because their schemas fix the argument names and types. If you can choose, use the tools, preview every call, and make one change per call.
