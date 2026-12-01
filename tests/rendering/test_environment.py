"""``make_environment`` is the only place that builds a Jinja environment."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from jinja2 import UndefinedError

from django_octave.rendering.environment import make_environment

PACKAGE = Path(__file__).resolve().parents[2] / "src" / "django_octave"
FACTORY_MODULE = PACKAGE / "rendering" / "environment.py"


def _render(root: Path, text: str, **values: object) -> str:
    (root / "t.j2").write_text(text, encoding="utf-8")
    return make_environment(root).get_template("t.j2").render(values)


def test_an_undefined_variable_raises(tmp_path: Path) -> None:
    with pytest.raises(UndefinedError):
        _render(tmp_path, "{{ missing }}\n")


def test_the_trailing_newline_is_kept(tmp_path: Path) -> None:
    assert _render(tmp_path, "x = {{ v }}\n", v=1) == "x = 1\n"


def test_block_tags_on_their_own_line_leave_no_blank_line(tmp_path: Path) -> None:
    text = "a\n    {% if flag %}\nb\n    {% endif %}\nc\n"

    assert _render(tmp_path, text, flag=True) == "a\nb\nc\n"
    assert _render(tmp_path, text, flag=False) == "a\nc\n"


def test_nothing_is_escaped(tmp_path: Path) -> None:
    assert _render(tmp_path, "{{ v }}\n", v="<a & b>") == "<a & b>\n"


def test_a_missing_directory_raises_and_names_it(tmp_path: Path) -> None:
    missing = tmp_path / "nope"

    with pytest.raises(FileNotFoundError, match="nope"):
        make_environment(missing)


def _modules_that_build_an_environment() -> set[str]:
    found: set[str] = set()
    for path in sorted(PACKAGE.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            name = func.id if isinstance(func, ast.Name) else None
            if isinstance(func, ast.Attribute):
                name = func.attr
            if name == "Environment":
                found.add(path.relative_to(PACKAGE).as_posix())
    return found


@pytest.mark.xfail(
    strict=True, reason="the callers move to make_environment in later tasks"
)
def test_only_the_factory_builds_an_environment() -> None:
    assert _modules_that_build_an_environment() == {
        FACTORY_MODULE.relative_to(PACKAGE).as_posix()
    }
