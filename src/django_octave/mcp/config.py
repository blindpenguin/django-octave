"""Where the MCP server may work: one allowed root directory."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from django_octave.errors import OctaveError

ENV_ROOT = "DJANGO_OCTAVE_MCP_ROOT"
"""Environment variable that names the allowed root when ``--root`` is not given."""


class InvalidRootError(OctaveError, ValueError):
    """Raised when the allowed root is not an existing directory."""


@dataclass(frozen=True, slots=True)
class McpConfig:
    """Settings of one server run."""

    root: Path
    """Absolute, symlink-resolved directory every tool call is confined to."""

    @classmethod
    def resolve(
        cls,
        root: str | Path | None = None,
        *,
        environ: Mapping[str, str] | None = None,
        cwd: Path | None = None,
    ) -> McpConfig:
        """Pick the root: ``root`` if given, else ``$DJANGO_OCTAVE_MCP_ROOT``, else ``cwd``.

        Raises :class:`InvalidRootError` if the chosen path is not an existing directory.
        """
        env = os.environ if environ is None else environ
        if root is not None:
            chosen = Path(root)
        elif env.get(ENV_ROOT):
            chosen = Path(env[ENV_ROOT])
        else:
            chosen = Path.cwd() if cwd is None else cwd
        resolved = chosen.expanduser().resolve()
        if not resolved.is_dir():
            msg = f"The allowed root {str(chosen)!r} is not an existing directory"
            raise InvalidRootError(msg)
        return cls(root=resolved)
