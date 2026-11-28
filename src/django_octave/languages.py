"""Language codes for ``--locale`` (no dependencies, so any layer can import it)."""

from __future__ import annotations

import re

from django_octave.errors import OctaveError

DEFAULT_LOCALE = "en"
BUNDLED = frozenset({"en", "de"})
"""Languages with a translation shipped by django-octave."""

_CODE_RE = re.compile(r"^[a-z]{2,3}(-[A-Za-z]{2,4})?$")


class LocaleError(OctaveError, ValueError):
    """Raised for an invalid language code or an unusable locale file."""


def parse_locales(text: str | None) -> list[str]:
    """``"en, de"`` to ``["en", "de"]``: validated, de-duplicated, ``en`` by default."""
    if text is None or not text.strip():
        return [DEFAULT_LOCALE]
    codes: list[str] = []
    for raw in text.split(","):
        code = raw.strip()
        if not _CODE_RE.fullmatch(code):
            msg = (
                f"Invalid language code {code!r}. Use letters such as en, de or pt-BR, "
                "separated by commas."
            )
            raise LocaleError(msg)
        if code not in codes:
            codes.append(code)
    return codes


def untranslated(codes: list[str]) -> list[str]:
    """The codes that have only English placeholder texts."""
    return [code for code in codes if code not in BUNDLED]
