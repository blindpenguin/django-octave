"""Files the agent installer copies into a user's project: the skill and its references."""

from importlib.resources import files
from importlib.resources.abc import Traversable

SKILL_NAME = "django-octave"


def skill_root() -> Traversable:
    """The packaged skill directory (SKILL.md and references/), wherever it is installed.

    Read through ``importlib.resources`` so it also works from a wheel or a zip, where
    there is no ``__file__`` path to open.
    """
    return files(__name__) / "skills" / SKILL_NAME


def plugin_templates() -> Traversable:
    """The hand-written plugin files (``plugin.json``, ``marketplace.json``).

    ``scripts/sync_agent_assets.py`` copies them, with the skill and a generated
    ``.mcp.json``, into the plugin folder of the repository.
    """
    return files(__name__) / "plugin"
