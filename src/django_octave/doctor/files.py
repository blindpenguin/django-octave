"""Reading a project's files for the doctor, in one place.

Checks never open a path themselves. A path that resolves outside the project is treated
as missing and reported once; a file that cannot be read as UTF-8 or parsed as Python is
reported once and then treated as unavailable, so the checks that need it are skipped
and the others still run. Every read is cached.
"""

from __future__ import annotations

from pathlib import Path

import libcst as cst

from django_octave.doctor.catalog import finding
from django_octave.doctor.findings import Finding

_MISSING = object()


class ProjectFiles:
    """Confined, cached access to the files under one project root."""

    def __init__(self, root: Path) -> None:
        self.root = root.expanduser().resolve()
        self._texts: dict[str, object] = {}
        self._modules: dict[str, cst.Module | None] = {}
        self._problems: dict[tuple[str, str], Finding] = {}

    @property
    def problems(self) -> list[Finding]:
        """Findings about reading itself (outside paths, unparsable files), in order."""
        return list(self._problems.values())

    def resolve(self, rel: str) -> Path | None:
        """The real path of ``rel``, or ``None`` when it leaves the project."""
        path = (self.root / rel).resolve()
        if path != self.root and not path.is_relative_to(self.root):
            self._problems.setdefault(
                ("path.outside-project", rel),
                finding(
                    "path.outside-project",
                    rel,
                    f"{rel} resolves outside the project and was not read",
                ),
            )
            return None
        return path

    def exists(self, rel: str) -> bool:
        path = self.resolve(rel)
        return path is not None and path.exists()

    def is_file(self, rel: str) -> bool:
        path = self.resolve(rel)
        return path is not None and path.is_file()

    def is_dir(self, rel: str) -> bool:
        path = self.resolve(rel)
        return path is not None and path.is_dir()

    def listing(self, rel: str) -> list[str]:
        """The sorted names inside directory ``rel`` (empty when it is not one)."""
        path = self.resolve(rel)
        if path is None or not path.is_dir():
            return []
        return sorted(entry.name for entry in path.iterdir())

    def text(self, rel: str) -> str | None:
        """The text of file ``rel``; ``None`` when it is missing, outside or not UTF-8."""
        cached = self._texts.get(rel, _MISSING)
        if cached is not _MISSING:
            return cached  # type: ignore[return-value]
        value: str | None = None
        path = self.resolve(rel)
        if path is not None and path.is_file():
            try:
                value = path.read_bytes().decode("utf-8")
            except UnicodeDecodeError:
                self._unparsable(rel, "is not UTF-8 text")
            except OSError as exc:
                self._unparsable(rel, f"cannot be read ({exc.strerror or exc})")
        self._texts[rel] = value
        return value

    def module(self, rel: str) -> cst.Module | None:
        """The parsed Python file ``rel``; ``None`` when missing or not valid Python."""
        if rel in self._modules:
            return self._modules[rel]
        parsed: cst.Module | None = None
        source = self.text(rel)
        if source is not None:
            try:
                parsed = cst.parse_module(source)
            except cst.ParserSyntaxError as exc:
                self._unparsable(rel, f"has a syntax error ({exc.message})")
        self._modules[rel] = parsed
        return parsed

    def _unparsable(self, rel: str, why: str) -> None:
        self._problems.setdefault(
            ("file.unparsable", rel),
            finding("file.unparsable", rel, f"{rel} {why}"),
        )
