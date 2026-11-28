"""The shared action types: results, deltas, the Action record and field metadata."""

from __future__ import annotations

import dataclasses
import json
from dataclasses import dataclass

import pytest

from django_octave.actions.base import (
    Action,
    ActionOutcome,
    ActionResult,
    FileChange,
    FileDelta,
    arg_field,
)


def _result() -> ActionResult:
    deltas = [
        FileDelta("b.py", FileChange.CREATED, "+x"),
        FileDelta("a.py", FileChange.CREATED),
        FileDelta("m.py", FileChange.MODIFIED, "-1\n+2"),
        FileDelta("same.py", FileChange.REWRITTEN_SAME),
        FileDelta("gone.py", FileChange.DELETED),
    ]
    outcome = ActionOutcome(notes=("note",), next_steps=("cd {project_root}",))
    return ActionResult.from_deltas(deltas, dry_run=True, outcome=outcome)


def test_from_deltas_groups_and_sorts_by_kind() -> None:
    result = _result()
    assert result.created == ("a.py", "b.py")
    assert result.modified == ("m.py",)
    assert result.unchanged == ("same.py",)
    assert result.deleted == ("gone.py",)
    assert result.diffs == {"b.py": "+x", "m.py": "-1\n+2"}
    assert result.notes == ("note",)
    assert result.next_steps == ("cd {project_root}",)
    assert result.ok is True
    assert result.dry_run is True


def test_from_deltas_without_deltas_or_outcome_is_empty() -> None:
    result = ActionResult.from_deltas([], dry_run=False)
    assert result.created == result.modified == result.unchanged == result.deleted == ()
    assert result.diffs == {}
    assert result.notes == result.next_steps == ()


def test_to_dict_is_the_documented_wire_format_and_json_serializable() -> None:
    data = _result().to_dict()
    assert list(data) == [
        "ok",
        "dry_run",
        "created",
        "modified",
        "unchanged",
        "deleted",
        "diffs",
        "notes",
        "next_steps",
    ]
    assert data["created"] == ["a.py", "b.py"]
    assert json.loads(json.dumps(data)) == data


def test_result_and_delta_are_frozen() -> None:
    with pytest.raises(dataclasses.FrozenInstanceError):
        _result().ok = False  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        FileDelta("a", FileChange.CREATED).path = "b"  # type: ignore[misc]


def test_file_change_values_are_the_wire_words() -> None:
    assert {kind.value for kind in FileChange} == {
        "created",
        "modified",
        "deleted",
        "unchanged",
    }


@dataclass(frozen=True, slots=True)
class _Args:
    name: str = arg_field("The name.")
    force: bool = arg_field("Replace it.", default=False)
    tags: list[str] = arg_field("Tags.", default_factory=list)


def test_arg_field_records_the_description_and_defaults() -> None:
    fields = {f.name: f for f in dataclasses.fields(_Args)}
    assert fields["name"].metadata["description"] == "The name."
    assert fields["name"].default is dataclasses.MISSING
    assert fields["force"].default is False
    assert fields["tags"].default_factory() == []
    assert _Args(name="x").tags == []


def test_action_cli_name_defaults_to_dashes_and_can_be_overridden() -> None:
    def run(_args: object) -> ActionOutcome:
        return ActionOutcome()

    plain = Action(name="add_model", summary="s", args=_Args, run=run)
    renamed = Action(
        name="new_project", summary="s", args=_Args, run=run, command="new"
    )
    assert plain.cli_name == "add-model"
    assert renamed.cli_name == "new"
    assert plain.writes is True
    assert plain.force_field is None
