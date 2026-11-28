# Requirements Document

## Introduction

`.github/workflows/docs.yml` is meant to deploy the docs site when a GitHub Release is published. It never does: the release is created by the Release workflow with `GITHUB_TOKEN`, and GitHub does not start other workflows from events created that way. The site therefore stays on the old version until someone runs `gh workflow run Docs -f tag=vX.Y.Z` by hand (as was done for v0.3.0). Evidence: the Docs run list has no `release` event, and the last Pages deployment predates the release.

This spec makes the deploy start by itself after a successful release, without a personal access token and without weakening the release gate.

## Alignment with Product Vision

The docs are part of the product: a user reads them on the site, so the site must match the latest released package. A manual step after every release is a step that gets forgotten.

## Requirements

### Requirement 1: Deploy after a successful release

**User Story:** As the maintainer, I want the docs site to update by itself when a release has been published, so that I do not have to remember a manual command.

#### Acceptance Criteria

1. WHEN the Release workflow finishes with conclusion `success` for a version tag THEN the Docs workflow SHALL start and deploy the site built from that tag.
2. IF the Release workflow fails, is cancelled, or was not started for a tag THEN the Docs workflow SHALL NOT deploy.
3. The deploy SHALL use only `GITHUB_TOKEN` and the existing `pages: write` / `id-token: write` permissions; it SHALL NOT need a personal access token or a new secret.
4. The site SHALL be built from the release tag, not from `master`, so that it shows exactly what was released.
5. The tag used for the build SHALL be taken from the triggering run and SHALL be checked against the version tag pattern before it is used to check out code.

### Requirement 2: What stays as it is

**User Story:** As a maintainer, I want the other docs behaviour unchanged.

#### Acceptance Criteria

1. WHEN a pull request or a push to `master` happens THEN the Docs workflow SHALL still run `mkdocs build --strict` and SHALL NOT deploy.
2. The manual `workflow_dispatch` with a required `tag` input SHALL keep working as the way to redeploy a specific release.
3. The `release: published` trigger SHALL be removed (it never fires), unless a release created by a person in the web UI should also deploy; the design SHALL decide and state which.
4. The workflow SHALL keep all actions pinned to a commit with a version comment, start with `permissions: {}` and not use `pull_request_target` (the existing workflow tests).

### Requirement 3: Tests and documentation

**User Story:** As a maintainer, I want the new trigger guarded by tests and described in the release guide.

#### Acceptance Criteria

1. `tests/test_workflows.py` SHALL check that the Docs workflow is triggered by the completion of the Release workflow, deploys only on `conclusion == 'success'`, and checks out the tag of the triggering run.
2. `docs/development/releases.md` SHALL describe the new behaviour, drop the "Known issue" warning, and keep the manual dispatch as a fallback.
3. `docs/roadmap.md` SHALL mark item 14 done.
4. The change SHALL be described honestly as not yet observed end to end: it can only be proven by the next real release, and the docs SHALL say to check the Docs run list and the site after that release.

## Non-Functional Requirements

### Security
- `workflow_run` workflows run with the code of the default branch and may have write permissions: the checkout SHALL use the tag name only after validating it, and SHALL NOT run code from a pull request.
- No new third-party action; no new permission beyond what the deploy job already has.

### Reliability
- A failed deploy SHALL be re-runnable by the existing manual dispatch.

## Out of Scope
- Versioned docs (one site per release).
- Changing the Release workflow's gate or tag patterns.
