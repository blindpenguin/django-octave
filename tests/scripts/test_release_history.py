"""The release-history page is generated from the git tags and stays in sync."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "sync_release_history.py"


def _load():
    spec = importlib.util.spec_from_file_location("sync_release_history", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
        cwd=repo, check=True, capture_output=True,
    )  # fmt: skip


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """A tiny repository with two tagged releases, loaded into the script."""
    _git(tmp_path, "init", "-q")
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "0.2.0"\n')
    (tmp_path / "docs").mkdir()
    for subject, tag in [
        ("feat(add): first thing", None),
        ("chore(release): 0.1.0", "v0.1.0"),
        ("fix(add): second thing", None),
        ("chore(release): 0.2.0", "v0.2.0"),
    ]:
        _git(tmp_path, "commit", "-q", "--allow-empty", "-m", subject)
        if tag:
            _git(tmp_path, "tag", "-a", tag, "-m", tag)
    module = _load()
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module, "PAGE", tmp_path / "docs" / "release-history.md")
    return module


def test_the_committed_page_is_in_sync_with_the_tags() -> None:
    module = _load()
    shallow = module._git("rev-parse", "--is-shallow-repository") == "true"
    if not module.tags() or shallow:
        pytest.skip("no version tags or a shallow clone")

    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr


def test_each_release_lists_only_its_own_commits_newest_first(repo) -> None:
    text = repo.render()

    assert text.index("## 0.2.0") < text.index("## 0.1.0")
    newest, oldest = text.split("## 0.1.0")
    assert "second thing" in newest and "first thing" not in newest
    assert "first thing" in oldest and "second thing" not in oldest


def test_a_version_without_a_tag_is_listed_from_the_last_tag_to_head(repo) -> None:
    (repo.ROOT / "pyproject.toml").write_text('[project]\nversion = "0.3.0"\n')
    _git(repo.ROOT, "commit", "-q", "--allow-empty", "-m", "feat(mcp): third thing")

    text = repo.render()

    assert text.index("## 0.3.0") < text.index("## 0.2.0")
    assert "third thing" in text.split("## 0.2.0")[0]


def test_tagging_the_pending_release_does_not_change_the_page(repo) -> None:
    (repo.ROOT / "pyproject.toml").write_text('[project]\nversion = "0.3.0"\n')
    _git(repo.ROOT, "commit", "-q", "--allow-empty", "-m", "feat(mcp): third thing")
    before = repo.render()

    _git(repo.ROOT, "tag", "-a", "v0.3.0", "-m", "v0.3.0")

    assert repo.render() == before


def test_check_fails_when_the_page_is_missing_and_write_fixes_it(
    repo, capsys: pytest.CaptureFixture[str]
) -> None:
    assert repo.main(["--check"]) == 1
    assert "stale: docs/release-history.md" in capsys.readouterr().err

    assert repo.main([]) == 0
    assert repo.main(["--check"]) == 0


def test_a_clone_without_tags_is_not_judged(tmp_path: Path, monkeypatch) -> None:
    module = _load()
    _git(tmp_path, "init", "-q")
    monkeypatch.setattr(module, "ROOT", tmp_path)

    assert module.main(["--check"]) == 0


def test_a_shallow_clone_is_not_judged(tmp_path: Path, monkeypatch) -> None:
    source = _load()
    origin = tmp_path / "origin"
    origin.mkdir()
    _git(origin, "init", "-q")
    for n in range(2):
        _git(origin, "commit", "-q", "--allow-empty", "-m", f"feat(x): {n}")
    _git(origin, "tag", "-a", "v0.1.0", "-m", "v0.1.0")
    clone = tmp_path / "clone"
    subprocess.run(
        ["git", "clone", "-q", "--depth", "1", f"file://{origin}", str(clone)],
        check=True,
    )
    _git(clone, "fetch", "-q", "--depth", "1", "origin", "tag", "v0.1.0")
    monkeypatch.setattr(source, "ROOT", clone)

    assert source.main(["--check"]) == 0
