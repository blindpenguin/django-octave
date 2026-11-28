"""The installed package declares the server's console script and the ``mcp`` extra."""

from __future__ import annotations

from importlib import metadata


def _scripts() -> dict[str, str]:
    return {ep.name: ep.value for ep in metadata.entry_points(group="console_scripts")}


def test_the_server_console_script_points_at_the_server_main() -> None:
    assert _scripts()["django-octave-mcp"] == "django_octave.mcp.server:main"


def test_the_existing_console_script_is_unchanged() -> None:
    assert _scripts()["django-octave"] == "django_octave:main"


def test_the_server_entry_point_loads_without_the_extra_being_required() -> None:
    entry = next(
        ep
        for ep in metadata.entry_points(group="console_scripts")
        if ep.name == "django-octave-mcp"
    )

    assert callable(entry.load())


def test_the_mcp_extra_is_declared_and_pins_the_v2_line() -> None:
    package = metadata.metadata("django-octave")
    requirements = metadata.requires("django-octave") or []

    assert "mcp" in (package.get_all("Provides-Extra") or [])
    (pin,) = [r for r in requirements if r.startswith("mcp") and "extra" in r]
    assert ">=2.3" in pin
    assert "<3" in pin
    # The base install must not depend on the SDK.
    assert not any(r.startswith("mcp") and "extra" not in r for r in requirements)


def test_importing_the_main_module_does_not_start_the_server() -> None:
    # Tools that import every module of a package (test collection, documentation
    # generators) must not run the server by doing so.
    import importlib

    module = importlib.import_module("django_octave.mcp.__main__")

    assert callable(module.main)
