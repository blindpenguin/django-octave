// django-octave:lib 2
// Every text of the list controls in one place (no Vue). Edit the wording here; a
// translation layer can replace `messages` and keep `t`.

export const messages = {
  new: 'New',
  loading: 'Loading…',
  empty: 'No {name} yet. Use New to create one.',
  noMatches: 'Nothing matches the search and filters.',
  searchPlaceholder: 'Search',
  filter: 'Filter',
  filterActive: 'Filter ({count} active)',
  filterBy: 'Filter by…',
  noFilters: 'All filters are in use.',
  sortBy: 'Sort: {name}',
  sortDefault: 'Default',
  edit: 'Edit filter {name}',
  remove: 'Remove filter {name}',
  clear: 'Clear filters',
  back: 'Back',
  done: 'Done',
  search: 'Search…',
  moreResults: '{count} more. Type to narrow the list.',
  shown: '{shown} of {total} shown',
  loadMore: 'Load more',
  loadFailed: 'Failed to load',
} as const

export type MessageKey = keyof typeof messages

/** The text for a key, with `{name}` placeholders filled from `params`. */
export function t(key: MessageKey, params: Record<string, string | number> = {}): string {
  return messages[key].replace(/\{(\w+)\}/g, (match, name: string) =>
    name in params ? String(params[name]) : match,
  )
}
