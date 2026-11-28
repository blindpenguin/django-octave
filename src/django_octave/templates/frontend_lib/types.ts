// django-octave:lib 1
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
}
