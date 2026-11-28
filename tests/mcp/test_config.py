"""McpConfig: choosing the allowed root."""

from __future__ import annotations

from pathlib import Path

import pytest

from django_octave.mcp.config import ENV_ROOT, InvalidRootError, McpConfig


def test_an_explicit_root_wins_over_the_environment_and_the_working_directory(
    tmp_path: Path,
) -> None:
    explicit, from_env, cwd = (tmp_path / n for n in ("explicit", "env", "cwd"))
    for directory in (explicit, from_env, cwd):
        directory.mkdir()

    config = McpConfig.resolve(explicit, environ={ENV_ROOT: str(from_env)}, cwd=cwd)

    assert config.root == explicit.resolve()


def test_the_environment_variable_is_used_when_no_root_is_given(tmp_path: Path) -> None:
    from_env, cwd = tmp_path / "env", tmp_path / "cwd"
    from_env.mkdir()
    cwd.mkdir()

    config = McpConfig.resolve(environ={ENV_ROOT: str(from_env)}, cwd=cwd)

    assert config.root == from_env.resolve()


def test_the_working_directory_is_the_default(tmp_path: Path) -> None:
    assert McpConfig.resolve(environ={}, cwd=tmp_path).root == tmp_path.resolve()


def test_an_empty_environment_variable_counts_as_unset(tmp_path: Path) -> None:
    assert (
        McpConfig.resolve(environ={ENV_ROOT: ""}, cwd=tmp_path).root
        == tmp_path.resolve()
    )


def test_the_root_is_made_absolute_and_symlinks_are_resolved(tmp_path: Path) -> None:
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)

    assert McpConfig.resolve(link).root == real.resolve()


def test_a_missing_root_is_refused_with_its_name(tmp_path: Path) -> None:
    with pytest.raises(InvalidRootError, match="not an existing directory") as info:
        McpConfig.resolve(tmp_path / "missing")

    assert "missing" in str(info.value)
    assert info.value.code == "InvalidRootError"


def test_a_file_is_not_a_root(tmp_path: Path) -> None:
    file = tmp_path / "file.txt"
    file.write_text("x", encoding="utf-8")

    with pytest.raises(InvalidRootError):
        McpConfig.resolve(file)


def test_the_config_is_frozen(tmp_path: Path) -> None:
    config = McpConfig.resolve(tmp_path)

    with pytest.raises(AttributeError):
        config.root = tmp_path  # type: ignore[misc]
