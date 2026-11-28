# new

Create a production-ready Django REST API project.

## Examples

```bash
uv run django-octave new
```

```bash
uv run django-octave new myapi \
  --database sqlite \
  --no-docker \
  --no-multitenancy
```

```bash
uv run django-octave new myapi \
  -d postgres \
  --docker \
  --no-multitenancy \
  --frontend \
  --no-register \
  --no-crud \
  --celery \
  --path ~/Projects
```

## Important options

| Option | Default / notes |
|--------|-----------------|
| `NAME` | Project name (prompted if omitted): 1-64 letters, digits, spaces, `.`, `-`, `_`, starting with a letter or digit. The directory is its ASCII slug (`My Shop` → `my_shop`); a name without any ASCII letter or digit cannot produce one. See [Security](../concepts/security.md#project-names) |
| `--database` / `-d` | `sqlite`, `postgres`, or `mariadb` |
| `--docker` / `--no-docker` | Include Docker artifacts |
| `--multitenancy` / `--no-multitenancy` | Row-level tenancy (create-time only) |
| `--frontend` / `--no-frontend` | Vue + Nuxt UI SPA under `frontend/` |
| `--register` / `--no-register` | With frontend: signup page + API (prompted if omitted) |
| `--crud` / `--no-crud` | With frontend: Vue CRUD for all ModelViewSets (prompted if omitted) |
| `--form-mode page\|modal` | With `--crud`: where create and edit open (default `page`; `modal` = a dialog). See [Forms in a dialog](add-frontend-crud.md#forms-in-a-dialog) |
| `--locale CODES` | Languages, comma-separated, the first is the fallback (default `en`). The frontend gets a locale file per language and Django gets `LANGUAGES` and the locale middleware. See [Translation](../concepts/i18n.md) |
| `--celery` / `--no-celery` | Run Celery setup after create (default: **off**) |
| `--agent TARGET` | Set up an AI coding agent in the project, as [`agent-install`](agent-install.md) does. Repeatable (`--agent claude --agent codex`); an alias and its target count once. Default: none. In a terminal, `new` asks when the option is omitted. See [Agents from the start](#agents-from-the-start) |
| `--agent-server-command` | With `--agent`: the command that starts the MCP server (default as in `agent-install`) |
| `--path` | Parent directory (default: `.`) |
| `--force` | Generate into a non-empty directory: generated files are **overwritten**, everything else is **kept** (see below) |

## Existing directories and `--force`

- Target missing or empty: the project is created there.
- Target not empty: refused, unless `--force` is given.
- With `--force`, each generated file is written over the file at the same path. Files that are not part of the generated tree (your own apps, notes, `.git/`) are never touched or deleted. The command prints how many files it overwrote.
- Nothing is written if any path it would write is a symbolic link (or goes through one), or if a directory sits where a file belongs. The error names the path.

Unrelated edits to generated files (for example your own `config/settings/base.py`) **are** overwritten, so commit first.

## Agents from the start

```bash
uv run django-octave new myapi -d sqlite --no-docker --no-multitenancy --no-frontend \
  --agent claude --agent codex
```

The agents are set up **after** the project (and its frontend, CRUD and Celery steps) exists, with the same targets, files and rules as [`agent-install`](agent-install.md), so the MCP server entry and the skill are in the first commit.

- Without `--agent`, nothing changes: no agent file is written and no question is asked in a script. In an interactive terminal, `new` asks once, after the other questions; an empty answer means none.
- Only files inside the new project are written. User-level files (for example for Vibe or LM Studio) are never written from `new`; the targets show the same hand-over notes as `agent-install` without `--user-config`.
- An unknown target or an empty `--agent-server-command` is refused before anything is written.
- If an agent cannot be set up (for example a file in the directory is yours and not django-octave's, with `--force`), the project and the other steps stay, the command reports `Agent setup failed: …` and exits with an error. `--force` is not passed on to the agents; run `agent-install --force` yourself if you want it.
- The agents are recorded in `.octave.toml` (`[agents]`, `targets`), and `agent-install` adds to that record later. `inspect_project` reports it. Nothing else reads it yet.
- While the default server command is used, the output says that it installs `django-octave[mcp]` from PyPI, where the package may not be published yet. Pass `--agent-server-command` to use your own, for example `uvx --from /path/to/django-octave[mcp] django-octave-mcp`.

!!! note "Not tried with a real agent"
    The generated files are tested, but no agent session has been connected to a project made this way.

## What it writes

A full project tree: `config/`, `apps/core`, `apps/users`, settings, pytest/Ruff/`uv` tooling, empty `staticfiles/` for WhiteNoise, optional Docker Compose files, and `scripts/dev.py` ([start script](../concepts/dev-start.md)). Local settings enable WhiteNoise finders so `runserver` / pytest work without an immediate `collectstatic`.

## Next steps

- [First project](../getting-started/first-project.md)
- [add](add.md) — domain app
- [add-frontend](add-frontend.md) — Vue + Nuxt UI SPA (also via `--frontend`)
- [add-frontend-crud](add-frontend-crud.md) — per-model CRUD (also via `--crud`)
