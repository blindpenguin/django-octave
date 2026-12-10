# Design Document

## Overview

One line in the `dev` stage of the generated `Dockerfile` moves the containers' environment out of the mounted project folder:

```dockerfile
FROM python:{{ python_version }}-slim AS dev

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/home/app/.venv
```

`uv sync` at build time and every `uv run` in a container then use `/home/app/.venv`. The host keeps `.venv` in the project folder.

## Steering Document Alignment

### Technical Standards (tech.md)
Docker stays optional and `uv`-based. No new dependency, service or setting for the developer.

### Project Structure (structure.md)
The change is in `templates/project/Dockerfile.j2`.

## Code Reuse Analysis

### Existing Components to Leverage
- **`dev` stage**: `web`, and the `worker` and `beat` that `add-celery` injects, all build `target: dev`. One variable there covers all of them.
- **`tests/e2e/test_docker_image.py`**: the random-port Compose override of the `first-app-friction` test.

### Integration Points
- **`add-celery`**: no change. Its services inherit the variable from the image, and its Compose output stays valid with an older `Dockerfile`.

## Architecture

| Location | Used by | Linked to |
|----------|---------|-----------|
| `<project>/.venv` | host | host Python |
| `/home/app/.venv` (in the image) | development containers | image Python |

`/home/app` belongs to the unprivileged `app` user, so `uv` can write there. The mount at `/app` no longer hides the environment the image was built with.

### Alternatives not chosen
- **A volume over `/app/.venv`**: needs an entry in every service, leaves an empty `.venv` directory on the host, and a named volume goes stale after a rebuild.
- **`environment:` in Compose**: three places instead of one, and `add-celery` would have to add it to older projects.

## Verified on a prototype
A generated SQLite project with the line added by hand:

- the stack started without creating `.venv` in the project folder;
- `uv sync` and `uv run` on the host left `web` answering, and the container kept using `/home/app/.venv`;
- a dependency added with `uv add` was available after `docker compose restart web`, and a second restart did not install it again;
- the development server still reloaded on a code change.

## Components and Interfaces

### Dockerfile template
- **Change:** the variable above, in the `dev` stage only, with the stage comment saying why.
- **Unchanged:** `builder`, `runtime`, both Compose files, `dev.py`.

### Documentation (`docs/concepts/docker.md`)
- Where each environment lives, and that adding a dependency needs `docker compose restart` (or `up --build` to put it in the image).
- Existing projects: add the line to the `dev` stage, run `docker compose up --build`, then `uv sync` once on the host.

## Data Models
None.

## Error Handling

1. **Older `Dockerfile`:** nothing fails differently than today; the manual step fixes it.
2. **Dependency added, containers recreated without a rebuild** (`down` then `up`): `uv run` downloads the packages added since the image was built. `docker compose up --build` ends this. This is a limit of Requirement 2.3, which holds fully for restarts and rebuilt images.

## Testing Strategy

### Unit Testing
- The rendered `Dockerfile` sets the variable in the `dev` stage and not in `builder` or `runtime`, for each database.

### Integration Testing
- Not needed beyond the rendered output.

### End-to-End Testing (`OCTAVE_E2E_DOCKER=1`)
- With Celery: `uv sync` on the host, `up`, `uv run` on the host; `web`, `worker` and `beat` keep running, `web` answers, and `.venv/pyvenv.cfg` is unchanged.
- Without a host `.venv`: `up` creates none.
