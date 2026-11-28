# Requirements Document

## Introduction

With `--multitenancy --frontend` the generated SPA never sends `X-Tenant-ID`, so every tenant endpoint it calls (the CRUD pages, `GET /api/users/`) answers `403`. The backend side is complete (`TenantScopedMixin`); the SPA has no way to learn which tenants the user belongs to, to choose one, or to send it.

This spec (roadmap item 10) adds the missing pieces: an endpoint that lists the user's tenants, a tenant picker in the app layout, a remembered choice, and the header on every API call. It applies only to projects generated with multitenancy; projects without it stay byte-for-byte as today.

## Alignment with Product Vision

A project generated with `--multitenancy --frontend` should work from the first minute. Today the combination is documented as broken ("Known limitations"). Fixing it keeps the generated code small and editable and removes the last known gap in the frontend foundation.

## Requirements

### Requirement 1: Listing the user's tenants

**User Story:** As the SPA, I want to ask the API which tenants the signed-in user belongs to, so that I can offer a choice.

#### Acceptance Criteria

1. WHERE the project uses multitenancy THEN `add-frontend` (and `new --frontend`) SHALL add `GET /api/tenants/` to `apps/users/auth_api.py` and wire it in the project URLs.
2. WHEN an authenticated user calls it THEN the system SHALL return the tenants they have a membership in, ordered by name, each as `id`, `name`, `slug` (and the user's `role`). It SHALL NOT require `X-Tenant-ID`, and SHALL NOT use `TenantScopedMixin`.
3. WHEN the user has no memberships THEN the system SHALL return an empty list. WHEN the request is not authenticated THEN it SHALL answer `401`.
4. The endpoint SHALL never list a tenant the user is not a member of, and SHALL NOT be paginated differently from the rest of `auth_api.py` (the list is the user's own, small).
5. WHERE the project has no multitenancy THEN the system SHALL NOT generate the endpoint or the route.

### Requirement 2: Choosing and remembering the tenant

**User Story:** As a user with one or more tenants, I want the app to know which tenant I am working in, and to remember it.

#### Acceptance Criteria

1. WHEN the user signs in (or the app loads with a session) THEN the SPA SHALL load the tenant list once.
2. IF a remembered tenant id is still in the list THEN the SPA SHALL use it; ELSE IF the list has exactly one tenant THEN it SHALL select it automatically; ELSE IF it has several THEN it SHALL ask the user to choose before any tenant page loads data.
3. The chosen tenant id SHALL be stored in `localStorage` and cleared on logout.
4. WHEN the user has no tenant THEN the SPA SHALL show a clear message ("You are not a member of any tenant yet") instead of pages that fail with `403`.
5. WHEN the user switches tenant THEN the visible list/detail data SHALL be reloaded for the new tenant and no data of the old one SHALL remain on screen.

### Requirement 3: The picker

**User Story:** As a user, I want to see and change the current tenant from the layout.

#### Acceptance Criteria

1. WHERE the project uses multitenancy THEN `AppLayout` SHALL show a tenant picker (the current tenant's name, a menu of the others) next to the locale switcher; with a single tenant it SHALL show the name without a menu.
2. WHERE the project has no multitenancy THEN `AppLayout` SHALL NOT contain the picker or any tenant code.
3. The picker's texts SHALL come from the locale files, with English and German bundled.
4. The picker SHALL be a small library or layout component that a developer can replace.

### Requirement 4: Sending the header

**User Story:** As a developer, I want every API call to carry the tenant without touching each page.

#### Acceptance Criteria

1. WHERE the project uses multitenancy AND a tenant is chosen THEN `apiFetch` in `api/client.ts` SHALL send `X-Tenant-ID: <id>` on every request to the API, except the token, refresh, register and `/api/tenants/` calls.
2. WHEN the API answers `403` with code `tenant_required` THEN the SPA SHALL drop the remembered tenant, reload the tenant list and ask the user to choose again (the tenant may have been removed).
3. WHERE the project has no multitenancy THEN `api/client.ts` SHALL be generated exactly as today.

### Requirement 5: Existing projects, docs and verification

**User Story:** As a maintainer, I want this safe for what exists and honestly documented.

#### Acceptance Criteria

1. WHEN `add-frontend --force` runs on an existing multitenancy project THEN it SHALL add the endpoint and the SPA pieces without overwriting files the developer edited (same marker/force rules as the other frontend files).
2. `--dry-run` SHALL list the files it would create or change.
3. The generated frontend SHALL pass `vue-tsc -b` and `vite build` with multitenancy on and off.
4. Tests SHALL cover: the endpoint (members only, empty, anonymous), generated output with and without multitenancy, and the header logic in `client.ts` as far as it can be tested without a browser.
5. `docs/concepts/multitenancy.md` ("Known limitations"), `docs/commands/add-frontend.md`, `docs/concepts/security.md` and the roadmap SHALL be updated, and SHALL state that the picker's look and behaviour have been checked only by build and tests, not in a browser, unless that has been done.

## Non-Functional Requirements

### Code Architecture and Modularity
- Tenant state lives in one small module (`src/tenant/`), used by `client.ts` and the picker; pages stay unaware of it.
- No change to non-multitenancy output.

### Security
- The header is a selector, not a credential: the server still verifies membership on every request. The endpoint exposes only the caller's own memberships.
- Tenant ids in `localStorage` are not secrets.

### Usability
- The picker works at phone width and by keyboard.

## Out of Scope
- Creating tenants or memberships from the SPA, and invitations.
- Creating a membership at registration (still listed under known limitations).
- Admin tenant handling.
