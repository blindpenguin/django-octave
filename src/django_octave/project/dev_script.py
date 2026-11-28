"""Write ``scripts/dev.py`` into a project that does not have it yet."""

from __future__ import annotations

import shutil
from pathlib import Path

DEV_SCRIPT_TEMPLATE = (
    Path(__file__).resolve().parent.parent
    / "templates"
    / "project"
    / "scripts"
    / "dev.py"
)
DEV_SCRIPT = Path("scripts") / "dev.py"


def write_dev_script(root: Path) -> list[Path]:
    """Copy the start script into ``root``; an existing one is never replaced.

    Returns the file written, or an empty list when the project already has one.
    """
    dest = root / DEV_SCRIPT
    if dest.exists():
        return []
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(DEV_SCRIPT_TEMPLATE, dest)
    return [dest]
