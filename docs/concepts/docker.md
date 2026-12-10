# Docker

Docker is **optional** at `django-octave new` (`--docker` / `--no-docker`).

When enabled, the project includes:

- `Dockerfile` with a `dev` stage and a minimal production `runtime` stage
- `docker-compose.yml` — local web (+ DB when not SQLite)
- `docker-compose.prod.yml` — production-oriented Compose

## Image stages

| Stage | Used by | Contents |
|-------|---------|----------|
| `dev` | `docker-compose.yml`, injected Celery services (`target: dev`) | uv, build tools, dev dependencies. The project is bind-mounted and run with `uv run`. |
| `builder` | build only | Compilers and `uv`; creates the virtualenv without dev dependencies. |
| `runtime` (default, last) | `docker build .`, `docker-compose.prod.yml` | Slim Python image, the virtualenv, your code, collected static files. No compilers, `curl` or `uv`. Runs as user `app` and starts Gunicorn directly. |

```bash
docker build .                  # production image
docker build --target dev .     # development image
```

The production image runs `collectstatic` while it is built, so `/admin/` works out of the box (WhiteNoise's manifest storage needs the collected files). The command uses placeholder values on that single `RUN` line (a dummy secret key, a placeholder host and a throw-away SQLite URL). They are not stored in the image environment and no database is contacted. If `collectstatic` fails, the build fails.

### Lock file

Run `uv lock` once and commit `uv.lock`. With a lock file the build installs exactly those versions (`uv sync --locked`); without one it still builds, but resolves fresh versions each time.

### Configuration at runtime

Pass configuration as environment variables, for example via `env_file: .env` in Compose. Prod settings need `DJANGO_SECRET_KEY` and `DJANGO_ALLOWED_HOSTS` and refuse to start without them. See [Security](security.md).

## Typical local flow

```bash
cp .env.example .env
docker compose up --build
```

Then, from a second terminal, run management commands in the `web` container:

```bash
docker compose exec web uv run python manage.py migrate
docker compose exec web uv run python manage.py createsuperuser
```

## Two virtualenvs

| Environment | Used by | Built for |
|-------------|---------|-----------|
| `.venv` in the project folder | your machine (`uv run`, `scripts/dev.py`, your editor) | your Python |
| `/home/app/.venv` in the image | the development containers | the image's Python |

The project is mounted into the containers, so the `dev` stage sets `UV_PROJECT_ENVIRONMENT` to keep their environment outside it. You can run `uv` on your machine while the stack is up.

After adding a dependency, `docker compose restart web` (and `worker`, `beat`) installs it. `docker compose up --build` puts it into the image; until then, recreating the containers (`down`, then `up`) installs it again.

## The database URL

With PostgreSQL or MariaDB, the same database has two addresses:

| Where the command runs | Host | Set by |
|------------------------|------|--------|
| Your machine (`manage.py`, `scripts/dev.py`) | `localhost` | `.env` |
| A Compose container | `db` | `environment:` in `docker-compose.yml`, which wins over `.env` |

Leave `localhost` in `.env`. If you change the database credentials, change them in `.env` and in `docker-compose.yml`. Application services wait until `db` passes its health check.

For `docker-compose.prod.yml`, nothing is overridden: the `DATABASE_URL` you give it must use the host `db` (or your own database server).

## Celery + Compose

If you later run [`add-celery`](../commands/add-celery.md), octave injects `redis`, `worker`, and `beat` services into `docker-compose.yml` when that file exists. Broker URLs under Compose should use the service hostname, e.g. `redis://redis:6379/0` (injected services set this via `environment`). With a `db` service they get the database URL with host `db` the same way.

## Without Docker

Omit Docker at create time and run with `uv` + a local database as usual. You can still develop against SQLite with zero containers.

## Updating a project made by 0.4.0 or earlier

django-octave does not change existing files for these fixes. Apply what you need by hand.

**Compose (PostgreSQL or MariaDB).** In `docker-compose.yml`, put `localhost` back into `.env`, then add to `web` (and to `worker` and `beat`):

```yaml
    environment:
      DATABASE_URL: postgres://postgres:postgres@db:5432/<project>  # MariaDB: mysql://root:root@db:3306/<project>
    depends_on:
      db:
        condition: service_healthy
```

Keep the entries a service already has under `environment:` and `depends_on:`; in the mapping form every dependency needs a `condition` (`service_started` for `redis`, `web` and `worker`). Add a health check to `db`:

```yaml
    healthcheck:
      # PostgreSQL
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U postgres -d <project>"]
      # MariaDB: test: ["CMD", "healthcheck.sh", "--connect", "--innodb_initialized"]
      interval: 2s
      timeout: 5s
      retries: 30
```

**Start script.** Replace `scripts/dev.py` with the one of a freshly generated project, so that it starts `db` when needed.

**Virtualenv.** If the containers and your machine keep rebuilding `.venv` (or `web` exits when you run `uv`), add the variable to the `dev` stage of the `Dockerfile`:

```dockerfile
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/home/app/.venv
```

Then run `docker compose up --build`, and `uv sync` once on your machine.

**Login redirect (frontend).** Take `frontend/src/api/client.ts` and `frontend/src/main.ts` from a freshly generated project with the same multitenancy choice, and merge your own changes back in. Per-page handling of `401` can then be removed.

**Register endpoint in the schema.** In `apps/users/auth_api.py`, import `extend_schema` from `drf_spectacular.utils`, add a serializer and decorate `RegisterView.post`:

```python
class RegisterResponseSerializer(serializers.Serializer):
    email = serializers.EmailField()


class RegisterView(APIView):
    ...

    @extend_schema(
        request=RegisterSerializer, responses={201: RegisterResponseSerializer}
    )
    def post(self, request):
        ...
```
