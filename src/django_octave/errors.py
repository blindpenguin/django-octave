"""Base class for every expected, user-facing generator failure.

Commands turn an :class:`OctaveError` into a red message and exit code 1. Each domain
exception also keeps its built-in base (``ValueError`` or ``FileExistsError``), so code
and tests that catch those still work. Kept free of other ``django_octave`` imports so
every layer can use it without import cycles.
"""

from __future__ import annotations

from typing import Any, ClassVar


class OctaveError(Exception):
    """An expected failure that is reported to the user without a traceback.

    ``code`` is the stable identifier other entry points (the MCP server) report next
    to the message. It defaults to the class name; set ``code`` on a subclass to keep
    the identifier when the class is renamed.
    """

    code: ClassVar[str] = "OctaveError"

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        if "code" not in cls.__dict__:
            cls.code = cls.__name__


class MissingArgumentError(OctaveError, ValueError):
    """A required argument was not given and the caller cannot be asked for it."""


class PathOutsideRootError(OctaveError, ValueError):
    """A path resolves outside the root a caller is confined to."""


EXPECTED_ERRORS: tuple[type[Exception], ...] = (
    OctaveError,
    ValueError,
    FileNotFoundError,
    FileExistsError,
    NotADirectoryError,
)
"""The failures a user can cause; anything else is a bug and keeps its traceback."""
