# Releases

## Cutting a GitHub Release

1. Ensure user-facing work is already on `master` with [Conventional Commits](contributing.md#commits) (`feat` / `fix` / `docs` / `perf`).
   Mark breaking changes with `!` after the type (`feat(api)!: ...`) or a `BREAKING CHANGE:` footer in the commit body. The release notes list them first, under **Breaking changes**; a footer's text (up to the next blank line or trailer such as `Co-Authored-By:`) is used in place of the subject, so say there what breaks and what to do about it.
2. Bump `version` in `pyproject.toml` (e.g. `uv version 0.2.3`).
3. Regenerate the files that depend on the version and commit them **with** the bump, nothing else: `chore(release): 0.2.3`.

```bash
uv run python scripts/sync_agent_assets.py      # plugin manifest pins the version
uv run python scripts/sync_release_history.py   # docs/release-history.md
```

   The release history lists a version that has no tag yet from the last tag up to `HEAD`, so after you tag this commit the page is already correct. Tests fail with `stale:` if either file is out of date.
4. Preview notes (optional):

```bash
python3 scripts/release-notes.py
# or since a tag:
python3 scripts/release-notes.py v0.2.2..HEAD
```

5. Tag and push (tag must match the package version, with a `v` prefix):

```bash
git tag -a v0.2.3 -m "v0.2.3"
git push origin master
git push origin v0.2.3
```

That runs [`.github/workflows/release.yml`](https://github.com/blindpenguin/django-octave/blob/master/.github/workflows/release.yml): build with `uv`, smoke-test the wheel and sdist, generate notes from conventional commits since the previous tag, then create a [GitHub Release](https://github.com/blindpenguin/django-octave/releases) with the artifacts attached.

PyPI publish is not part of this pipeline yet.

## Local smoke check (optional)

```bash
uv build
uv run --isolated --no-project --with dist/*.whl scripts/smoke_dist.py
uv run --isolated --no-project --with dist/*.tar.gz scripts/smoke_dist.py
```

## Docs site

The public docs site tracks the **latest final GitHub Release**, not `master`.

| Event | What happens |
|-------|----------------|
| PR / push to `master` | `mkdocs build --strict` only (CI) |
| The Release workflow finishes successfully for a final tag (`vX.Y.Z`) | Build from that tag's commit → deploy GitHub Pages |
| The Release workflow fails, or the tag is a pre-release (`rc`, `a`, `b`) | Nothing is deployed |
| Manual `workflow_dispatch` | Rebuild/redeploy a **specific final release tag** (input required; not `master`) |

Workflow: [`.github/workflows/docs.yml`](https://github.com/blindpenguin/django-octave/blob/master/.github/workflows/docs.yml).  
One-time: repo **Settings → Pages → Source: GitHub Actions**.

Edit docs on `master` as usual; they go live with the **next** release. The deploy starts from the end of the Release workflow, because a release created with `GITHUB_TOKEN` does not start other workflows (so a `release: published` trigger never fires). It needs no personal access token.

!!! note "Not yet seen on a real release"
    The hand-off between the two workflows is covered by structure tests and by running the tag check locally, but it has not run on a real release yet. After the next release, open the **Docs** run list: there should be a run started by `workflow_run` with `resolve`, `build` and `deploy` all green, and <https://blindpenguin.github.io/django-octave/> should show the new pages. If it did not run, deploy by hand and look at the run:

    ```bash
    gh workflow run Docs -f tag=v0.4.0   # use the release tag
    ```
