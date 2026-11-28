// django-octave:lib 2
import { apiJson } from '../api/client'

import type { RelationConfig } from './types'

export type CrudRecord = Record<string, unknown>

/** Pages of 100 rows fetched for a select or a filter (so at most 500 options). */
const OPTION_PAGES = 5

export interface SelectOption {
  value: number | string
  label: string
}

export function unwrapList(data: unknown): CrudRecord[] {
  if (Array.isArray(data)) {
    return data as CrudRecord[]
  }
  if (data && typeof data === 'object' && Array.isArray((data as { results?: unknown }).results)) {
    return (data as { results: CrudRecord[] }).results
  }
  return []
}

export type QueryParams = Record<string, string | number>

export interface ListPage {
  items: CrudRecord[]
  /** All rows the server knows of (the array length for an API without pagination). */
  count: number
  /** Another page follows. */
  hasNext: boolean
}

function withQuery(path: string, params: QueryParams): string {
  const query = new URLSearchParams(
    Object.entries(params).map(([key, value]) => [key, String(value)]),
  ).toString()
  return query ? `${path}?${query}` : path
}

/** A list response as one page: paginated (`results`, `count`, `next`) or a plain array. */
export function toPage(data: unknown): ListPage {
  const items = unwrapList(data)
  if (data && typeof data === 'object' && !Array.isArray(data)) {
    const body = data as { count?: unknown; next?: unknown }
    return {
      items,
      count: typeof body.count === 'number' ? body.count : items.length,
      hasNext: typeof body.next === 'string' && body.next !== '',
    }
  }
  return { items, count: items.length, hasNext: false }
}

export function useCrudResource(collectionPath: string) {
  const base = collectionPath.replace(/\/?$/, '/')

  async function list(): Promise<CrudRecord[]> {
    return unwrapList(await apiJson<unknown>(base))
  }

  /** One page of the list with the search, filter and ordering `params`. */
  async function page(params: QueryParams = {}): Promise<ListPage> {
    return toPage(await apiJson<unknown>(withQuery(base, params)))
  }

  async function retrieve(id: string | number): Promise<CrudRecord> {
    return apiJson<CrudRecord>(`${base}${id}/`)
  }

  async function create(body: CrudRecord): Promise<CrudRecord> {
    return apiJson<CrudRecord>(base, { method: 'POST', body: JSON.stringify(body) })
  }

  async function update(id: string | number, body: CrudRecord): Promise<CrudRecord> {
    return apiJson<CrudRecord>(`${base}${id}/`, { method: 'PATCH', body: JSON.stringify(body) })
  }

  async function remove(id: string | number): Promise<void> {
    await apiJson(`${base}${id}/`, { method: 'DELETE' })
  }

  /** The rows of a related collection as select options (the API `label` wins). */
  async function options(relation: RelationConfig): Promise<SelectOption[]> {
    // Paginated APIs return a page at a time: ask for big pages and follow a few of them.
    const rows: CrudRecord[] = []
    for (let number = 1; number <= OPTION_PAGES; number++) {
      const result = toPage(
        await apiJson<unknown>(withQuery(relation.collection, { page_size: 100, page: number })),
      )
      rows.push(...result.items)
      if (!result.hasNext) break
    }
    return rows.map((row) => ({
      value: row.id as number | string,
      label: String(row.label ?? row[relation.labelField] ?? row.id),
    }))
  }

  return { list, page, retrieve, create, update, remove, options }
}
