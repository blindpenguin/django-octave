// django-octave:lib 3
// The filter model of a list page and its pure rules (no Vue). Edit freely.

import type { FilterConfig } from './types'

/** An option as the panel shows it: its text is already in the current language. */
export interface ResolvedOption {
  value: string
  label: string
}

/** A filter with its current value and the options the panel can offer. */
export type FilterDefinition = Omit<FilterConfig, 'options' | 'relation'> & {
  /** The filter's text in the current language (the label of its field). */
  label: string
  options: ResolvedOption[]
  /** The chosen option values: empty, one, or several. */
  value: string[]
}

/** Value pickers with more options than this get a search field. */
export const FILTER_SEARCH_MIN = 8
/** At most this many options are listed at once (selected ones always show). */
export const FILTER_RESULT_LIMIT = 10

/** A filter is active when it has at least one value. */
export function isFilterActive(filter: FilterDefinition): boolean {
  return filter.value.length > 0
}

/** The value that means "no filter". */
export function emptyFilterValue(): string[] {
  return []
}

/** Badge text such as `Status: Open, Done`; a value whose label is not loaded yet shows `…`. */
export function filterBadgeLabel(filter: FilterDefinition): string {
  const names = filter.value.map(
    (value) => filter.options.find((option) => option.value === value)?.label ?? '…',
  )
  return `${filter.label}: ${names.join(', ')}`
}

/**
 * The options to list for a search term: the selected ones first, then those whose label
 * contains the term (ignoring case), up to the limit. `hidden` counts matches left out.
 */
export function visibleFilterOptions(
  options: ResolvedOption[],
  selected: string[],
  term: string,
  limit: number = FILTER_RESULT_LIMIT,
): { options: ResolvedOption[]; hidden: number } {
  const needle = term.trim().toLowerCase()
  const matches = (option: ResolvedOption) => !needle || option.label.toLowerCase().includes(needle)
  const chosen = options.filter((option) => selected.includes(option.value))
  const others = options.filter((option) => !selected.includes(option.value) && matches(option))
  return { options: [...chosen, ...others.slice(0, limit)], hidden: Math.max(0, others.length - limit) }
}
