// django-octave:lib 4
import { has, t } from './messages'
import type { CrudConfig, FieldConfig, SortOption } from './types'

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

function modelText(config: CrudConfig, part: 'name' | 'plural'): string {
  const key = `${config.i18n}.${part}`
  return has(key) ? t(key) : config.route
}

/** The model's name in the current language, for example `Note`. */
export function modelName(config: CrudConfig): string {
  return modelText(config, 'name')
}

/** The model's plural name, for the list title and the sidebar. */
export function modelPlural(config: CrudConfig): string {
  return modelText(config, 'plural')
}

/** The label of a field by its name; a missing translation shows the field name. */
export function fieldLabelByName(config: CrudConfig, name: string): string {
  const key = `${config.i18n}.fields.${name}`
  return has(key) ? t(key) : name
}

export function fieldLabel(config: CrudConfig, field: FieldConfig): string {
  return fieldLabelByName(config, field.name)
}

/** The sort options with their texts: both directions of each ordering field. */
export function sortOptions(config: CrudConfig): { value: string; label: string }[] {
  return config.sorts.map((sort: SortOption) => {
    const descending = sort.value.startsWith('-')
    const field = fieldLabelByName(config, sort.value.replace(/^-/, ''))
    return { value: sort.value, label: t(descending ? 'list.sortDesc' : 'list.sortAsc', { field }) }
  })
}
