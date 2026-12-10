"""The generated ``scripts/dev.py``: its plan, its generation and its portability."""

from __future__ import annotations

import ast
import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest
from typer.testing import CliRunner

from django_octave.cli import app
from django_octave.project.dev_script import DEV_SCRIPT_TEMPLATE, write_dev_script

runner = CliRunner()


def _load() -> ModuleType:
    sys.dont_write_bytecode = True  # never leave a __pycache__ in the template tree
    spec = importlib.util.spec_from_file_location(
        "octave_dev_script", DEV_SCRIPT_TEMPLATE
    )
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    sys.modules[spec.name] = module  # type: ignore[union-attr]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


dev = _load()


def _project(
    tmp_path: Path,
    *,
    frontend: bool = False,
    env: bool = True,
    node_modules: bool = False,
    celery: bool = False,
    tenancy: bool = False,
) -> Path:
    root = tmp_path / "proj"
    root.mkdir()
    (root / ".env.example").write_text(
        "CORS_ALLOWED_ORIGINS=http://localhost:3000\n", encoding="utf-8"
    )
    if env:
        (root / ".env").write_text("DJANGO_SECRET_KEY=hunter2\n", encoding="utf-8")
    (root / ".octave.toml").write_text(
        f"[project]\nmultitenancy = {str(tenancy).lower()}\n"
        f"[features]\ncelery = {str(celery).lower()}\n",
        encoding="utf-8",
    )
    if frontend:
        (root / "frontend").mkdir()
        (root / "frontend" / "package.json").write_text("{}", encoding="utf-8")
        (root / "frontend" / "pnpm-lock.yaml").write_text("", encoding="utf-8")
        if node_modules:
            (root / "frontend" / "node_modules").mkdir()
    return root


def _plan(
    root: Path,
    *argv: str,
    tools: tuple[str, ...] = ("pnpm", "node", "docker"),
    free: bool = True,
    db_up: bool = False,
):
    return dev.plan(
        root,
        dev.parse_args(list(argv)),
        which=lambda name: f"/bin/{name}" if name in tools else None,
        port_free=lambda _port: free,
        db_answers=lambda _host, _port: db_up,
        python="python",
    )


def _labels(plan) -> list[str]:
    return [s.label for s in plan.servers]


# --- what is started -------------------------------------------------------------


def test_a_project_without_a_frontend_starts_only_the_api(tmp_path: Path) -> None:
    plan = _plan(_project(tmp_path))

    assert _labels(plan) == ["api"]
    assert plan.problems == []


def test_a_project_with_a_frontend_starts_both(tmp_path: Path) -> None:
    plan = _plan(_project(tmp_path, frontend=True, node_modules=True))

    assert _labels(plan) == ["api", "web"]


@pytest.mark.parametrize(
    ("flag", "expected"),
    [("--backend-only", ["api"]), ("--frontend-only", ["web"])],
)
def test_one_side_can_be_started_alone(
    tmp_path: Path, flag: str, expected: list[str]
) -> None:
    plan = _plan(_project(tmp_path, frontend=True, node_modules=True), flag)

    assert _labels(plan) == expected


def test_frontend_only_without_a_frontend_is_an_error(tmp_path: Path) -> None:
    plan = _plan(_project(tmp_path), "--frontend-only")

    assert any("no frontend" in p for p in plan.problems)


# --- setup -----------------------------------------------------------------------


def test_a_missing_env_file_is_copied_from_the_example(tmp_path: Path) -> None:
    root = _project(tmp_path, env=False)

    plan = _plan(root)

    copy = plan.steps[0].copy
    assert copy == (root / ".env.example", root / ".env")
    assert any(".env" in note for note in plan.notes)


def test_an_existing_env_file_is_left_alone(tmp_path: Path) -> None:
    plan = _plan(_project(tmp_path))

    assert [s.name for s in plan.steps] == ["apply migrations"]


def test_missing_frontend_packages_are_installed_first(tmp_path: Path) -> None:
    root = _project(tmp_path, frontend=True)

    plan = _plan(root)

    install = plan.steps[-1]
    assert install.argv == ["pnpm", "install"] and install.cwd == root / "frontend"


def test_no_setup_skips_every_setup_step(tmp_path: Path) -> None:
    plan = _plan(_project(tmp_path, frontend=True, env=False), "--no-setup")

    assert plan.steps == []
    assert _labels(plan) == ["api", "web"]


def test_setup_never_creates_a_superuser_or_migrations(tmp_path: Path) -> None:
    plan = _plan(_project(tmp_path, frontend=True, env=False))

    argvs = [" ".join(s.argv) for s in plan.steps if s.argv]
    assert all("createsuperuser" not in a and "makemigrations" not in a for a in argvs)


# --- the database ----------------------------------------------------------------

DB_STEP = "start the db service"


