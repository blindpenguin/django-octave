# Starting the project

Every generated project has `scripts/dev.py`. It is a plain Python file in your project that uses only the standard library, so it works without django-octave installed.

```bash
uv run python scripts/dev.py
```

## What it does

1. **Setup, only what is missing:**
   - copies `.env.example` to `.env` when there is no `.env`;
   - starts the Compose `db` service (`docker compose up -d --wait db`) when the project has one, `DATABASE_URL` points at this machine and nothing answers on its port;
   - runs `manage.py migrate` (applies existing migrations; a no-op when none are pending);
   - installs the frontend packages when `frontend/node_modules` is missing (`pnpm`, or `npm` when the project uses `package-lock.json`).
2. **Servers:** starts the Django development server on `127.0.0.1:8000` and, if the project has a `frontend/`, the Vite development server on port `5173`. Output lines are labelled `api` and `web`.
3. **Stopping:** Ctrl+C stops both. If one of them exits on its own, the other is stopped and the script exits with status 1 and names the one that failed.

The database container keeps running after the script stops (`docker compose stop db` stops it). If `DATABASE_URL` names the host `db`, the script stops and asks for `localhost`: `db` only resolves inside Compose.

It never creates a superuser (it prints the command), generates migrations, edits source files, or starts a Celery worker or Beat (it prints a reminder when Celery is enabled). Unix only.

## Options

| Option | Effect |
|--------|--------|
| `--backend-only` / `--frontend-only` | Start only one side |
| `--port N` | API port (default 8000); the frontend is told where the API is |
| `--frontend-port N` | Frontend port (default 5173); the API allows that origin in CORS |
| `--no-setup` | Skip the `.env`, migration and install steps |
| `--require-frontend` | Fail instead of starting only the API when `pnpm` or `node` is missing |

A port that is already in use stops the script before anything starts, and the message names the port.

## Docker

The script runs the project locally with `uv`; only the database runs in a container. For everything in containers keep using `docker compose up --build`; the project README lists both. See [the database URL](docker.md#the-database-url).

## Existing projects

`new` writes the script. `add-frontend` writes it when it is missing and never replaces an existing one. For a project generated earlier without a frontend, copy `scripts/dev.py` from a freshly generated project.
