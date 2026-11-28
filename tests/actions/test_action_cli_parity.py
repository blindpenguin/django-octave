"""The Typer commands and the actions must describe the same arguments.

The commands keep their hand-written signatures (``--help`` text, prompts, short flags),
so nothing generates them from the action dataclasses. This test is what stops the two
from drifting: it fails when an action has no command, a command has no action, an
argument exists on one side only, or the type or default of an argument differs.

The few deliberate differences are listed once, in ``RENAMED`` and ``INVERTED``.
"""

from __future__ import annotations

import dataclasses
import enum
import inspect
import types
import typing
from collections.abc import Callable
from pathlib import Path

import pytest

from django_octave.actions.base import Action
from django_octave.actions.registry import ACTIONS
from django_octave.cli import app

# CLI parameter -> action field, where the names differ and the rule below does not apply.
# (The rule: a CLI ``<x>_name`` maps to the field ``<x>`` when there is no field of the
# exact name, so ``app_name`` is ``app`` and ``model_name`` is ``model``.)
RENAMED: dict[tuple[str, str], str] = {
    ("add_model", "field"): "fields",  # --field is repeatable and merges into fields
    ("add_viewset", "filter_fields"): "filters",
    ("add_frontend_crud", "fk_label"): "fk_labels",
    ("new_project", "agent"): "agents",  # --agent is repeatable
}
# CLI "--no-x" flags whose action field is the positive "x".
INVERTED: dict[tuple[str, str], str] = {
    ("add_serializer", "no_id"): "include_id",
    ("add_admin", "no_date_hierarchy"): "date_hierarchy",
}
# Commands that are not generators, so they have no action.
NON_ACTION_COMMANDS = frozenset({"agent-schema", "agent-install", "doctor", "check"})
# CLI parameters that are not arguments of the action.
CLI_ONLY = frozenset({"dry_run"})
# CLI comma-separated strings that the command turns into the action's list fields.
CSV_TO_LIST = frozenset(
    {
        ("add_model", "fields"),  # --fields compact specs (the merge with --field)
        ("add_serializer", "fields"),
        ("add_serializer", "read_only"),
        ("add_viewset", "filters"),
        ("add_viewset", "search"),
        ("add_viewset", "ordering"),
        ("add_admin", "list_display"),
        ("add_admin", "search"),
        ("add_admin", "list_filter"),
        ("add_admin", "ordering"),
        ("add_action", "methods"),
    }
)
# ``--fields`` on add-model exists next to the repeatable ``--field``; both feed "fields".
EXTRA_CLI_FOR_FIELD = {("add_model", "fields")}


@dataclasses.dataclass(frozen=True)
class CliParam:
    name: str
    kind: type
    default: object  # inspect.Parameter.empty when there is none


def _strip(annotation: object) -> type:
    """The plain type of a command parameter or action field (Annotated/Optional removed)."""
    if typing.get_origin(annotation) is typing.Annotated:
        annotation = typing.get_args(annotation)[0]
    origin = typing.get_origin(annotation)
    if origin in (typing.Union, types.UnionType):
        inner = [a for a in typing.get_args(annotation) if a is not type(None)]
        assert len(inner) == 1, f"unexpected union {annotation}"
        return _strip(inner[0])
    if origin is list:
        return list
    assert isinstance(annotation, type), annotation
    return annotation


def cli_params(callback: Callable[..., object]) -> list[CliParam]:
    hints = typing.get_type_hints(callback, include_extras=True)
    return [
        CliParam(name, _strip(hints[name]), parameter.default)
        for name, parameter in inspect.signature(callback).parameters.items()
    ]


def _action_default(field: dataclasses.Field[object]) -> object:
    if field.default is not dataclasses.MISSING:
        return field.default
    if field.default_factory is not dataclasses.MISSING:
        return field.default_factory()
    return inspect.Parameter.empty


def _target_field(
    action_name: str, param: str, fields: dict[str, object]
) -> str | None:
    """The action field a CLI parameter feeds, or None when there is none."""
    if (action_name, param) in INVERTED:
        return INVERTED[(action_name, param)]
    if (action_name, param) in RENAMED:
        return RENAMED[(action_name, param)]
    if param in fields:
        return param
    if param.endswith("_name") and param.removesuffix("_name") in fields:
        return param.removesuffix("_name")
    return None


def _kinds_agree(cli: type, field: type, *, csv: bool) -> bool:
    if csv:
        return cli is str and field is list
    if cli is field:
        return True
    return (issubclass(cli, enum.Enum) and cli is field) or (
        cli is Path and field is Path
    )


