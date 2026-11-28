// django-octave:lib 2
import type { CrudConfig, FieldConfig } from './types'

type Row = Record<string, unknown>

function text(value: unknown): string {
  return value != null && String(value).trim() !== '' ? String(value) : ''
}

/** The row title: the API `label`, else the primary field, else `#id`. */
export function recordLabel(row: Row, config: CrudConfig): string {
  return text(row.label) || text(row[config.list.primary]) || (row.id != null ? `#${row.id}` : '—')
}

/** The row subtitle: the secondary fields that have a value, joined by a dot. */
export function secondaryText(row: Row, config: CrudConfig): string {
  return config.list.secondary
    .map((name) => text(row[name]))
    .filter(Boolean)
    .join(' · ')
}

/** The text shown for a field; the one place a translation layer can hook in. */
export function fieldLabel(field: FieldConfig): string {
  return field.label
}
