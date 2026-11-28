"""Agents: what the marker says was set up still has its files."""

from __future__ import annotations

from django_octave.doctor.catalog import finding
from django_octave.doctor.facts import Facts
from django_octave.doctor.files import ProjectFiles
from django_octave.doctor.findings import Finding


def check(files: ProjectFiles, facts: Facts) -> list[Finding]:
    if facts.marker is None or facts.marker_state != "ok" or not facts.marker.agents:
        return []
    # Imported here: the agent targets import the action registry.
    from django_octave.agent_install.base import InstallOptions
    from django_octave.agent_install.targets import UnknownTargetError, get_target

    found: list[Finding] = []
    for name in facts.marker.agents:
        try:
            target = get_target(name)
        except UnknownTargetError:
            continue  # recorded by a newer django-octave with more targets: not ours to judge
        plan = target.plan(InstallOptions(target=target.name, root=files.root))
        missing = sorted(
            planned.path.relative_to(files.root).as_posix()
            for planned in plan.files
            if not planned.user_level
            and not files.exists(planned.path.relative_to(files.root).as_posix())
        )
        if missing:
            found.append(
                finding(
                    "agents.files-missing",
                    missing[0],
                    f"the {target.name} agent is recorded in .octave.toml but "
                    f"{len(missing)} of its files are missing: {', '.join(missing)}",
                    agent=target.name,
                )
            )
    return found
