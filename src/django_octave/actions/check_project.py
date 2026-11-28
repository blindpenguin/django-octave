"""``check_project``: the doctor as a read-only tool (``django-octave doctor`` is its command)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from django_octave.actions.base import PROJECT_PATH_HELP, Query, arg_field


@dataclass(frozen=True, slots=True)
class CheckProjectArgs:
    path: Path = arg_field(PROJECT_PATH_HELP, default=Path("."))
    strict: bool = arg_field(
        "Also treat warnings as failing: `ok` is false when there is any warning.",
        default=False,
    )


def run(args: CheckProjectArgs) -> Mapping[str, object]:
    # Imported here: the doctor reads the agent targets, which import this registry.
    from django_octave.doctor import diagnose

    root = Path(args.path).expanduser().resolve()
    if not root.is_dir():
        msg = "The project path is not a directory"
        raise NotADirectoryError(msg)
    return diagnose(root, strict=args.strict).as_dict()


QUERY = Query(
    name="check_project",
    summary=(
        "Check a generated project's structure by reading its files: layout, "
        "INSTALLED_APPS and URLs, API parts, multitenancy, the frontend and recorded "
        "agents. Each finding has a code, a severity (error, warning, info), a path, "
        "a message and a hint. Changes nothing, runs no project code."
    ),
    args=CheckProjectArgs,
    run=run,
)
