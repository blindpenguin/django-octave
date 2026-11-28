"""Text derived from the tool registry and the field catalog, shared by the skill and the rules.

The skill's generated blocks (``scripts/sync_agent_assets.py``) and the rule files an
installer writes are built from these functions, so they list the same tools and types.
"""

from __future__ import annotations

from django_octave.actions.base import Action
from django_octave.actions.registry import all_tools
from django_octave.fields.catalog import FIELD_TYPES


def _cell(text: object) -> str:
    """Text that is safe inside one Markdown table cell."""
    return " ".join(str(text).split()).replace("|", "\\|")


def commands_table() -> str:
    """A Markdown table: one row per tool, with its CLI command if it has one."""
    rows = ["| Tool | CLI command | Use it to |", "|---|---|---|"]
    for tool in all_tools():
        cli = f"`django-octave {tool.cli_name}`" if isinstance(tool, Action) else "none"
        rows.append(f"| `{tool.name}` | {cli} | {_cell(tool.summary)} |")
    return "\n".join(rows)


def field_type_list() -> str:
    """The field types as one inline list."""
    return ", ".join(f"`{info.name}`" for info in FIELD_TYPES)
