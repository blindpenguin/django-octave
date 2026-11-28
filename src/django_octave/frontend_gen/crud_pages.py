"""Render CRUD Vue pages for a ResourceSpec into frontend/."""

from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from django_octave.frontend_gen.crud_types import CrudField, ResourceSpec
from django_octave.frontend_gen.locales import merge_model
from django_octave.naming import humanize_field_label

CRUD_TEMPLATES_ROOT = (
    Path(__file__).resolve().parent.parent / "templates" / "frontend_crud"
)

_BASE_PAGES = (
    ("ListView.vue", "pages/ListView.vue.j2"),
    ("DetailView.vue", "pages/DetailView.vue.j2"),
)
_FORM_PAGES = (
    ("CreateView.vue", "pages/CreateView.vue.j2"),
    ("EditView.vue", "pages/EditView.vue.j2"),
)


def _field_context(f: CrudField) -> dict[str, object]:
    return {
        "name": f.name,
        "label": humanize_field_label(f.name),
        "kind": f.kind,
        "required": f.required,
        "related_plural": f.related_plural,
        "related_label_field": f.related_label_field,
    }


def _list_row_fields(
    spec: ResourceSpec,
    list_fields: list[CrudField],
) -> tuple[str, list[CrudField]]:
    """Pick primary field name and up to two secondary fields for list rows."""
    names = {f.name for f in spec.fields}
    if spec.label_field in names:
        primary = spec.label_field
    elif list_fields:
        primary = list_fields[0].name
    else:
        primary = "id"
    secondary = [f for f in list_fields if f.name != primary][:2]
    return primary, secondary


def _template_context(spec: ResourceSpec) -> dict[str, object]:
    writable = [f for f in spec.fields if f.kind != "readonly"]
    list_fields = writable[:6] or list(spec.fields)[:6]
    primary_field, secondary_fields = _list_row_fields(spec, list_fields)
    return {
        "model_name": spec.model_name,
        "model_snake": spec.model_snake,
        "model_plural": spec.model_plural,
        "api_collection": spec.api_collection,
        "label_field": spec.label_field,
        "primary_field": primary_field,
        "secondary_fields": [_field_context(f) for f in secondary_fields],
        "fields": [_field_context(f) for f in spec.fields],
        "writable_fields": [_field_context(f) for f in writable],
        "list_fields": [_field_context(f) for f in list_fields],
        "has_fk": any(f.kind == "fk" for f in writable),
        "filters": list(spec.filters),
        "sorts": list(spec.sorts),
        "search": spec.search,
        "form_mode": spec.form_mode,
    }


def create_crud_environment() -> Environment:
    if not CRUD_TEMPLATES_ROOT.is_dir():
        raise FileNotFoundError(f"CRUD templates missing: {CRUD_TEMPLATES_ROOT}")
    return Environment(
        loader=FileSystemLoader(CRUD_TEMPLATES_ROOT),
        undefined=StrictUndefined,
        autoescape=select_autoescape(enabled_extensions=()),
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )


def render_crud_pages(
    frontend_dir: Path,
    spec: ResourceSpec,
    *,
    force: bool = False,
    removed: list[Path] | None = None,
) -> list[Path]:
    """Render the pages of a model under ``src/pages/<plural>/``.

    List and Detail always; Create and Edit only in ``page`` mode. In ``modal`` mode the
    generated Create and Edit pages of an earlier ``page`` run are deleted (with ``force``,
    the only way to get here again) and appended to ``removed``.
    """
    if not spec.fields:
        raise ValueError(
            f"{spec.app_name}.{spec.model_name}: no fields — enrich ResourceSpec first"
        )

    page_dir = frontend_dir / "src" / "pages" / spec.model_plural
    list_path = page_dir / "ListView.vue"
    if list_path.is_file() and not force:
        raise FileExistsError(
            f"CRUD pages already exist at {page_dir}. Use --force to refresh."
        )

    env = create_crud_environment()
    ctx = _template_context(spec)
    written: list[Path] = []

    models_dir = frontend_dir / "src" / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    config = models_dir / f"{spec.model_plural}.ts"
    config.write_text(
        env.get_template("models/config.ts.j2").render(ctx), encoding="utf-8"
    )
    written.append(config)
    # The model's texts (name, plural, field labels) live in the locale files.
    written.extend(merge_model(frontend_dir, spec, overwrite=force))

    page_dir.mkdir(parents=True, exist_ok=True)
    modal = spec.form_mode == "modal"
    if modal:
        for dest_name, _template in _FORM_PAGES:
            stale = page_dir / dest_name
            if stale.is_file():
                stale.unlink()
                if removed is not None:
                    removed.append(stale)
    templates = _BASE_PAGES if modal else (*_BASE_PAGES, *_FORM_PAGES)
    for dest_name, template_name in templates:
        dest = page_dir / dest_name
        dest.write_text(env.get_template(template_name).render(ctx), encoding="utf-8")
        written.append(dest)
    return written
