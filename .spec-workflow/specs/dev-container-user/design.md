# Design Document

## Overview

In the `dev` stage of the generated `Dockerfile`, `uv` becomes a small wrapper that runs the real `uv` **as the owner of the mounted project**. The Compose services already start with `uv run …`, and the documented `exec` commands use it too, so one script covers both.

```sh
#!/bin/sh
# Run uv as the owner of the mounted project, so that what it writes is theirs.
real=/usr/local/lib/uv/uv
[ "$(id -u)" = 0 ] || exec "$real" "$@"
uid=$(stat -c %u /app) gid=$(stat -c %g /app)
if [ "$uid" = 0 ]; then
    # Docker Desktop can show the mount as root's: use the default user if it can write.
    setpriv --reuid=1000 --regid=1000 --clear-groups test -w /app && uid=1000 gid=1000
fi
exec setpriv --reuid="$uid" --regid="$gid" --clear-groups "$real" "$@"
```

## Steering Document Alignment

### Technical Standards (tech.md)
Docker and `uv` only. `setpriv` is part of the Debian base image, so nothing is installed.

### Project Structure (structure.md)
The change stays in `templates/project/Dockerfile.j2`.

## Code Reuse Analysis

### Existing Components to Leverage
- **`dev` stage**: built by `web`, `worker` and `beat`, so one change covers them, also in a Compose file that `add-celery` patched.
- **`/home/app/.venv`**: stays where the `separate-container-venv` spec put it.

### Integration Points
- **Compose files, `add-celery`, `dev.py`**: no change.

## Architecture

```mermaid
graph TD
    A[uv run / exec web uv run] --> B{running as root?}
    B -->|no| U[real uv]
    B -->|yes| C[owner of /app]
    C -->|ordinary user| D[drop to owner]
    C -->|root, writable by 1000| E[drop to 1000]
    C -->|root, not writable| F[stay root]
    D --> U
    E --> U
    F --> U
```

## Components and Interfaces

### Dockerfile `dev` stage
- The real binary moves to `/usr/local/lib/uv/uv`; the wrapper is written with `COPY --chmod=755 <<'SH'` as `/usr/local/bin/uv`.
- The build steps still run as `app`. Each `uv sync` layer makes what it created in `/home/app` writable for all, so that any user the wrapper picks can use and extend the virtualenv and `uv`'s cache. Then `ENV HOME=/home/app` and `USER root`, which the wrapper needs to choose a user.
  (Changed during implementation: a separate `chmod -R` layer added a 236 MB copy of the virtualenv to the image.)
- `builder` and `runtime` do not change.

### Documentation (`docs/concepts/docker.md`)
- How the user is chosen, that commands in a container go through `uv run`, and the change for existing projects.

### Alternatives not chosen
- **`user:` or a `UID` build argument in Compose**: Compose has no UID variable by default, so the developer would have to set one.
- **An entrypoint script**: `docker compose exec` bypasses it, so `exec` commands would still run as the wrong user.
- **World-writable project folder**: changes the developer's files.

## Data Models
None.

## Error Handling

1. **Project owned by root and not writable by UID 1000** (a root host): the containers run as root, so they can write.
2. **Owner without a user entry in the image**: works; `HOME` is set.

## Limits
- A shell or `python` started with `docker compose exec` without `uv` runs as **root**, and files it creates belong to root. Requirement 2.1 holds for everything started through `uv`, which is every documented command.
- The development virtualenv is writable by every user inside the container.
- Docker Desktop on macOS and Windows cannot be tested here; the root-owned-but-writable branch is meant for it and is tested on Linux.

## Verified on a prototype
A generated SQLite project with Celery, the stage changed by hand, project owner `1001`, `1000` and `0`:

- `web`, `worker`, `beat` and `redis` stayed up;
- `exec web uv run` ran as the owner, and `startapp`, `uv.lock` and Beat's schedule belonged to the owner;
- a dependency added to `pyproject.toml` was installed after a restart, with another owner than 1000.

## Testing Strategy

### Unit Testing
- The wrapper and `USER root` are in the `dev` stage only, for each database.

### Integration Testing
- Not needed beyond the end-to-end test.

### End-to-End Testing (`OCTAVE_E2E_DOCKER=1`)
- With Celery, the project given to another UID (through a throw-away container, so no `sudo` is needed): all services keep running, a file made by `exec` belongs to that UID, and the server does not run as root. The owner is restored afterwards.
- Owned by root and world-writable: `exec` runs as 1000.
- The `chmod` workaround is removed from the two existing Compose tests.
