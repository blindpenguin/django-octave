# Project review (2026-11-22)

Internal notes: best practices for projects like django-octave, plus obvious issues found in this repo. Not meant to be committed.

Research was light (two web searches). Project findings come from reading the code and running `ruff` and `pytest` (214 tests passed).

## Findings

### Needs attention

1. **No CI runs tests or lint.** `.github/workflows/` only has `docs.yml` and `release.yml`. Tests and Ruff never run on PRs/pushes, and the release workflow doesn't run them before publishing a tag.
2. **Ruff lint and format fail.**
    - `ruff check`: 2 auto-fixable errors, in `commands/add_frontend_crud.py:58` and `frontend_gen/crud_fields.py:3`.
    - `ruff format --check`: 58 files would be reformatted across `src/` and `tests/`.
    - Ruff also checks Markdown code blocks, so it flags `.claude/rules/python.md` (the intentional `BAD` examples). Exclude `.claude/` and `CLAUDE.md` from Ruff or accept the noise.
3. **Generated project has no CI and no deploy check.** There is no `.github/workflows` template, and nothing runs `manage.py check --deploy`. The prod settings set cookie, HSTS and SSL options by hand without verifying them.
4. **Generator tests never boot a generated project.** No test generates a project, installs it and runs its own pytest or `check`. Template tests can pass while the output is broken.
5. **Copying `.env.example` is unsafe for production.** It sets `DJANGO_SECRET_KEY=change-me-in-production` and `DJANGO_DEBUG=True`. Consider writing a random key into `.env`, or failing under prod settings when the key equals the placeholder.

### Smaller issues

- **Dockerfile:**
    - Copies `uv:latest`, which is not reproducible, so pin a version.
    - Runs as root, so add a non-root user.
    - Runs `uv sync` including dev dependencies, without `--frozen` or `--no-dev`.
    - No `.dockerignore`, no healthcheck.
- **Compose prod:** runs Gunicorn through `uv run`, which re-resolves at start-up. Prefer the venv binary directly.
- **DRF defaults:** default permission is `IsAuthenticated` (good). No throttling is configured, which matters for the JWT login endpoint.
- **`audit.log`:** 3 MB in the repo root, written by the spec-workflow dashboard. Gitignored; don't commit it.
- **Commit size:** `2cce2fa` is 122 files and about 7.5k lines in one commit. That fits poorly with the "separate changelog entries" commit rule.
- **Build backend:** `uv_build` is pinned `<0.14.0`; check it still matches the installed uv.

### Already good

- Settings come from the environment, with a split local/prod layout.
- Release tags are verified against the `pyproject.toml` version.
- Wheel and sdist are smoke-tested.
- Docs build runs in strict mode.
- Release notes are generated from Conventional Commits.

## Best practices from the research

- **Deployment:** Django's [deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist) says to load the secret key from the environment and keep debug off. It also covers `ALLOWED_HOSTS`, HTTPS redirect with secure cookies, `STATIC_ROOT`, a production WSGI/ASGI server, error reporting (e.g. Sentry) and `check --deploy`. The generator covers most of this except error reporting and the check itself.
- **Generator CI:** [3 patterns for cookiecutter templates](https://dev.to/conorsheehan1/3-patterns-for-cookiecutter-templates-aha) and the [scientific-python cookie](https://github.com/AlecThomson/scientific-python-cookie) test the generated output in CI: generate non-interactively with defaults, then install and run tests in the result. Some run an OS and Python version matrix ([example](https://pypi.org/project/cookiecutter-python/0.8.3)).
- **Template updates:** [Wolt pairs cookiecutter with cruft](https://careers.wolt.com/ja/blog/tech/project-template-for-modern-python-packages) so existing projects can receive later template changes as pull requests.

## Suggested next steps

1. Add `ci.yml`: `ruff check`, `ruff format --check`, `pytest`.
2. Add a CI job that generates a project (default and option combinations: database, Docker, Celery, frontend) and runs `manage.py check --deploy` plus its tests.
3. Run `ruff format` once as a standalone `style:` commit.
4. Harden the generated Dockerfile and compose files.
5. Handle the placeholder secret key in `.env.example`.
