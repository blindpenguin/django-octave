"""The MCP server end to end over stdio: a real SDK client and a raw subprocess.

The whole module is skipped when the optional ``mcp`` extra is not installed.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

import pytest

# "mcp" alone would match the tests/mcp folder as a namespace package when the SDK is
# not installed, so ask for a module only the SDK has.
pytest.importorskip("mcp.server")

import anyio  # noqa: E402

from django_octave.actions.registry import ACTIONS, QUERIES, TOOLS, input_schema  # noqa: E402
from mcp import Client, MCPError, StdioServerParameters  # noqa: E402

Tree = Callable[[Path], dict[str, bytes]]
SERVER = [sys.executable, "-m", "django_octave.mcp"]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def _params(root: Path) -> StdioServerParameters:
    return StdioServerParameters(
        command=SERVER[0], args=[*SERVER[1:], "--root", str(root)]
    )


# --- through a real client ---------------------------------------------------------


@pytest.mark.anyio
async def test_the_server_lists_every_tool_with_its_schema_and_hints(
    root: Path,
) -> None:
    async with Client(_params(root)) as client:
        listed = (await client.list_tools()).tools

    assert [t.name for t in listed] == sorted(TOOLS)
    by_name = {t.name: t for t in listed}
    for name in ACTIONS:
        tool = by_name[name]
        assert tool.annotations is not None
        assert tool.annotations.read_only_hint is False
        assert tool.annotations.destructive_hint is True
        assert tool.annotations.open_world_hint is False
        assert tool.input_schema == input_schema(ACTIONS[name])
        assert "dry_run" in (tool.description or "")
    for name in QUERIES:
        assert by_name[name].annotations is not None
        assert by_name[name].annotations.read_only_hint is True  # type: ignore[union-attr]


@pytest.mark.anyio
async def test_a_query_returns_structured_content(root: Path) -> None:
    async with Client(_params(root)) as client:
        result = await client.call_tool("inspect_project", {"path": "proj"})

    assert result.is_error is False
    assert result.structured_content is not None
    assert any(a["name"] == "blog" for a in result.structured_content["apps"])
    assert str(root) not in json.dumps(result.structured_content)


@pytest.mark.anyio
async def test_a_writing_tool_previews_by_default_and_writes_when_asked(
    root: Path, tree: Tree
) -> None:
    before = tree(root)
    arguments = {
        "app": "blog",
        "model": "Comment",
        "fields": ["text:text"],
        "path": "proj",
    }
    async with Client(_params(root)) as client:
        preview = await client.call_tool("add_model", arguments)
        unchanged = tree(root) == before
        written = await client.call_tool("add_model", {**arguments, "dry_run": False})

    assert preview.is_error is False
    assert preview.structured_content["dry_run"] is True  # type: ignore[index]
    assert unchanged
    assert written.structured_content["dry_run"] is False  # type: ignore[index]
    models = (root / "proj" / "apps" / "blog" / "models.py").read_text(encoding="utf-8")
    assert "class Comment" in models


@pytest.mark.anyio
async def test_a_failure_is_a_tool_error_with_a_code_and_a_hint(root: Path) -> None:
    async with Client(_params(root)) as client:
        result = await client.call_tool(
            "add_model", {"app": "blog", "model": "Post", "path": "proj"}
        )

    assert result.is_error is True
    error = result.structured_content["error"]  # type: ignore[index]
    assert error["code"] == "ModelExistsError"
    assert error["hint"] == "Pass force=true to replace it."
    assert result.content[0].text.startswith("ModelExistsError: ")  # type: ignore[union-attr]


@pytest.mark.anyio
async def test_a_path_outside_the_root_is_a_tool_error_and_writes_nothing(
    root: Path, tree: Tree
) -> None:
    before = tree(root)
    async with Client(_params(root)) as client:
        result = await client.call_tool(
            "add_model",
            {"app": "blog", "model": "X", "path": "../outside", "dry_run": False},
        )

    assert result.is_error is True
    assert result.structured_content["error"]["code"] == "PathOutsideRootError"  # type: ignore[index]
    assert tree(root) == before
    assert not (root.parent / "outside").exists()


@pytest.mark.anyio
async def test_invalid_arguments_are_a_tool_error_not_a_protocol_error(
    root: Path,
) -> None:
    async with Client(_params(root)) as client:
        result = await client.call_tool("add_model", {"app": "blog"})

    assert result.is_error is True
    assert result.structured_content["error"]["message"] == (  # type: ignore[index]
        "Missing required arguments: model"
    )


@pytest.mark.anyio
async def test_an_unknown_tool_is_a_protocol_error(root: Path) -> None:
    async with Client(_params(root)) as client:
        with pytest.raises(MCPError, match="Unknown tool 'add_nothing'"):
            await client.call_tool("add_nothing", {})


@pytest.mark.anyio
async def test_the_server_survives_a_failing_call_and_keeps_serving(root: Path) -> None:
    async with Client(_params(root)) as client:
        bad = await client.call_tool("inspect_project", {"path": "nowhere"})
        good = await client.call_tool("list_field_types", {})

    assert bad.is_error is True
    assert good.is_error is False


@pytest.mark.anyio
async def test_simultaneous_calls_are_all_answered_correctly(root: Path) -> None:
    results: dict[int, object] = {}

    async def call(client: Client, index: int) -> None:
        results[index] = await client.call_tool(
            "add_model",
            {
                "app": "blog",
                "model": f"Extra{index}",
                "fields": ["t:char"],
                "path": "proj",
            },
        )

    async with Client(_params(root)) as client, anyio.create_task_group() as group:
        for index in range(6):
            group.start_soon(call, client, index)

    assert len(results) == 6
    assert all(r.is_error is False for r in results.values())  # type: ignore[attr-defined]


@pytest.mark.timing
@pytest.mark.skipif(
    os.environ.get("OCTAVE_SKIP_TIMING") == "1"
    or "PYTEST_XDIST_WORKER" in os.environ,
    reason="time limits do not hold in parallel runs, or OCTAVE_SKIP_TIMING=1",
)
@pytest.mark.anyio
async def test_the_server_is_ready_within_a_second(root: Path) -> None:
    start = time.perf_counter()
    async with Client(_params(root)) as client:
        await client.list_tools()
        elapsed = time.perf_counter() - start

    print(f"\nspawn + handshake + list: {elapsed:.3f}s")
    assert elapsed < 1.0, f"start-up took {elapsed:.2f}s"


# --- the wire, byte for byte -------------------------------------------------------


def _converse(root: Path, requests: list[dict[str, object]], *extra: str):
    process = subprocess.Popen(
        [*SERVER, "--root", str(root), *extra],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert process.stdin and process.stdout and process.stderr
    replies = []
    for request in requests:
        process.stdin.write(json.dumps(request) + "\n")
        process.stdin.flush()
        if "id" in request:
            replies.append(process.stdout.readline())
    process.stdin.close()
    process.wait(timeout=15)
    return replies, process.stdout.read(), process.stderr.read(), process.returncode


HANDSHAKE = [
    {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "wire-test", "version": "0"},
        },
    },
    {"jsonrpc": "2.0", "method": "notifications/initialized"},
]


def test_stdout_carries_only_json_rpc_messages_and_logs_go_to_stderr(
    root: Path,
) -> None:
    requests = [
        *HANDSHAKE,
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "list_field_types", "arguments": {}},
        },
    ]

    replies, leftover, stderr, code = _converse(root, requests, "--log-level", "info")

    assert code == 0
    assert leftover == ""
    for line in replies:
        message = json.loads(line)
        assert message["jsonrpc"] == "2.0"
    assert json.loads(replies[0])["result"]["serverInfo"]["name"] == "django-octave"
    assert len(json.loads(replies[1])["result"]["tools"]) == len(TOOLS)
    assert "Tool call: list_field_types" in stderr
    assert "Serving django-octave tools inside" in stderr


def test_an_exception_inside_a_tool_does_not_reach_stdout_as_a_traceback(
    root: Path,
) -> None:
    requests = [
        *HANDSHAKE,
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "inspect_project", "arguments": {"path": "nowhere"}},
        },
    ]

    replies, leftover, _stderr, code = _converse(root, requests)

    assert code == 0
    assert leftover == ""
    result = json.loads(replies[1])["result"]
    assert result["isError"] is True
    assert "Traceback" not in json.dumps(result)


# --- starting up -------------------------------------------------------------------


def test_the_module_imports_without_loading_the_sdk_or_the_cli_libraries() -> None:
    script = (
        "import sys; import django_octave.mcp.server; "
        "print([m for m in ('mcp', 'typer', 'rich') if m in sys.modules])"
    )

    out = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, check=True
    ).stdout

    assert out.strip() == "[]"


def test_a_missing_extra_prints_the_install_hint_and_exits_1_without_stdout(
    tmp_path: Path,
) -> None:
    script = (
        "import sys; sys.modules['mcp'] = None; "
        "from django_octave.mcp.server import main; main(['--root', sys.argv[1]])"
    )

    result = subprocess.run(
        [sys.executable, "-c", script, str(tmp_path)], capture_output=True, text=True
    )

    assert result.returncode == 1
    assert result.stdout == ""
    assert "django-octave[mcp]" in result.stderr
    assert "Traceback" not in result.stderr


def test_a_missing_root_prints_a_message_and_exits_1_without_stdout(
    tmp_path: Path,
) -> None:
    result = subprocess.run(
        [*SERVER, "--root", str(tmp_path / "missing")], capture_output=True, text=True
    )

    assert result.returncode == 1
    assert result.stdout == ""
    assert "not an existing directory" in result.stderr


def test_the_root_can_come_from_the_environment(root: Path) -> None:
    env = {**os.environ, "DJANGO_OCTAVE_MCP_ROOT": str(root)}
    process = subprocess.Popen(
        SERVER, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, env=env,
    )  # fmt: skip
    assert process.stdin and process.stdout and process.stderr
    request = {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {"name": "inspect_project", "arguments": {"path": "proj"}},
    }
    for message in (*HANDSHAKE, request):
        process.stdin.write(json.dumps(message) + "\n")
    process.stdin.flush()
    process.stdout.readline()
    reply = json.loads(process.stdout.readline())
    process.stdin.close()
    process.wait(timeout=15)

    assert reply["result"]["isError"] is False


def test_help_describes_the_options_and_exits_0() -> None:
    result = subprocess.run([*SERVER, "--help"], capture_output=True, text=True)

    assert result.returncode == 0
    assert "--root" in result.stdout
    assert "DJANGO_OCTAVE_MCP_ROOT" in result.stdout


@pytest.mark.anyio
async def test_the_structured_result_is_also_sent_as_json_text(root: Path) -> None:
    async with Client(_params(root)) as client:
        result = await client.call_tool("inspect_project", {"path": "proj"})

    texts = [block.text for block in result.content]  # type: ignore[union-attr]
    assert len(texts) == 2
    assert texts[0].startswith("inspect_project: ")
    assert json.loads(texts[1]) == result.structured_content