def _with_db(tmp_path: Path, url: str, *, compose: bool = True, **options) -> Path:
    root = _project(tmp_path, **options)
    with (root / ".env.example").open("a", encoding="utf-8") as example:
        example.write(f"DATABASE_URL={url}\n")
    if compose:
        (root / "docker-compose.yml").write_text(
            "services:\n  web:\n    build: .\n  db:\n    image: postgres\n",
            encoding="utf-8",
        )
    return root


LOCAL_URL = "postgres://postgres:s3cret@localhost:5432/proj"


def _step_names(plan) -> list[str]:
    return [s.name for s in plan.steps]


def test_the_db_service_is_started_before_the_migrations(tmp_path: Path) -> None:
    plan = _plan(_with_db(tmp_path, LOCAL_URL, env=False))

    assert _step_names(plan) == [
        "create .env from .env.example",
        DB_STEP,
        "apply migrations",
    ]
    assert plan.steps[1].argv == ["docker", "compose", "up", "-d", "--wait", "db"]
    assert plan.steps[1].hint
    assert any("keeps running" in n for n in plan.notes)
    assert "s3cret" not in repr(plan)


@pytest.mark.parametrize(
    ("url", "compose", "argv", "db_up"),
    [
        pytest.param(LOCAL_URL, True, (), True, id="already-running"),
        pytest.param(LOCAL_URL, False, (), False, id="no-db-service"),
        pytest.param(LOCAL_URL, True, ("--no-setup",), False, id="no-setup"),
        pytest.param(LOCAL_URL, True, ("--frontend-only",), False, id="frontend-only"),
        pytest.param(
            "postgres://u:p@db.example.com:5432/x", True, (), False, id="remote"
        ),
        pytest.param("sqlite:///db.sqlite3", True, (), False, id="sqlite"),
    ],
)
def test_no_container_is_started_when_it_is_not_needed(
    tmp_path: Path, url: str, compose: bool, argv: tuple[str, ...], db_up: bool
) -> None:
    root = _with_db(tmp_path, url, compose=compose, frontend=True, node_modules=True)

    plan = _plan(root, *argv, db_up=db_up)

    assert DB_STEP not in _step_names(plan)
    assert plan.problems == []


def test_a_missing_docker_stops_before_the_migrations(tmp_path: Path) -> None:
    plan = _plan(_with_db(tmp_path, LOCAL_URL), tools=())

    assert any("docker was not found" in p for p in plan.problems)
    assert "s3cret" not in repr(plan)


def test_the_compose_host_name_in_env_is_explained(tmp_path: Path) -> None:
    root = _with_db(tmp_path, LOCAL_URL)
    (root / ".env").write_text(
        "DATABASE_URL=postgres://postgres:s3cret@db:5432/proj\n", encoding="utf-8"
    )

    plan = _plan(root)

    assert any("localhost" in p for p in plan.problems)
    assert "s3cret" not in repr(plan)


def test_applying_migrations_names_the_superuser_command(tmp_path: Path) -> None:
    plan = _plan(_project(tmp_path))

    assert any("createsuperuser" in n for n in plan.notes)
    without_setup = _plan(tmp_path / "proj", "--no-setup").notes
    assert not any("createsuperuser" in n for n in without_setup)


def test_a_failed_step_prints_its_hint(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    step = dev.Step(
        "boom", [sys.executable, "-c", "raise SystemExit(3)"], tmp_path, hint="Do X."
    )

    assert dev.run_setup([step]) == 3
    assert "Do X." in capsys.readouterr().err


# --- missing tools, ports --------------------------------------------------------


def test_a_missing_pnpm_falls_back_to_the_api_with_a_note(tmp_path: Path) -> None:
    plan = _plan(_project(tmp_path, frontend=True), tools=("node",))

    assert _labels(plan) == ["api"]
    assert any("pnpm" in n for n in plan.notes) and plan.problems == []


def test_a_missing_pnpm_is_an_error_when_the_frontend_is_required(
    tmp_path: Path,
) -> None:
    plan = _plan(
        _project(tmp_path, frontend=True), "--require-frontend", tools=("node",)
    )

    assert any("pnpm" in p for p in plan.problems)


def test_a_port_in_use_is_an_error_that_names_it(tmp_path: Path) -> None:
    plan = _plan(_project(tmp_path), free=False)

    assert any("8000" in p for p in plan.problems)


def test_equal_ports_are_refused(tmp_path: Path) -> None:
    root = _project(tmp_path, frontend=True, node_modules=True)

    plan = _plan(root, "--port", "5173")

    assert any("must differ" in p for p in plan.problems)


def test_a_listening_port_is_in_use_and_a_closed_one_is_free() -> None:
    import socket

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]

        assert dev.port_is_free(port) is False

    assert dev.port_is_free(port) is True


# --- ports reach the other side --------------------------------------------------


