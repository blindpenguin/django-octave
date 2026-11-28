"""The question about agents in ``new`` (terminal only) and how it resolves."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import typer

from django_octave.agent_install.base import DEFAULT_SERVER_COMMAND
from django_octave.prompts import new_project as prompts
from django_octave.prompts.new_project import resolve_new_project_options


class _Answers:
    """A stand-in for ``Prompt.ask`` that returns canned answers and records questions."""

    def __init__(self, *answers: str) -> None:
        self.answers = list(answers)
        self.questions: list[str] = []

    def __call__(self, question: str, **_kwargs: object) -> str:
        self.questions.append(question)
        return self.answers.pop(0)


def _resolve(path: Path, **overrides: object):
    values: dict[str, object] = {
        "name": "demo",
        "path": path,
        "database": prompts.DatabaseChoice.SQLITE,
        "docker": False,
        "multitenancy": False,
        "frontend": False,
        "register": False,
        "crud": False,
        "force": False,
        "locale": "en",
    }
    values.update(overrides)
    return resolve_new_project_options(**values)  # type: ignore[arg-type]


@pytest.fixture
def terminal(monkeypatch: pytest.MonkeyPatch):
    def attach(*answers: str) -> _Answers:
        asked = _Answers(*answers)
        monkeypatch.setattr("sys.stdin.isatty", lambda: True)
        monkeypatch.setattr(prompts.Prompt, "ask", asked)
        return asked

    return attach


def test_a_terminal_is_asked_and_an_empty_answer_means_none(
    tmp_path: Path, terminal
) -> None:
    asked = terminal("")

    options = _resolve(tmp_path)

    assert options.agents == ()
    assert len(asked.questions) == 1
    assert "AI agents" in asked.questions[0]


def test_the_answer_is_resolved_and_the_server_command_offered(
    tmp_path: Path, terminal
) -> None:
    asked = terminal("claude, windsurf, devin", " ".join(DEFAULT_SERVER_COMMAND))

    options = _resolve(tmp_path)

    assert options.agents == ("claude", "devin")
    assert options.agent_server_command is None  # the default was kept
    assert "MCP server" in asked.questions[1]


def test_a_changed_server_command_is_passed_on(tmp_path: Path, terminal) -> None:
    terminal("claude", "uvx --from ./local django-octave-mcp")

    options = _resolve(tmp_path)

    assert options.agent_server_command == "uvx --from ./local django-octave-mcp"


def test_a_given_agent_is_not_asked_about(tmp_path: Path, terminal) -> None:
    asked = terminal("uvx django-octave-mcp")  # only the server command may be asked

    options = _resolve(tmp_path, agents=["claude"])

    assert options.agents == ("claude",)
    assert all("AI agents" not in question for question in asked.questions)


def test_an_unknown_answer_is_a_usage_error(tmp_path: Path, terminal) -> None:
    terminal("emacs")

    with pytest.raises(typer.BadParameter, match="emacs"):
        _resolve(tmp_path)


def test_without_a_terminal_nothing_is_asked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    monkeypatch.setattr(
        prompts.Prompt, "ask", lambda *a, **k: pytest.fail("must not prompt")
    )

    options = _resolve(tmp_path)

    assert options.agents == ()
    assert options.agent_server_command is None


def test_a_server_command_without_agents_is_dropped(tmp_path: Path) -> None:
    options = _resolve(tmp_path, agent_server_command="whatever")

    assert options.agent_server_command is None


def test_the_generated_files_hold_the_server_entry_and_the_skill(
    tmp_path: Path,
) -> None:
    from typer.testing import CliRunner

    from django_octave.cli import app

    result = CliRunner().invoke(
        app,
        [
            "new", "demo", "-d", "sqlite", "--no-docker", "--no-multitenancy",
            "--no-frontend", "--agent", "claude", "--path", str(tmp_path),
        ],
    )  # fmt: skip
    assert result.exit_code == 0, result.output

    mcp = json.loads((tmp_path / "demo" / ".mcp.json").read_text(encoding="utf-8"))
    skill = tmp_path / "demo" / ".claude" / "skills" / "django-octave" / "SKILL.md"
    assert mcp["mcpServers"]["django-octave"]["command"] == DEFAULT_SERVER_COMMAND[0]
    assert skill.read_text(encoding="utf-8").startswith("---\nname: django-octave")
