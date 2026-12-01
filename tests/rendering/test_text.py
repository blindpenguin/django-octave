"""``render_text`` renders strictly and keeps whitespace as written."""

from __future__ import annotations

from pathlib import Path

import pytest
from jinja2 import TemplateNotFound, UndefinedError

from django_octave.rendering.text import (
    TEXT_TEMPLATES_ROOT,
    _render,
    render_text,
)


def test_renders_values_and_keeps_the_trailing_newline(tmp_path: Path) -> None:
    (tmp_path / "t.py.j2").write_text("x = {{ value }}\n", encoding="utf-8")

    assert _render(tmp_path, "t.py.j2", {"value": 3}) == "x = 3\n"


def test_block_tags_leave_no_blank_lines(tmp_path: Path) -> None:
    (tmp_path / "t.py.j2").write_text(
        "a\n{% if flag %}\nb\n{% endif %}\nc\n", encoding="utf-8"
    )

    assert _render(tmp_path, "t.py.j2", {"flag": True}) == "a\nb\nc\n"
    assert _render(tmp_path, "t.py.j2", {"flag": False}) == "a\nc\n"


def test_raw_text_with_braces_is_not_interpreted(tmp_path: Path) -> None:
    # Idiom: text starts right after "raw %}", and "endraw" has a line of its own.
    (tmp_path / "t.py.j2").write_text(
        '{% raw %}data = {"pk": 1}\nmore = {}\n{% endraw %}\nnext = 1\n',
        encoding="utf-8",
    )

    assert _render(tmp_path, "t.py.j2", {}) == 'data = {"pk": 1}\nmore = {}\nnext = 1\n'


def test_a_block_tag_at_the_end_of_a_line_swallows_that_newline(
    tmp_path: Path,
) -> None:
    # trim_blocks: keep raw/if tags on lines of their own, never after text.
    (tmp_path / "t.py.j2").write_text(
        "a = {% if flag %}1{% endif %}\nb = 2\n", encoding="utf-8"
    )

    assert _render(tmp_path, "t.py.j2", {"flag": True}) == "a = 1b = 2\n"


def test_a_missing_variable_raises(tmp_path: Path) -> None:
    (tmp_path / "t.py.j2").write_text("{{ missing }}\n", encoding="utf-8")

    with pytest.raises(UndefinedError):
        _render(tmp_path, "t.py.j2", {})


def test_an_unknown_template_raises() -> None:
    with pytest.raises(TemplateNotFound):
        render_text("does_not_exist.py.j2")


def test_the_templates_root_is_inside_the_package() -> None:
    assert TEXT_TEMPLATES_ROOT.parts[-3:] == ("django_octave", "templates", "tests")
