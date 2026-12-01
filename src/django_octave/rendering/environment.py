"""The one place that builds a Jinja environment for generated text."""

from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape


def make_environment(root: Path) -> Environment:
    """Return the environment used for every template directory of the generator.

    Undefined variables raise, a trailing newline is kept, and block tags on a line of
    their own leave no blank line (``trim_blocks``, ``lstrip_blocks``). Nothing is
    escaped: the output is source code, not HTML.
    """
    if not root.is_dir():
        msg = f"Template directory missing: {root}"
        raise FileNotFoundError(msg)
    return Environment(
        loader=FileSystemLoader(root),
        undefined=StrictUndefined,
        autoescape=select_autoescape(enabled_extensions=()),
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )
