"""Render the Vue + Nuxt UI frontend template tree."""

from __future__ import annotations

import re
import shutil
import tempfile
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from django_octave.errors import OctaveError
from django_octave.frontend_gen.compose import inject_project_compose
from django_octave.frontend_gen.crud_lib import ensure_lib
from django_octave.frontend_gen.detect import (
    frontend_configured,
    project_display_name,
    project_slug,
)
from django_octave.frontend_gen.django_patch import patch_django_for_frontend
from django_octave.frontend_gen.locales import (
    read_all,
    restore_all,
    write_base_locales,
)
from django_octave.languages import parse_locales
from django_octave.project.detect import detect_project
from django_octave.project.dev_script import write_dev_script
from django_octave.project.marker import update_features
from django_octave.safe_names import RULE, is_safe_project_name, is_safe_slug

FRONTEND_TEMPLATES_ROOT = (
    Path(__file__).resolve().parent.parent / "templates" / "frontend"
)


class FrontendExistsError(OctaveError, FileExistsError):
    """Raised when a frontend already exists without force."""


class FrontendSetupError(OctaveError, ValueError):
    """Raised when frontend scaffolding cannot complete safely."""


def _destination_name(template_rel: Path) -> str:
    name = template_rel.as_posix()
    if name.endswith(".j2"):
        return name[: -len(".j2")]
    return name


def _should_skip(
    template_rel: Path, *, include_register: bool, use_multitenancy: bool = False
) -> bool:
    """Skip register-only templates when registration is off, the tenant files without
    multitenancy, and the packaged locale texts."""
    posix = template_rel.as_posix()
    if "__pycache__" in template_rel.parts or template_rel.suffix == ".pyc":
        return True  # bytecode that a test or a tool left in the template tree
    if posix.startswith("src/locales/"):
        return True  # written by write_base_locales for the chosen languages
    if not use_multitenancy and posix.startswith("src/tenant/"):
        return True  # the tenant picker exists only in multitenancy projects
    if include_register:
        return False
    if posix in {
        "src/pages/RegisterView.vue.j2",
        "src/pages/RegisterView.vue",
    }:
        return True
    return False


def create_frontend_environment() -> Environment:
    if not FRONTEND_TEMPLATES_ROOT.is_dir():
        msg = f"Frontend template directory missing: {FRONTEND_TEMPLATES_ROOT}"
        raise FileNotFoundError(msg)
    return Environment(
        loader=FileSystemLoader(FRONTEND_TEMPLATES_ROOT),
        undefined=StrictUndefined,
        autoescape=select_autoescape(enabled_extensions=()),
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )


def render_frontend(
    target_dir: Path,
    *,
    project_name: str,
    project_slug: str,
    include_register: bool = False,
    locales: list[str] | None = None,
    use_multitenancy: bool = False,
) -> Path:
    """Render frontend templates into ``target_dir`` (typically ``<project>/frontend``).

    Always writes a fresh tree into ``target_dir`` (caller handles refuse/force).
    """
    if not project_name.strip():
        raise FrontendSetupError("project_name must not be empty")
    if not project_slug.strip():
        raise FrontendSetupError("project_slug must not be empty")
    if not is_safe_project_name(project_name):
        raise FrontendSetupError(f"Unsafe project_name {project_name!r}: {RULE}")
    if not is_safe_slug(project_slug):
        raise FrontendSetupError(f"Unsafe project_slug {project_slug!r}")

    codes = locales or parse_locales(None)
    env = create_frontend_environment()
    mapping: dict[str, object] = {
        "project_name": project_name,
        "project_slug": project_slug,
        "include_register": include_register,
        "use_multitenancy": use_multitenancy,
        "locales": [
            {"code": code, "ident": "locale_" + re.sub(r"\W", "_", code)}
            for code in codes
        ],
    }

    with tempfile.TemporaryDirectory(prefix="django-octave-frontend-") as tmp:
        tmp_root = Path(tmp) / "frontend"
        tmp_root.mkdir()
        for path in sorted(FRONTEND_TEMPLATES_ROOT.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(FRONTEND_TEMPLATES_ROOT)
            if _should_skip(
                rel,
                include_register=include_register,
                use_multitenancy=use_multitenancy,
            ):
                continue
            dest = tmp_root / _destination_name(rel)
            dest.parent.mkdir(parents=True, exist_ok=True)
            if path.name.endswith(".j2"):
                template = env.get_template(rel.as_posix())
                dest.write_text(template.render(mapping), encoding="utf-8")
            else:
                shutil.copy2(path, dest)

        # A refresh wipes frontend/: carry the translations of the chosen languages across.
        saved = {c: d for c, d in read_all(target_dir).items() if c in codes}
        if target_dir.exists():
            shutil.rmtree(target_dir)
        target_dir.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(tmp_root), str(target_dir))
        write_base_locales(target_dir, codes)
        restore_all(target_dir, saved)

    return target_dir


def scaffold_frontend(
    root: Path,
    *,
    include_register: bool = False,
    force: bool = False,
    project_name: str | None = None,
    project_slug_name: str | None = None,
    locales: list[str] | None = None,
    use_multitenancy: bool = False,
) -> Path:
    """Render ``frontend/`` only (no Django/Compose patches). Prefer ``setup_frontend``."""
    root = root.resolve()
    if frontend_configured(root) and not force:
        raise FrontendExistsError(
            "Frontend already looks configured "
            "(frontend/package.json or non-empty frontend/). Use --force to refresh."
        )

    name = project_name or project_display_name(root)
    slug = project_slug_name or project_slug(root)
    target = root / "frontend"
    return render_frontend(
        target,
        project_name=name,
        project_slug=slug,
        include_register=include_register,
        locales=locales,
        use_multitenancy=use_multitenancy,
    )


def setup_frontend(
    root: Path,
    *,
    include_register: bool = False,
    force: bool = False,
    project_name: str | None = None,
    project_slug_name: str | None = None,
    locales: list[str] | None = None,
) -> list[Path]:
    """Full frontend setup: SPA tree, Django CORS/auth, optional Compose.

    Returns paths written or updated.
    """
    root = root.resolve()
    written: list[Path] = []

    frontend_dir = scaffold_frontend(
        root,
        include_register=include_register,
        force=force,
        project_name=project_name,
        project_slug_name=project_slug_name,
        locales=locales,
        use_multitenancy=detect_project(root).use_multitenancy,
    )
    written.append(frontend_dir)
    # The shared CRUD library (src/lib) belongs to every frontend, with or without pages.
    ensure_lib(frontend_dir)
    # A project that gains a frontend later has no start script yet (new writes one).
    written.extend(write_dev_script(root))

    patched = patch_django_for_frontend(
        root,
        include_register=include_register,
        force=force,
    )
    written.extend(patched)

    written.extend(inject_project_compose(root, force=force))
    # register mirrors this run: patching the URLs removes the route when it is off.
    update_features(root, frontend=True, register=include_register)
    return written
