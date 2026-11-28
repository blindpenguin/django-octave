"""Write the shared frontend library (``frontend/src/lib/``) once per project."""

from __future__ import annotations

import re
from pathlib import Path

LIB_TEMPLATES_ROOT = (
    Path(__file__).resolve().parent.parent / "templates" / "frontend_lib"
)
LIB_DIR = Path("src") / "lib"
_HEADER = re.compile(r"django-octave:lib (\d+)")


def _read_version(path: Path) -> int | None:
    """The ``django-octave:lib <n>`` number in the first lines of a file, if any."""
    try:
        head = "\n".join(path.read_text(encoding="utf-8").splitlines()[:3])
    except OSError, UnicodeDecodeError:
        return None
    match = _HEADER.search(head)
    return int(match.group(1)) if match else None


def packaged_files() -> list[Path]:
    return sorted(p for p in LIB_TEMPLATES_ROOT.iterdir() if p.is_file())


def packaged_version() -> int:
    versions = [v for p in packaged_files() if (v := _read_version(p)) is not None]
    return max(versions, default=1)


def ensure_lib(frontend_dir: Path) -> tuple[list[Path], list[str]]:
    """Write ``src/lib/*`` unless the project already has a library.

    Returns the files written and warnings. An existing ``src/lib/`` is never changed;
    when the packaged library is newer a warning names both versions.
    """
    dest_dir = frontend_dir / LIB_DIR
    if dest_dir.is_dir() and any(dest_dir.iterdir()):
        installed = max(
            (v for p in dest_dir.iterdir() if (v := _read_version(p)) is not None),
            default=None,
        )
        warnings: list[str] = []
        if installed is None or installed < packaged_version():
            warnings.append(
                f"{dest_dir} is library version {'unknown' if installed is None else installed}; this "
                f"django-octave ships version {packaged_version()}. It was left "
                f"unchanged; compare it with the packaged files "
                f"({LIB_TEMPLATES_ROOT}) and merge what you want. Version 2 is "
                f"needed for the filters, search and sort options in the model "
                f"configs (src/models/*.ts); an older library does not build with them."
            )
        return [], warnings
    dest_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for source in packaged_files():
        dest = dest_dir / source.name
        dest.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
        written.append(dest)
    return written, []
