// django-octave:lib 1
import { apiJson } from '../api/client'

import type { RelationConfig } from './types'

export type CrudRecord = Record<string, unknown>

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

export function useCrudResource(collectionPath: string) {
  const base = collectionPath.replace(/\/?$/, '/')

  async function list(): Promise<CrudRecord[]> {
    return unwrapList(await apiJson<unknown>(base))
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
    const rows = unwrapList(await apiJson<unknown>(relation.collection))
    return rows.map((row) => ({
      value: row.id as number | string,
      label: String(row.label ?? row[relation.labelField] ?? row.id),
    }))
  }

  return { list, retrieve, create, update, remove, options }
}