def test_a_custom_frontend_port_is_added_to_the_cors_origins(tmp_path: Path) -> None:
    root = _project(tmp_path, frontend=True, node_modules=True, env=False)

    api = _plan(root, "--frontend-port", "5180").servers[0]

    origins = api.env["CORS_ALLOWED_ORIGINS"].split(",")
    assert "http://localhost:3000" in origins  # what the project already allowed
    assert "http://localhost:5180" in origins and "http://127.0.0.1:5180" in origins


def test_the_default_ports_change_no_environment(tmp_path: Path) -> None:
    root = _project(tmp_path, frontend=True, node_modules=True)

    api, web = _plan(root).servers

    assert "CORS_ALLOWED_ORIGINS" not in api.env
    assert "VITE_API_BASE_URL" not in web.env


def test_a_custom_api_port_is_passed_to_the_frontend(tmp_path: Path) -> None:
    root = _project(tmp_path, frontend=True, node_modules=True)

    api, web = _plan(root, "--port", "8100").servers

    assert api.argv[-1] == "127.0.0.1:8100"
    assert web.env["VITE_API_BASE_URL"] == "http://localhost:8100"


# --- notes and safety ------------------------------------------------------------


def test_celery_and_tenancy_produce_notes(tmp_path: Path) -> None:
    plan = _plan(_project(tmp_path, celery=True, tenancy=True))

    assert any("Celery" in n for n in plan.notes)
    assert any("X-Tenant-ID" in n for n in plan.notes)


def test_no_note_or_step_prints_a_secret(tmp_path: Path) -> None:
    plan = _plan(_project(tmp_path, env=False, frontend=True))

    text = repr(plan)
    assert "hunter2" not in text


def test_the_script_parses_with_the_grammar_of_older_pythons() -> None:
    # A project can pin an older Python than the one that formats this template
    # (Python 3.14 allows `except A, B:`; earlier versions reject it).
    ast.parse(DEV_SCRIPT_TEMPLATE.read_text(encoding="utf-8"), feature_version=(3, 12))


def test_the_script_is_valid_python_and_uses_only_the_standard_library() -> None:
    tree = ast.parse(DEV_SCRIPT_TEMPLATE.read_text(encoding="utf-8"))

    modules = {
        alias.name.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    } | {
        node.module.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module
    }
    assert modules <= set(sys.stdlib_module_names), modules - set(
        sys.stdlib_module_names
    )


def test_the_script_never_uses_a_shell() -> None:
    text = DEV_SCRIPT_TEMPLATE.read_text(encoding="utf-8")

    assert "shell=True" not in text and "os.system" not in text


# --- generation ------------------------------------------------------------------


def _new(tmp_path: Path, *extra: str) -> Path:
    args = ["new", "proj", "-d", "sqlite", "--no-docker", "--no-multitenancy"]
    result = runner.invoke(app, [*args, *extra, "--path", str(tmp_path)])
    assert result.exit_code == 0, result.output
    return tmp_path / "proj"


@pytest.mark.parametrize(
    "extra", [["--no-frontend"], ["--frontend", "--no-register", "--no-crud"]]
)
def test_new_writes_the_script_and_the_readme_names_it(
    tmp_path: Path, extra: list[str]
) -> None:
    root = _new(tmp_path, *extra)

    assert (root / "scripts" / "dev.py").read_text(
        encoding="utf-8"
    ) == DEV_SCRIPT_TEMPLATE.read_text(encoding="utf-8")
    assert "uv run python scripts/dev.py" in (root / "README.md").read_text(
        encoding="utf-8"
    )


def test_add_frontend_writes_a_missing_script_and_keeps_an_existing_one(
    tmp_path: Path,
) -> None:
    root = _new(tmp_path, "--no-frontend")
    script = root / "scripts" / "dev.py"
    script.unlink()

    runner.invoke(
        app, ["add-frontend", "--no-register", "--no-crud", "--path", str(root)]
    )
    assert script.is_file()

    script.write_text("# mine\n", encoding="utf-8")
    runner.invoke(
        app,
        ["add-frontend", "--no-register", "--no-crud", "--force", "--path", str(root)],
    )
    assert script.read_text(encoding="utf-8") == "# mine\n"


def test_write_dev_script_reports_nothing_when_the_file_exists(tmp_path: Path) -> None:
    assert write_dev_script(tmp_path) == [tmp_path / "scripts" / "dev.py"]
    assert write_dev_script(tmp_path) == []


def test_bytecode_in_the_template_tree_is_not_copied_into_a_new_project(
    tmp_path: Path,
) -> None:
    stray = DEV_SCRIPT_TEMPLATE.parent / "__pycache__"
    stray.mkdir(exist_ok=True)
    (stray / "dev.cpython-314.pyc").write_bytes(b"\x00")
    try:
        root = _new(tmp_path, "--no-frontend")
    finally:
        (stray / "dev.cpython-314.pyc").unlink()
        stray.rmdir()

    assert (root / "scripts" / "dev.py").is_file()
    assert (
        not list(root.rglob("*.pyc"))
        and not (root / "scripts" / "__pycache__").exists()
    )
