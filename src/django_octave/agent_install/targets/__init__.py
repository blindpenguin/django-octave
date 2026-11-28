"""The agents django-octave can set up, found by scanning this package.

A target is a module here that defines ``TARGET``; adding an agent is adding a module.
``shared_skill`` is machinery the targets use, not a target.
"""

from __future__ import annotations

import importlib
import pkgutil

from django_octave.agent_install.base import Target
from django_octave.errors import OctaveError

HELPER_MODULES = frozenset({"shared_skill", "server_entry"})


class UnknownTargetError(OctaveError, ValueError):
    """Raised when a target name is not one of the known agents."""


def _discover() -> dict[str, Target]:
    found: dict[str, Target] = {}
    for info in pkgutil.iter_modules(__path__):
        if info.name.startswith("_") or info.name in HELPER_MODULES:
            continue
        module = importlib.import_module(f"{__name__}.{info.name}")
        target = getattr(module, "TARGET", None)
        if not isinstance(target, Target):
            msg = f"{module.__name__} defines no TARGET; add it to HELPER_MODULES if it is not a target"
            raise ValueError(msg)
        for name in (target.name, *target.aliases):
            if name in found:
                msg = f"Two targets use the name {name!r}"
                raise ValueError(msg)
            found[name] = target
    return found


_BY_NAME = _discover()
TARGETS: dict[str, Target] = dict(
    sorted({t.name: t for t in _BY_NAME.values()}.items())
)
"""Every target by its own name, sorted."""


def get_target(name: str) -> Target:
    """The target called ``name`` (or one of its aliases)."""
    try:
        return _BY_NAME[name.strip().lower()]
    except KeyError:
        msg = f"Unknown target {name!r}. Choose one of: {', '.join(TARGETS)}"
        raise UnknownTargetError(msg) from None