def parity_problems(action: Action, callback: Callable[..., object]) -> list[str]:
    """Every way ``callback`` and ``action.args`` disagree, as readable sentences."""
    problems: list[str] = []
    fields = {f.name: f for f in dataclasses.fields(action.args)}
    hints = typing.get_type_hints(action.args)
    covered: set[str] = set()

    for param in cli_params(callback):
        if param.name in CLI_ONLY:
            continue
        target = _target_field(action.name, param.name, fields)
        if target is None:
            problems.append(
                f"CLI parameter {param.name!r} has no field in {action.args.__name__}"
            )
            continue
        covered.add(target)
        field = fields[target]
        csv = (action.name, target) in CSV_TO_LIST and param.kind is str
        # --field is the repeatable form of fields: list on both sides.
        if not _kinds_agree(param.kind, _strip(hints[target]), csv=csv):
            problems.append(
                f"{param.name!r}: the CLI type {param.kind.__name__} does not match the "
                f"action field {target!r} ({_strip(hints[target]).__name__})"
            )
            continue
        # Defaults: compared only where both sides have a plain value. A CLI default of
        # None means "ask" (prompt) or "use the heuristic", which the action expresses
        # differently on purpose.
        cli_default, field_default = param.default, _action_default(field)
        if (action.name, param.name) in INVERTED and isinstance(cli_default, bool):
            cli_default = not cli_default
        if (
            cli_default is not None
            and cli_default is not inspect.Parameter.empty
            and field_default is not inspect.Parameter.empty
            and field_default is not None
            and not isinstance(field_default, list)
            and cli_default != field_default
        ):
            problems.append(
                f"{param.name!r}: the CLI default {cli_default!r} differs from the "
                f"action default {field_default!r}"
            )

    for name in fields:
        if name not in covered:
            problems.append(f"action field {name!r} has no CLI parameter")
    return problems


def _commands() -> dict[str, Callable[..., object]]:
    return {
        c.name: c.callback for c in app.registered_commands if c.name and c.callback
    }


# --- the real commands and actions -------------------------------------------------


def test_every_action_has_a_command_and_every_command_has_an_action() -> None:
    commands = set(_commands()) - NON_ACTION_COMMANDS

    assert sorted(commands) == sorted(a.cli_name for a in ACTIONS.values())


def test_the_commands_without_an_action_are_real_commands() -> None:
    assert NON_ACTION_COMMANDS <= set(_commands())


@pytest.mark.parametrize("name", sorted(ACTIONS))
def test_a_command_and_its_action_agree_on_every_argument(name: str) -> None:
    action = ACTIONS[name]

    problems = parity_problems(action, _commands()[action.cli_name])

    assert problems == []


def test_the_renamed_and_inverted_tables_only_name_real_things() -> None:
    for table in (RENAMED, INVERTED):
        for (action_name, param), field in table.items():
            action = ACTIONS[action_name]
            assert field in {f.name for f in dataclasses.fields(action.args)}, (
                action_name,
                field,
            )
            assert param in {
                p.name for p in cli_params(_commands()[action.cli_name])
            }, (
                action_name,
                param,
            )
    for action_name, field in CSV_TO_LIST | EXTRA_CLI_FOR_FIELD:
        names = {f.name for f in dataclasses.fields(ACTIONS[action_name].args)}
        assert field in names, (action_name, field)


# --- the checker itself: it must notice each kind of drift -------------------------


@dataclasses.dataclass(frozen=True, slots=True)
class _Args:
    name: str = dataclasses.field(metadata={"description": "n"})
    path: Path = dataclasses.field(default=Path("."), metadata={"description": "p"})
    force: bool = dataclasses.field(default=False, metadata={"description": "f"})


def _probe_action() -> Action:
    return Action(name="probe", summary="p", args=_Args, run=lambda _a: None)  # type: ignore[arg-type]


def _good(
    name: str | None = None,
    path: Path = Path("."),
    force: bool = False,
    dry_run: bool = False,
) -> None:
    """A matching command signature."""


def test_the_checker_accepts_a_matching_command() -> None:
    assert parity_problems(_probe_action(), _good) == []


def test_the_checker_reports_an_action_field_without_a_cli_parameter() -> None:
    def command(name: str | None = None, path: Path = Path(".")) -> None: ...

    assert parity_problems(_probe_action(), command) == [
        "action field 'force' has no CLI parameter"
    ]


def test_the_checker_reports_a_cli_parameter_without_an_action_field() -> None:
    def command(
        name: str | None = None,
        path: Path = Path("."),
        force: bool = False,
        extra: bool = False,
    ) -> None: ...

    assert parity_problems(_probe_action(), command) == [
        "CLI parameter 'extra' has no field in _Args"
    ]


def test_the_checker_reports_a_type_mismatch() -> None:
    def command(
        name: str | None = None, path: str = ".", force: bool = False
    ) -> None: ...

    (problem,) = parity_problems(_probe_action(), command)
    assert "'path'" in problem
    assert "does not match" in problem


def test_the_checker_reports_a_default_mismatch() -> None:
    def command(
        name: str | None = None, path: Path = Path("."), force: bool = True
    ) -> None: ...

    (problem,) = parity_problems(_probe_action(), command)
    assert "'force'" in problem
    assert "differs" in problem


def test_the_checker_ignores_the_dry_run_flag_and_prompted_none_defaults() -> None:
    def command(
        name: str | None = None,
        path: Path = Path("."),
        force: bool | None = None,
        dry_run: bool = False,
    ) -> None: ...

    assert parity_problems(_probe_action(), command) == []
