"""End-to-end proof that an agent can generate working code through the MCP server.

Opt in with ``OCTAVE_E2E=1``. Generates a real project, then drives ``django-octave-mcp``
with a real MCP client: previews ``add_model`` (nothing written), writes it with
``dry_run=false``, and checks that Django accepts the result and the project's own tests
pass.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from .helpers import E2E_ENABLED, SKIP_REASON, build_project, run

pytestmark = [pytest.mark.e2e, pytest.mark.skipif(not E2E_ENABLED, reason=SKIP_REASON)]

# "mcp" alone would match the tests/mcp folder as a namespace package when the SDK is
# not installed, so ask for a module only the SDK has.
pytest.importorskip("mcp.server")

from mcp import Client, StdioServerParameters  # noqa: E402


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(scope="module")
def project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build_project(tmp_path_factory.mktemp("octave-mcp"), multitenancy=False)


def _manage(project: Path, *args: str):
    return run(["uv", "run", "python", "manage.py", *args], project)


@pytest.mark.anyio
async def test_an_agent_generates_a_working_app_through_the_mcp_server(
    project: Path,
) -> None:
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "django_octave.mcp", "--root", str(project)],
    )
    model = {
        "app": "blog",
        "model": "Post",
        "fields": ["title:char:max=200", "body:text"],
    }

    async with Client(server) as client:
        added = await client.call_tool("add_app", {"name": "blog", "dry_run": False})
        assert added.is_error is False, added.content

        preview = await client.call_tool("add_model", model)  # dry_run defaults to true
        assert preview.is_error is False, preview.content
        assert preview.structured_content["dry_run"] is True  # type: ignore[index]
        assert "class Post" not in (project / "apps/blog/models.py").read_text()

        written = await client.call_tool("add_model", {**model, "dry_run": False})
        assert written.is_error is False, written.content
        assert written.structured_content["dry_run"] is False  # type: ignore[index]

    assert "class Post" in (project / "apps/blog/models.py").read_text()
    for step in (("check",), ("makemigrations", "blog"), ("migrate",)):
        done = _manage(project, *step)
        assert done.returncode == 0, done.stdout + done.stderr
    tests = run(["uv", "run", "pytest", "-q"], project)
    assert tests.returncode == 0, tests.stdout + tests.stderr
