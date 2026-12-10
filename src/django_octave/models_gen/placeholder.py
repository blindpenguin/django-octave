"""Whether a model is still the untouched placeholder that ``add`` wrote.

``add-model`` replaces such a model without ``--force``. The expected classes are
rendered from the app templates, so they cannot drift from what ``add`` writes.
"""

from __future__ import annotations

import ast
import io
import tokenize
from pathlib import Path

from django_octave.rendering.app_writer import APP_TEMPLATES_ROOT
from django_octave.rendering.environment import make_environment

# The stub files and the suffix of the class each one holds for the model.
_STUBS = (
    ("models.py", ""),
    ("serializers.py", "Serializer"),
    ("admin.py", "Admin"),
    ("views.py", "ViewSet"),
)


def _comments(lines: list[str]) -> list[str]:
    source = "\n".join(line.strip() for line in lines)
    tokens = tokenize.generate_tokens(io.StringIO(source).readline)
    return [t.string for t in tokens if t.type == tokenize.COMMENT]


def _fingerprints(source: str, class_name: str) -> list[tuple[str, list[str]]]:
    """Syntax tree and comments of every top-level class ``class_name``.

    The tree ignores layout and quote style; comments are compared separately.
    """
    lines = source.splitlines()
    found: list[tuple[str, list[str]]] = []
    for node in ast.parse(source).body:
        if not isinstance(node, ast.ClassDef) or node.name != class_name:
            continue
        start = min([node.lineno, *(d.lineno for d in node.decorator_list)]) - 1
        end = node.end_lineno or node.lineno
        # Indented comments after the last statement still belong to the class.
        while end < len(lines) and (
            not lines[end].strip()
            or (lines[end][0] in " \t" and lines[end].lstrip().startswith("#"))
        ):
            end += 1
        found.append((ast.dump(node), _comments(lines[start:end])))
    return found


def placeholder_blocker(
    app_dir: Path, *, app_name: str, model_name: str, use_multitenancy: bool
) -> str | None:
    """Why ``model_name`` may not be replaced without ``--force``; None if it may.

    It may when the app has no migration, the model is what ``add`` writes, and its
    serializer, admin class and viewset are each missing or unchanged.
    """
    migrations = sorted(
        p.name for p in (app_dir / "migrations").glob("*.py") if p.name != "__init__.py"
    )
    if migrations:
        return f"the app already has a migration ({migrations[0]})"

    env = make_environment(APP_TEMPLATES_ROOT)
    mapping = {
        "app_name": app_name,
        "model_name": model_name,
        "use_multitenancy": use_multitenancy,
    }
    for filename, suffix in _STUBS:
        class_name = f"{model_name}{suffix}"
        path = app_dir / filename
        if not path.is_file():
            continue
        try:
            actual = _fingerprints(path.read_text(encoding="utf-8"), class_name)
        except SyntaxError, ValueError, tokenize.TokenError:
            return f"{filename} cannot be parsed"
        if not actual and suffix:
            continue
        rendered = env.get_template(f"{filename}.j2").render(mapping)
        if actual != _fingerprints(rendered, class_name):
            return f"{class_name} in {filename} is not the one that add wrote"
    return None
