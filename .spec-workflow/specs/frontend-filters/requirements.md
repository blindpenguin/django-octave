# Requirements Document

## Introduction

The generated CRUD list pages show every row with no way to search, filter, sort or page. The backend already supports part of this: generated viewsets declare `filterset_fields`, `search_fields` and `ordering_fields` and the project enables the django-filter, search and ordering backends. The frontend ignores all of it, and there is no pagination, so a large table is returned in full (roadmap item 12).

This spec gives list pages the layout of the presstotask list pages, built on the shared library from `frontend-shared-lib`:

- a header with the title and, on large screens, a New button; on smaller screens a floating New button;
- one toolbar row with a search field, a **Filter** button (with the number of active filters) and a **Sort** button;
- the Filter button opens a popover on large screens and a bottom sheet on smaller ones; the panel has two steps: pick a filter, then pick its value;
- active filters shown above the list as badges that can be edited or removed, with "Clear filters";
- the list card, an "x of y shown" line and a "Load more" button;
- the filter, search, sort and page state kept in the URL query.

The filters, search and sort options come from what the viewset already declares. The list is paged by the API.

## Alignment with Product Vision

django-octave generates a project that is usable from the first minute. A list you cannot search or filter is not usable beyond a few rows, and an unbounded list endpoint is an availability risk. The layout is a proven one from the author's own application, which keeps the generated UI consistent with what the developer would build by hand.

## Requirements

### Requirement 1: List page layout

**User Story:** As a user of the generated app, I want search, filters and sorting in one familiar place above the list, so that I can find a record quickly on a phone or a desktop.

#### Acceptance Criteria

1. WHEN a list page renders THEN the system SHALL show the title, one toolbar row (search, Filter, Sort), the active filters, the list, and the "x of y shown" line.
2. WHEN the screen is at least 1024px wide THEN the system SHALL show a New button in the header; WHEN it is narrower THEN the system SHALL show a floating New button at the bottom right instead.
3. IF the model has no filters THEN the system SHALL NOT show the Filter button; IF it has no search fields THEN the system SHALL NOT show the search field; IF it has no sort options THEN the system SHALL NOT show the Sort button.
4. WHEN the list is empty AND no search or filter is active THEN the system SHALL show the empty state with the New action; WHEN a search or filter is active THEN the system SHALL show a "no matches" message instead.
5. The search field SHALL send its text to the API after the user pauses typing for 300 ms.

### Requirement 2: Filter panel

**User Story:** As a user, I want to pick a filter and then its value, so that many filters stay manageable on a small screen.

#### Acceptance Criteria

1. WHEN the user presses Filter THEN the system SHALL show the filters that are not yet active; WHEN the user picks one THEN the system SHALL show its values.
2. WHEN the screen is at least 1024px wide THEN the panel SHALL open as a popover; WHEN it is narrower THEN as a bottom sheet.
3. WHEN a filter has more than 8 values THEN the panel SHALL offer a search field for them, and SHALL list at most 10 values at once, selected ones first, with a hint of how many more match.
4. WHEN a filter allows one value THEN choosing it SHALL apply it and close the panel; WHEN it allows several THEN choosing SHALL apply each change and a Done button SHALL close the panel.
5. WHEN a filter is an on/off filter THEN picking it SHALL apply it immediately.

### Requirement 3: Active filters

**User Story:** As a user, I want to see what is filtered and change it, so that I never wonder why rows are missing.

#### Acceptance Criteria

1. WHEN filters are active THEN the system SHALL show one badge each, labelled "Filter: value, value", above the list.
2. WHEN the user presses a badge THEN the system SHALL open the panel at that filter's values; WHEN the user presses its × THEN the system SHALL remove that filter.
3. WHEN at least one filter is active THEN the system SHALL show "Clear filters"; pressing it SHALL remove every filter.
4. WHILE a value's label is not loaded yet THEN the badge SHALL show "…" for it.

### Requirement 4: Definitions come from the viewset

**User Story:** As a developer, I want the UI to offer what my API supports, so that I do not configure filters twice.

#### Acceptance Criteria

