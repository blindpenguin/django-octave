// django-octave:lib 2
// Shared contracts for the generated CRUD pages. Written once per project; edit freely,
// django-octave never overwrites this folder.

export type FieldKind =
  | 'string'
  | 'text'
  | 'number'
  | 'decimal'
  | 'boolean'
  | 'date'
  | 'datetime'
  | 'email'
  | 'slug'
  | 'fk'
  | 'readonly'

export interface RelationConfig {
  /** API collection that lists the related rows, for example `/api/authors/`. */
  collection: string
  /** Attribute shown in the select when a row has no `label`. */
  labelField: string
}

export interface FieldConfig {
  name: string
  kind: FieldKind
  /** The text shown for the field. */
  label: string
  required: boolean
  /** Present when `kind` is `fk`. */
  relation?: RelationConfig
}

export interface FilterOption {
  value: string
  label: string
}

export interface FilterConfig {
  /** Name in the URL query and in the filter list. */
  key: string
  label: string
  /** `single` applies one value, `multi` several. */
  kind: 'single' | 'multi'
  /** API query parameter: `active`, or `category__in` for several values. */
  param: string
  /** Fixed options, for example Yes and No. Absent for a relation. */
  options?: FilterOption[]
  /** The rows of a related collection offer the values. */
  relation?: RelationConfig
}

export interface SortOption {
  /** The API ordering value: `title` or `-title`. */
  value: string
  label: string
}

export interface CrudConfig {
  /** Display name of the model, for example `Note`. */
  name: string
  /** URL and route-name prefix: routes are `${route}-list`, `-detail`, `-create`, `-edit`. */
  route: string
  /** API collection, for example `/api/notes/`. */
  collection: string
  fields: FieldConfig[]
  list: {
    /** Field shown as the row title when the API sends no `label`. */
    primary: string
    /** Fields joined into the row subtitle. */
    secondary: string[]
  }
  /** Filters offered in the Filter panel; empty hides the Filter button. */
  filters: FilterConfig[]
  /** Show the search box (the viewset has search fields). */
  search: boolean
  /** Sort options; empty hides the Sort button. */
  sorts: SortOption[]
}
