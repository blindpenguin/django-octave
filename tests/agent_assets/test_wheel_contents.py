"""The skill must be inside the built wheel, and readable once the wheel is installed."""

from __future__ import annotations

import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest

from django_octave.agent_assets import SKILL_NAME, skill_root

REPO = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO / "src" / "django_octave" / "agent_assets" / "skills" / SKILL_NAME
PACKAGED_SKILL_FILES = [
    f"django_octave/agent_assets/skills/{SKILL_NAME}/SKILL.md",
    f"django_octave/agent_assets/skills/{SKILL_NAME}/references/commands.md",
    f"django_octave/agent_assets/skills/{SKILL_NAME}/references/fields.md",
]

pytestmark = pytest.mark.skipif(shutil.which("uv") is None, reason="uv is not on PATH")


@pytest.fixture(scope="module")
def wheel(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The wheel of this checkout, built once into a scratch directory."""
    out = tmp_path_factory.mktemp("wheel")
    result = subprocess.run(
        ["uv", "build", "--wheel", "--out-dir", str(out), str(REPO)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    (built,) = out.glob("django_octave-*.whl")
    return built


@pytest.fixture(scope="module")
def names(wheel: Path) -> set[str]:
    with zipfile.ZipFile(wheel) as archive:
        return set(archive.namelist())


def test_the_wheel_contains_the_skill_and_its_references(names: set[str]) -> None:
    missing = [path for path in PACKAGED_SKILL_FILES if path not in names]

    assert missing == []


def test_the_wheel_contains_every_file_of_the_skill_directory(names: set[str]) -> None:
    on_disk = {
        f"django_octave/agent_assets/skills/{SKILL_NAME}/{p.relative_to(SKILL_DIR).as_posix()}"
        for p in SKILL_DIR.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }

    assert on_disk
    assert on_disk <= names, sorted(on_disk - names)


def test_the_wheel_contains_every_test_stub_template(names: set[str]) -> None:
    templates = REPO / "src" / "django_octave" / "templates" / "tests"
    on_disk = {
        f"django_octave/templates/tests/{p.name}" for p in templates.glob("*.j2")
    }

    assert on_disk
    assert on_disk <= names, sorted(on_disk - names)


def test_the_wheel_contains_the_server_and_its_entry_points(
    wheel: Path, names: set[str]
) -> None:
    assert "django_octave/mcp/server.py" in names
    assert "django_octave/mcp/__main__.py" in names
    with zipfile.ZipFile(wheel) as archive:
        entry_points = next(
            archive.read(n).decode()
            for n in names
            if n.endswith(".dist-info/entry_points.txt")
        )
    assert "django-octave-mcp = django_octave.mcp.server:main" in entry_points
    assert "django-octave = django_octave:main" in entry_points


def test_the_wheel_declares_the_mcp_extra_and_the_base_install_does_not_need_the_sdk(
    wheel: Path, names: set[str]
) -> None:
    with zipfile.ZipFile(wheel) as archive:
        metadata = next(
            archive.read(n).decode() for n in names if n.endswith(".dist-info/METADATA")
        )

    assert "Provides-Extra: mcp" in metadata
    requirements = [
        line.removeprefix("Requires-Dist: ")
        for line in metadata.splitlines()
        if line.startswith("Requires-Dist: mcp")
    ]
    assert len(requirements) == 1
    assert "extra == 'mcp'" in requirements[0]


def test_the_wheel_contains_the_plugin_templates_and_the_claude_target(
    names: set[str],
) -> None:
    assert "django_octave/agent_assets/plugin/plugin.json" in names
    assert "django_octave/agent_assets/plugin/marketplace.json" in names
    assert "django_octave/agent_install/targets/claude.py" in names


def test_the_wheel_leaves_out_the_repo_only_tools_and_the_served_plugin(
    names: set[str],
) -> None:
    # The plugin folder and marketplace file are served from the git repository.
    repo_only = ("scripts/", "tests/", "docs/", "plugins/", ".claude-plugin/")
    assert not any(n.startswith(repo_only) for n in names)


def test_the_skill_is_readable_through_importlib_resources_from_the_checkout() -> None:
    text = (skill_root() / "SKILL.md").read_text(encoding="utf-8")

    assert text.startswith("---\nname: django-octave\n")
    assert (skill_root() / "references" / "commands.md").is_file()


def test_the_installed_wheel_can_read_its_own_skill(
    wheel: Path, tmp_path: Path
) -> None:
    script = (
        "import django_octave; from django_octave.agent_assets import skill_root; "
        "print('site-packages' in django_octave.__file__); "
        "root = skill_root(); "
        "print((root / 'SKILL.md').read_text(encoding='utf-8').splitlines()[1]); "
        "print((root / 'references' / 'fields.md').is_file())"
    )

    result = subprocess.run(
        [
            "uv",
            "run",
            "--isolated",
            "--no-project",
            "--with",
            str(wheel),
            "python",
            "-c",
            script,
        ],
        capture_output=True,
        text=True,
        cwd=tmp_path,  # not the checkout, so the source tree cannot be what is imported
    )

    assert result.returncode == 0, result.stderr
    # True: it imported the installed wheel (site-packages), not the checkout.
    assert result.stdout.split() == ["True", "name:", "django-octave", "True"]
