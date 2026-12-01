"""Render the text of generated test files from ``templates/tests/``."""

from __future__ import annotations

from functools import cache
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

TEXT_TEMPLATES_ROOT = Path(__file__).resolve().parent.parent / "templates" / "tests"


@cache
def _environment(root: Path) -> Environment:
    return Environment(
        loader=FileSystemLoader(root),
        undefined=StrictUndefined,
        autoescape=select_autoescape(enabled_extensions=()),
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )


def _render(root: Path, name: str, values: dict[str, object]) -> str:
    return _environment(root).get_template(name).render(values)


def render_text(name: str, **values: object) -> str:
    """Render ``templates/tests/<name>``.

    A missing template or an undefined variable raises (``TemplateNotFound``,
    ``UndefinedError``); nothing is partly rendered.
    """
    return _render(TEXT_TEMPLATES_ROOT, name, values)
