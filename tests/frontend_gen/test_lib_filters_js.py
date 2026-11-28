"""The pure TypeScript of the shared library, run with Node's type stripping.

Skipped when ``node`` is missing or older than 22.6 (no ``--experimental-strip-types``).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from django_octave.frontend_gen.crud_lib import LIB_TEMPLATES_ROOT


def _node_version() -> tuple[int, int] | None:
    node = shutil.which("node")
    if node is None:
        return None
    out = subprocess.run([node, "--version"], capture_output=True, text=True).stdout
    match = re.match(r"v(\d+)\.(\d+)", out)
    return (int(match.group(1)), int(match.group(2))) if match else None


_VERSION = _node_version()
pytestmark = pytest.mark.skipif(
    _VERSION is None or _VERSION < (22, 6), reason="needs node >= 22.6"
)


def _run(tmp_path: Path, body: str) -> object:
    """Run ``body`` (it must ``console.log(JSON.stringify(...))``) against the library."""
    script = tmp_path / "check.ts"
    lib = LIB_TEMPLATES_ROOT.as_posix()
    script.write_text(
        f"import * as f from '{lib}/filters.ts'\n"
        f"import {{ t, messages }} from '{lib}/messages.ts'\n{body}\n",
        encoding="utf-8",
    )
    done = subprocess.run(
        ["node", "--experimental-strip-types", "--no-warnings", str(script)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_a_filter_is_active_only_when_it_has_a_value(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        """
        const base = { key: 'a', label: 'A', kind: 'multi', param: 'a', options: [] }
        console.log(JSON.stringify([
          f.isFilterActive({ ...base, value: [] }),
          f.isFilterActive({ ...base, value: ['1'] }),
          f.emptyFilterValue(),
        ]))
        """,
    )

    assert result == [False, True, []]


def test_the_badge_names_the_values_and_shows_an_ellipsis_for_unknown_ones(
    tmp_path: Path,
) -> None:
    result = _run(
        tmp_path,
        """
        const filter = { key: 's', label: 'Status', kind: 'multi', param: 's__in',
          options: [{ value: 'o', label: 'Open' }, { value: 'd', label: 'Done' }],
          value: ['o', 'd', 'x'] }
        console.log(JSON.stringify(f.filterBadgeLabel(filter)))
        """,
    )

    assert result == "Status: Open, Done, …"


def test_visible_options_put_the_selected_first_and_limit_the_rest(
    tmp_path: Path,
) -> None:
    result = _run(
        tmp_path,
        """
        const options = Array.from({ length: 15 }, (_, i) => ({ value: String(i), label: `Item ${i}` }))
        const shown = f.visibleFilterOptions(options, ['14'], '')
        console.log(JSON.stringify({
          first: shown.options[0].value, count: shown.options.length, hidden: shown.hidden,
          search: f.visibleFilterOptions(options, [], 'item 1').options.map((o) => o.value),
        }))
        """,
    )

    assert result == {
        "first": "14",
        "count": 11,  # the selected one plus ten others
        "hidden": 4,
        "search": ["1", "10", "11", "12", "13", "14"],
    }


def test_messages_fill_placeholders_and_keep_unknown_ones(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        """
        console.log(JSON.stringify([
          t('shown', { shown: 25, total: 60 }),
          t('empty', {}),
          Object.keys(messages).length > 10,
        ]))
        """,
    )

    assert result == ["25 of 60 shown", "No {name} yet. Use New to create one.", True]
