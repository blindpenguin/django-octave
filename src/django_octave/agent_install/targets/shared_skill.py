"""The skill, installed once where several agents look for it, and the text that points to it."""

from __future__ import annotations

from collections.abc import Iterator
from importlib.resources.abc import Traversable
from pathlib import Path

from django_octave.agent_assets import SKILL_NAME, skill_root
from django_octave.agent_install.base import PlannedFile, Whole

SHARED_SKILLS_DIR = ".agents/skills"
"""A skills directory that several agents read (Codex, Copilot, Devin, Vibe)."""


def _files(
    node: Traversable, prefix: tuple[str, ...] = ()
) -> Iterator[tuple[tuple[str, ...], str]]:
    for child in sorted(node.iterdir(), key=lambda c: c.name):
        if child.name == "__pycache__":
            continue
        if child.is_dir():
            yield from _files(child, (*prefix, child.name))
        else:
            yield (*prefix, child.name), child.read_text(encoding="utf-8")


def skill_files(root: Path, skills_dir: str = SHARED_SKILLS_DIR) -> list[PlannedFile]:
    """Every file of the packaged skill, planned under ``<root>/<skills_dir>/django-octave``.

    Several targets plan the same files; applying them once and finding them unchanged
    the second time is what "installed once" means.
    """
    base = root / skills_dir / SKILL_NAME
    return [
        PlannedFile(base.joinpath(*parts), Whole(text))
        for parts, text in _files(skill_root())
    ]


def instructions(skill_path: str | None = None) -> str:
    """The short, agent-neutral instructions that go into AGENTS.md or a rule file."""
    lines = [
        "## django-octave",
        "",
        "This project is generated and extended with django-octave. Use its generators "
        "instead of writing the same boilerplate by hand.",
        "",
        "- Preview before you write: the tools preview by default (`dry_run`), and the "
        "command line has `--dry-run`. Read the preview, then write.",
        "- Do not pass `force=true` or `--force` unless you mean to replace what exists.",
        "- Run Python through uv (`uv run python manage.py check`, `uv run pytest`, "
        "`uv add <package>`), never the bare `python`, `pip` or `pytest`: the system "
        "Python does not have this project's packages.",
        "- Start the project with `uv run python scripts/dev.py` (the API and, if there "
        "is one, the frontend). It applies existing migrations; it does not generate "
        "migrations or create a superuser.",
        "- User-facing texts of the frontend live in `frontend/src/locales/*.json`; add new "
        "texts there and show them with `t('key')`, never as literal text in a component.",
        "- `.octave.toml` records how the project was generated; commit it.",
    ]
    if skill_path:
        lines.append(f"- The full workflow and every command are in `{skill_path}`.")
    return "\n".join(lines)