1. WHEN `add-frontend-crud` generates a model's config THEN the system SHALL derive the filters from the viewset's `filterset_fields`, the search field from `search_fields`, and the sort options from `ordering_fields`, using the model's field types.
2. WHEN a filtered field is a foreign key THEN the filter SHALL offer the related rows (the same options the form uses); WHEN it is a boolean THEN yes and no; WHEN it is a choice-like value THEN its values.
3. WHEN a filtered field has no usable filter kind (for example free text) THEN the system SHALL leave it out of the Filter panel and say so in the command's warnings.
4. The filter, search and sort definitions SHALL be part of the generated model config, so a developer can add, remove or relabel a filter by editing that file.
5. WHEN a viewset has no `filterset_fields`, `search_fields` or `ordering_fields` THEN the generated list SHALL still work and show only the controls it has.

### Requirement 5: State in the URL

**User Story:** As a user, I want the filters to survive a reload and a trip to a detail page, so that I do not set them again.

#### Acceptance Criteria

1. WHEN the user changes search, filters or sort THEN the system SHALL update the URL query (replacing the history entry) and reload the list.
2. WHEN the page is opened with a query THEN the system SHALL apply it; unknown keys and values SHALL be ignored.
3. WHEN the user opens a record and returns with the back button THEN the system SHALL show the list with the same query.
4. WHEN the query holds no value for a key THEN the key SHALL be left out of the URL.

### Requirement 6: The API filters, searches, sorts and pages

**User Story:** As a developer, I want the generated API to support what the list needs, so that large tables are safe and filters work for several values.

#### Acceptance Criteria

1. WHEN `new` generates a project THEN the system SHALL enable page-number pagination in the REST framework settings with a default page size and a maximum page size the client can request.
2. WHEN a viewset filters a foreign key THEN the generated `filterset_fields` SHALL allow `exact` and `in`, so that the frontend can send `field__in=a,b`.
3. WHEN the frontend loads a list THEN the system SHALL send the page, the search text, the filters and the ordering as query parameters, and SHALL use the response's total count for the "x of y shown" line.
4. WHEN there are more rows than loaded THEN the system SHALL show "Load more"; pressing it SHALL append the next page.
5. WHEN a list endpoint returns a plain array (a project generated before pagination) THEN the pages SHALL show it as one page without "Load more".
6. A project generated before this change SHALL NOT have its settings changed by any command in this spec.

### Requirement 7: Customizable and shared

**User Story:** As a developer, I want to change any part of the list, so that the generated page never boxes me in.

#### Acceptance Criteria

1. The toolbar, filter panel, badges and list footer SHALL be separate library components that `CrudList` composes, each replaceable through a slot of `CrudList`.
2. The text of the list controls (Filter, Sort by, Clear filters, Load more, "x of y shown", "no matches", and so on) SHALL come from one messages module in the library, so that the translation spec can replace it.
3. Existing `CrudList` slots (`row`, `primary`, `secondary`, `actions`, `empty`) SHALL keep working.
4. The library version header SHALL be raised, so that projects with an older library get the warning from `frontend-shared-lib`.

## Non-Functional Requirements

### Code Architecture and Modularity
- **Single Responsibility Principle**: one library file per concern (toolbar, panel, badges, query state, list loading, filter definitions and their helpers).
- **Modular Design**: the filter helpers (`isFilterActive`, badge labels, option limiting) are plain TypeScript with no Vue import.
- **Dependency Management**: no new npm dependency; Nuxt UI provides the popover, drawer, command palette, dropdown and badges.
- **Clear Interfaces**: the definition types are documented in the generated code.

### Performance
- Filtering, sorting and paging happen on the server; the page requests only the current page. A change of the query cancels or ignores the response of the previous request.

### Security
- Values are rendered as text. Query values from the URL are validated against the definitions before they are sent, and only allowed keys are forwarded to the API.

### Reliability
- IF a list request fails THEN the page SHALL keep the toolbar, show the error, and allow changing the filters again.

### Usability
- Every control has an accessible name; the active-filter count is part of the Filter button's name; the layout works at phone width without horizontal scrolling.
