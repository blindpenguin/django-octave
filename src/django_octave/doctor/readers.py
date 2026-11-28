"""Small readers for the Python files the checks look at (libcst, no regex on code)."""

from __future__ import annotations

from dataclasses import dataclass, field

import libcst as cst

from django_octave.project.cst_edit import string_value


@dataclass(frozen=True, slots=True)
class ClassInfo:
    """What the checks need to know about one top-level class."""

    name: str
    bases: tuple[str, ...]
    """The last name of each base (``viewsets.ModelViewSet`` is ``ModelViewSet``)."""
    abstract: bool = False
    """``Meta.abstract = True``."""
    meta_model: str | None = None
    """``Meta.model`` for a serializer."""
    queryset_model: str | None = None
    """The model a viewset's ``queryset = Model.objects...`` starts from."""
    serializer_class: str | None = None
    attributes: frozenset[str] = field(default_factory=frozenset)


def _last_name(node: cst.BaseExpression) -> str | None:
    if isinstance(node, cst.Name):
        return node.value
    if isinstance(node, cst.Attribute):
        return node.attr.value
    return None


def _root_name(node: cst.BaseExpression) -> str | None:
    """The leftmost name of ``Model.objects.filter(...)``: ``Model``."""
    while True:
        if isinstance(node, cst.Name):
            return node.value
        if isinstance(node, cst.Attribute):
            node = node.value
        elif isinstance(node, cst.Call):
            node = node.func
        else:
            return None


def _assignments(body: cst.BaseSuite) -> list[tuple[str, cst.BaseExpression]]:
    found: list[tuple[str, cst.BaseExpression]] = []
    for statement in getattr(body, "body", ()):
        if not isinstance(statement, cst.SimpleStatementLine):
            continue
        for small in statement.body:
            if isinstance(small, cst.Assign):
                for target in small.targets:
                    if isinstance(target.target, cst.Name):
                        found.append((target.target.value, small.value))
            elif isinstance(small, cst.AnnAssign) and small.value is not None:
                if isinstance(small.target, cst.Name):
                    found.append((small.target.value, small.value))
    return found


def _meta(node: cst.ClassDef) -> dict[str, cst.BaseExpression]:
    for statement in getattr(node.body, "body", ()):
        if isinstance(statement, cst.ClassDef) and statement.name.value == "Meta":
            return dict(_assignments(statement.body))
    return {}


def _class_info(node: cst.ClassDef) -> ClassInfo:
    bases = tuple(
        name for arg in node.bases if (name := _last_name(arg.value)) is not None
    )
    assigned = dict(_assignments(node.body))
    meta = _meta(node)
    abstract = meta.get("abstract")
    meta_model = meta.get("model")
    queryset = assigned.get("queryset")
    serializer = assigned.get("serializer_class")
    return ClassInfo(
        name=node.name.value,
        bases=bases,
        abstract=isinstance(abstract, cst.Name) and abstract.value == "True",
        meta_model=_last_name(meta_model) if meta_model is not None else None,
        queryset_model=_root_name(queryset) if queryset is not None else None,
        serializer_class=(_last_name(serializer) if serializer is not None else None),
        attributes=frozenset(assigned),
    )


def classes(module: cst.Module) -> list[ClassInfo]:
    """The top-level classes of ``module`` in file order."""
    return [_class_info(n) for n in module.body if isinstance(n, cst.ClassDef)]


def is_model(info: ClassInfo) -> bool:
    """A concrete Django model: a base ending in ``Model``, not abstract."""
    return not info.abstract and any(base.endswith("Model") for base in info.bases)


def is_viewset(info: ClassInfo) -> bool:
    return any(base.endswith("ViewSet") for base in info.bases)


class _Includes(cst.CSTVisitor):
    def __init__(self) -> None:
        self.targets: set[str] = set()

    def visit_Call(self, node: cst.Call) -> bool:
        func = node.func
        if (
            isinstance(func, cst.Name)
            and func.value == "include"
            and node.args
            and node.args[0].keyword is None
        ):
            value = string_value(node.args[0].value)
            if value is not None:
                self.targets.add(value)
        return True


def include_targets(module: cst.Module) -> set[str]:
    """The dotted module of every ``include("...")`` call in ``module``."""
    visitor = _Includes()
    module.visit(visitor)
    return visitor.targets
