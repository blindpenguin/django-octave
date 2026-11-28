# Design Document

## Overview

The Docs workflow gets a second way to start: `workflow_run` on the completion of the Release workflow. A new first job, `resolve`, decides from the triggering event whether to deploy and which tag to build; `build` and `deploy` run only when it says yes. The `release: published` trigger is removed, because it never fires for a release made with `GITHUB_TOKEN`.

Only `.github/workflows/docs.yml`, `tests/test_workflows.py`, `docs/development/releases.md` and `docs/roadmap.md` change.

## Steering Document Alignment

### Technical Standards (tech.md)
Actions stay pinned to a commit with a `# vX` comment, the workflow starts with `permissions: {}` and jobs name their own permissions (the checks in `tests/test_workflows.py`). No new action.

### Project Structure (structure.md)
Workflows in `.github/workflows/`, their structural tests in `tests/test_workflows.py`, the process in `docs/development/releases.md`.

## Code Reuse Analysis

### Existing Components to Leverage
- **Current `build` and `deploy` jobs**: unchanged apart from the checkout ref and the `if` conditions.
- **`test_workflows.py` helpers** (`_load`, `_triggers`, `_uses`): used by the new tests.
- **Release gate**: `release.yml` already runs `ci.yml` before it creates the release, so "Release succeeded" already means "lint, tests, docs build and e2e passed". The docs deploy depends on that and does not repeat it.

### Integration Points
- **`workflow_run`** event: `github.event.workflow_run.conclusion`, `.head_branch` (for a tag push this is the tag name) and `.head_sha` (the commit the tag points at).
- **GitHub Pages**: `upload-pages-artifact` and `deploy-pages`, as now.

## Architecture

```mermaid
graph TD
    REL[Release workflow completed] -->|workflow_run| RES[resolve]
    MAN[workflow_dispatch tag] --> RES
    PR[PR / push to master] --> BLD
    RES -->|deploy=true, tag, sha| BLD[build]
    BLD -->|artifact| DEP[deploy]
```

### Triggers
- `push` / `pull_request` on `master`: as today, build only.
- `workflow_run: workflows: [Release], types: [completed]`.
- `workflow_dispatch` with the required `tag` input: as today.
- `release: published`: **removed.** Decision for requirement 2.3: a release made by hand in the web UI would skip the gate in `release.yml`, and `workflow_dispatch` already covers a deliberate redeploy.

### Job `resolve` (new, no permissions needed)
Runs only for `workflow_run` and `workflow_dispatch`. It takes the tag from `github.event.workflow_run.head_branch` or `inputs.tag`, passed through an `env:` variable (never interpolated into the script), and checks it against `^v[0-9]+\.[0-9]+\.[0-9]+$`.
- Outputs: `deploy` (`true` / `false`) and `ref`.
- `workflow_run` with a conclusion other than `success`: `deploy=false`.
- A tag that does not match (including `rc`, `a` and `b` pre-releases that `release.yml` also accepts): `deploy=false` and a notice in the log. The site tracks the latest final release.
- A `workflow_dispatch` tag that does not match: the job **fails** with a clear message, because a person asked for it.
- For `workflow_run`, `ref` is `github.event.workflow_run.head_sha` (immutable: a tag moved later cannot change what is built). For `workflow_dispatch`, `ref` is the tag as before.

### Job `build`
- `needs: resolve`, runs when `resolve` was skipped (PR / push) or `deploy == 'true'`:
  `if: always() && (needs.resolve.result == 'skipped' || needs.resolve.outputs.deploy == 'true')`. A failed or `deploy=false` resolve stops it.
- Checkout `ref`: `needs.resolve.outputs.ref` when present, else `github.sha` (PR / push).
- The "Upload Pages artifact" step runs when `needs.resolve.outputs.deploy == 'true'`.

### Job `deploy`
Same permissions and environment as now. `if: needs.resolve.outputs.deploy == 'true'`, `needs: [resolve, build]`. A `concurrency` group `pages` with `cancel-in-progress: false` stops two deploys from overlapping.

## Data Models
None.

## Error Handling

1. **Release failed or cancelled**: `resolve` sets `deploy=false`; nothing is deployed; the Docs run shows two skipped jobs.
2. **Pre-release tag**: no deploy, with a log line saying why.
3. **Deploy fails** (Pages not enabled, outage): the run is red; re-run it or dispatch by hand with the tag.
4. **Bad dispatch input**: `resolve` fails before any checkout.

## Testing Strategy

### Unit tests (`tests/test_workflows.py`, structure of the YAML)
- Docs is triggered by `workflow_run` of `Release`, type `completed`; `release` is no trigger; `push`, `pull_request` and `workflow_dispatch` (required `tag`) remain.
- `resolve` checks the conclusion `success` and the tag pattern, takes untrusted values only through `env:`, and the checkout in `build` uses its `ref` output.
- `deploy` runs only when `deploy == 'true'`, keeps `pages: write` and `id-token: write`, and no job has more.
- The existing tests (pinning, `permissions: {}`, no `pull_request_target`) keep passing.
- The tag pattern in the workflow is the same as the final-tag pattern of `release.yml` (a test extracts both and compares).

### Not covered
The real `workflow_run` hand-off can only be seen on the next release. A shell snippet test of the tag check is possible (the check is a small `case`/regex) and is added if the check is written as a script file; inline it is covered by the structure test only. The docs say to verify after the next release.
