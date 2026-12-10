"""The end of a session in the generated ``api/client.ts``, run with Node's type stripping.

Skipped when ``node`` is missing or older than 22.6 (no ``--experimental-strip-types``).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from django_octave.frontend_gen.setup import create_frontend_environment


def _node_version() -> tuple[int, int] | None:
    node = shutil.which("node")
    if node is None:
        return None
    out = subprocess.run([node, "--version"], capture_output=True, text=True).stdout
    match = re.match(r"v(\d+)\.(\d+)", out)
    return (int(match.group(1)), int(match.group(2))) if match else None


_VERSION = _node_version()
needs_node = pytest.mark.skipif(
    _VERSION is None or _VERSION < (22, 6), reason="needs node >= 22.6"
)

I18N = "export const i18n = { global: { locale: { value: 'en' } } }\n"
TENANT = """export let tenant: string | null = 't1'
export function getTenantId(): string | null { return tenant }
export function clearTenantId(): void { tenant = null }
"""

# One call against a scripted server. ``answers`` maps a path to its statuses in order;
# the last one repeats, and 0 means the server cannot be reached.
SCRIPT = """
const store = new Map<string, string>()
Object.defineProperty(globalThis, 'localStorage', {
  value: {
    getItem: (k: string) => store.get(k) ?? null,
    setItem: (k: string, v: string) => { store.set(k, v) },
    removeItem: (k: string) => { store.delete(k) },
  },
})
const { answers, tokens, path, calls } = SCENARIO
const seen: string[] = []
globalThis.fetch = async (input: any) => {
  const url = String(input)
  seen.push(url)
  const queue = answers[url]
  const status = queue.length > 1 ? queue.shift() : queue[0]
  if (status === 0) throw new TypeError('fetch failed')
  return new Response(JSON.stringify(status === 200 ? { access: 'new' } : {}), { status })
}
for (const [k, v] of Object.entries(tokens)) store.set(k, v as string)
const client = await import('./client.ts')
let ended = 0
client.onSessionEnded(() => { ended += 1 })
const results = await Promise.all(
  Array.from({ length: calls }, () =>
    client.apiFetch(path).then((r: Response) => r.status, () => 'unreachable'),
  ),
)
const tenantModule = TENANT_IMPORT
console.log(JSON.stringify({
  results, ended, seen, tokens: [...store.keys()], tenant: tenantModule?.tenant ?? null,
}))
"""

REFRESH = "/api/auth/token/refresh/"
BOTH = {"octave_access": "a", "octave_refresh": "r"}


def _run(
    tmp_path: Path,
    answers: dict[str, list[int]],
    *,
    multitenancy: bool,
    tokens: dict[str, str] = BOTH,
    path: str = "/api/notes/",
    calls: int = 1,
) -> dict:
    env = create_frontend_environment()
    client = env.get_template("src/api/client.ts.j2").render(
        use_multitenancy=multitenancy
    )
    for old, new in (
        ("import.meta.env.VITE_API_BASE_URL", "''"),
        ("'http://localhost:8000'", "'http://api'"),
        ("'../i18n'", "'./i18n.ts'"),
        ("'../auth/tokens'", "'./tokens.ts'"),
        ("'../tenant/id'", "'./tenant.ts'"),
    ):
        client = client.replace(old, new)
    tokens_ts = env.get_template("src/auth/tokens.ts.j2").render()
    (tmp_path / "client.ts").write_text(client, encoding="utf-8")
    (tmp_path / "tokens.ts").write_text(tokens_ts, encoding="utf-8")
    (tmp_path / "i18n.ts").write_text(I18N, encoding="utf-8")
    (tmp_path / "tenant.ts").write_text(TENANT, encoding="utf-8")
    scenario = {
        "answers": {f"http://api{url}": list(v) for url, v in answers.items()},
        "tokens": tokens,
        "path": path,
        "calls": calls,
    }
    script = SCRIPT.replace("SCENARIO", json.dumps(scenario)).replace(
        "TENANT_IMPORT", "await import('./tenant.ts')" if multitenancy else "null"
    )
    (tmp_path / "check.ts").write_text(script, encoding="utf-8")
    done = subprocess.run(
        ["node", "--experimental-strip-types", "--no-warnings", "check.ts"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@needs_node
@pytest.mark.parametrize("multitenancy", [True, False])
@pytest.mark.parametrize(
    ("answers", "tokens"),
    [
        pytest.param(
            {"/api/notes/": [401], REFRESH: [401]}, BOTH, id="refused-refresh"
        ),
        pytest.param(
            {"/api/notes/": [401]}, {"octave_access": "a"}, id="no-refresh-token"
        ),
        pytest.param(
            {"/api/notes/": [401], REFRESH: [200]}, BOTH, id="401-after-refresh"
        ),
    ],
)
def test_a_dead_session_is_ended(
    tmp_path: Path,
    multitenancy: bool,
    answers: dict[str, list[int]],
    tokens: dict[str, str],
) -> None:
    result = _run(tmp_path, answers, multitenancy=multitenancy, tokens=tokens)

    assert result["results"] == [401]
    assert result["ended"] == 1
    assert result["tokens"] == []
    assert result["tenant"] is None


@needs_node
def test_a_good_refresh_keeps_the_session(tmp_path: Path) -> None:
    answers = {"/api/notes/": [401, 200], REFRESH: [200]}

    result = _run(tmp_path, answers, multitenancy=True)

    assert (result["results"], result["ended"]) == ([200], 0)
    assert result["tenant"] == "t1"


@needs_node
def test_a_refused_login_does_not_end_the_session(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        {"/api/auth/token/": [401]},
        multitenancy=True,
        tokens={},
        path="/api/auth/token/",
    )

    assert (result["results"], result["ended"]) == ([401], 0)


@needs_node
def test_an_unreachable_server_keeps_the_tokens(tmp_path: Path) -> None:
    result = _run(tmp_path, {"/api/notes/": [401], REFRESH: [0]}, multitenancy=True)

    assert (result["results"], result["ended"]) == (["unreachable"], 0)
    assert sorted(result["tokens"]) == ["octave_access", "octave_refresh"]


@needs_node
def test_a_403_keeps_the_session(tmp_path: Path) -> None:
    result = _run(tmp_path, {"/api/notes/": [403]}, multitenancy=True)

    assert (result["results"], result["ended"]) == ([403], 0)
    assert len(result["tokens"]) == 2


@pytest.mark.parametrize("multitenancy", [True, False])
def test_main_ts_sends_an_ended_session_to_login(multitenancy: bool) -> None:
    main = (
        create_frontend_environment()
        .get_template("src/main.ts.j2")
        .render(use_multitenancy=multitenancy)
    )

    assert "onSessionEnded(" in main
    assert "name: 'login', query: { redirect: from.fullPath }" in main
