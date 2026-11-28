// django-octave:lib 4
import { computed } from 'vue'
import { type LocationQueryValue, useRoute, useRouter } from 'vue-router'

import type { FilterDefinition, ResolvedOption } from './filters'
import { fieldLabelByName } from './labels'
import { has, t } from './messages'
import type { CrudConfig } from './types'

/** Values of a filter on a related collection are ids: letters, digits, `_` and `-`. */
const RELATION_VALUE = /^[\w-]+$/

function first(value: LocationQueryValue | LocationQueryValue[] | undefined): string {
  const one = Array.isArray(value) ? value[0] : value
  return typeof one === 'string' ? one : ''
}

export interface ListQueryChanges {
  q?: string
  sort?: string
  /** Filter key to its new values (empty removes the filter). */
  filters?: Record<string, string[]>
}

/**
 * The search, filters and sort of a list, kept in the URL query so a reload, a shared link
 * and the back button all keep them. Unknown keys and invalid values are ignored.
 */
export function useListQuery(config: CrudConfig) {
  const route = useRoute()
  const router = useRouter()
  const sortValues = new Set(config.sorts.map((sort) => sort.value))

  function filterValues(key: string): string[] {
    const filter = config.filters.find((candidate) => candidate.key === key)
    if (!filter) return []
    const allowed = filter.options?.map((option) => option.value)
    const values = first(route.query[key])
      .split(',')
      .filter((value) => (allowed ? allowed.includes(value) : RELATION_VALUE.test(value)))
    return filter.kind === 'single' ? values.slice(0, 1) : values
  }

  const q = computed(() => (config.search ? first(route.query.q).slice(0, 100) : ''))
  const sort = computed(() => {
    const value = first(route.query.sort)
    return sortValues.has(value) ? value : ''
  })
  const values = computed(() =>
    Object.fromEntries(config.filters.map((filter) => [filter.key, filterValues(filter.key)])),
  )

  /**
   * The filters of the config with their text, current values and options in the current
   * language. `relationOptions` holds the rows loaded for the filters on a related collection.
   */
  function definitions(relationOptions: Record<string, ResolvedOption[]>): FilterDefinition[] {
    return config.filters.map(({ options, relation: _relation, ...filter }) => ({
      ...filter,
      label: fieldLabelByName(config, filter.key),
      options:
        options?.map((option) => ({
          value: option.value,
          label: option.labelKey && has(option.labelKey) ? t(option.labelKey) : (option.label ?? option.value),
        })) ??
        relationOptions[filter.key] ??
        [],
      value: values.value[filter.key] ?? [],
    }))
  }

  const activeCount = computed(
    () => Object.values(values.value).filter((list) => list.length > 0).length,
  )
  const searching = computed(() => q.value.trim() !== '' || activeCount.value > 0)

  /** The query parameters for the list endpoint. */
  const apiParams = computed<Record<string, string>>(() => {
    const params: Record<string, string> = {}
    if (q.value.trim()) params.search = q.value.trim()
    for (const filter of config.filters) {
      const list = values.value[filter.key] ?? []
      if (list.length) params[filter.param] = list.join(',')
    }
    if (sort.value) params.ordering = sort.value
    return params
  })

  async function update(changes: ListQueryChanges) {
    const next: Record<string, string> = {}
    for (const [key, value] of Object.entries(route.query)) {
      const text = first(value)
      if (text) next[key] = text
    }
    if (changes.q !== undefined) next.q = changes.q
    if (changes.sort !== undefined) next.sort = changes.sort
    for (const [key, list] of Object.entries(changes.filters ?? {})) next[key] = list.join(',')
    const query = Object.fromEntries(Object.entries(next).filter(([, value]) => value !== ''))
    await router.replace({ query })
  }

  /** Removes the search and every filter; the sort stays. */
  async function clear() {
    await update({
      q: '',
      filters: Object.fromEntries(config.filters.map((filter) => [filter.key, []])),
    })
  }

  return { q, sort, values, definitions, activeCount, searching, apiParams, update, clear }
}
