"""Generate factory-boy factories and pytest stubs for a model."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from django_octave.api_parts.ownership_gen import viewset_owner_field
from django_octave.errors import OctaveError
from django_octave.formatting import format_written_python
from django_octave.inspect.model_fields import (
    ModelFieldInfo,
    inspect_model_fields_path,
    resolve_related_app_and_model,
)
from django_octave.models_gen.cst_util import class_exists
from django_octave.naming import pascal_to_snake
from django_octave.rendering.text import render_text

_OMIT_TYPES = frozenset(
    {
        "ManyToManyField",
        "FileField",
        "ImageField",
        "JSONField",
        "BinaryField",
    }
)
_AUTO_SKIP = frozenset({"created_at", "updated_at", "id"})


class StubExistsError(OctaveError, FileExistsError):
    """Raised when factory/test files already exist without force."""


@dataclass
class StubOptions:
    app_name: str
    model_name: str
    force: bool = False


def factory_module_stem(app_name: str, model_name: str) -> str:
    return f"{app_name}_{pascal_to_snake(model_name)}"


def factory_class_name(model_name: str) -> str:
    return f"{model_name}Factory"


def _field_factory_line(
    name: str,
    ftype: str,
    *,
    app_name: str,
    info: ModelFieldInfo,
) -> str | None:
    if name in _AUTO_SKIP or ftype in _OMIT_TYPES:
        return None
    if name in info.relations:
        rel = info.relations[name]
        if rel.kind == "m2m":
            return None
        to = rel.to or ""
        rel_app, rel_model = resolve_related_app_and_model(
            to if to else name, default_app=app_name
        )
        # User / AUTH_USER_MODEL style
        if rel_model in {"User", "AbstractUser"} or to in {
            "settings.AUTH_USER_MODEL",
            "AUTH_USER_MODEL",
        }:
            return f"    {name} = factory.SubFactory(UserFactory)"
        if rel_app and rel_model:
            stem = factory_module_stem(rel_app, rel_model)
            return (
                f"    {name} = factory.SubFactory("
                f'"tests.factories.{stem}.{rel_model}Factory")'
            )
        return (
            f"    # TODO: wire SubFactory for {name} → {to or rel_model}\n"
            f"    # {name} = factory.SubFactory(...)"
        )

    if ftype in {"CharField", "SlugField"}:
        if name in {"name", "title", "slug"}:
            return f'    {name} = factory.Sequence(lambda n: f"{name}-{{n}}")'
        return f'    {name} = factory.Sequence(lambda n: f"{name}-{{n}}")'
    if ftype == "TextField":
        return f'    {name} = factory.Faker("paragraph")'
    if ftype == "EmailField":
        return f'    {name} = factory.Sequence(lambda n: f"{name}{{n}}@example.com")'
    if ftype == "BooleanField":
        return f"    {name} = True"
    if ftype in {
        "IntegerField",
        "PositiveIntegerField",
        "SmallIntegerField",
        "BigIntegerField",
    }:
        return f"    {name} = factory.Sequence(lambda n: n)"
    if ftype == "UUIDField":
        return f'    {name} = factory.Faker("uuid4")'
    if ftype in {"DateField", "DateTimeField", "TimeField"}:
        return f'    {name} = factory.Faker("date_time")'
    if ftype == "DecimalField":
        return f'    {name} = "0.00"'
    if ftype == "FloatField":
        return f"    {name} = 0.0"
    # Unknown: skip with comment
    return f"    # TODO: factory default for {name} ({ftype})"


def build_model_factory_source(
    *,
    app_name: str,
    model_name: str,
    info: ModelFieldInfo,
) -> str:
    field_lines: list[str] = []
    for name, ftype in info.fields.items():
        line = _field_factory_line(name, ftype, app_name=app_name, info=info)
        if line:
            field_lines.append(line)
    if info.has_tenant_aware:
        field_lines.insert(
            0, '    tenant = factory.SubFactory("tests.factories.tenant.TenantFactory")'
        )
    return render_text(
        "model_factory.py.j2",
        app_name=app_name,
        model_name=model_name,
        factory_name=factory_class_name(model_name),
        needs_user=any("SubFactory(UserFactory)" in line for line in field_lines),
        field_lines=field_lines,
    )


def build_tenant_factory_source() -> str:
    return render_text("tenant_factory.py.j2")


def build_user_factory_source() -> str:
    return render_text("user_factory.py.j2")


def detect_viewset_allows_anonymous(views_source: str, viewset_class: str) -> bool:
    """Return True if ``viewset_class`` looks like it uses AllowAny."""
    if viewset_class not in views_source or "AllowAny" not in views_source:
        return False
    # Narrow to the class body: from class line until next top-level class or EOF.
    pattern = rf"class {re.escape(viewset_class)}\b[\s\S]*?(?=\nclass |\Z)"
    match = re.search(pattern, views_source)
    if not match:
        return False
    body = match.group(0)
    return "permission_classes" in body and "AllowAny" in body


def _owner_factory_kw(info: ModelFieldInfo) -> str:
    """Return ``author=user``-style kwargs when a User FK is present."""
    for name, rel in info.relations.items():
        if rel.kind == "m2m":
            continue
        to = rel.to or ""
        _, rel_model = resolve_related_app_and_model(to if to else name, default_app="")
        is_user = (
            rel_model in {"User", "AbstractUser"}
            or to.endswith(".User")
            or to in {"settings.AUTH_USER_MODEL", "AUTH_USER_MODEL"}
            or "AUTH_USER_MODEL" in to
        )
        if is_user:
            return f"{name}=user"
    return ""


def build_api_test_source(
    *,
    app_name: str,
    model_name: str,
    tenant_aware: bool = False,
    anonymous_list_ok: bool = False,
    owner_kw: str = "",
    owner_field: str | None = None,
) -> str:
    """API test module for one model's viewset.

    With ``owner_field`` (an owner-scoped viewset) the smoke tests create rows owned by the
    requester and four isolation tests are appended.
    """
    if owner_field:
        owner_kw = f"{owner_field}=user"
    factory_name = factory_class_name(model_name)
    kwargs = ", ".join(
        k for k in ("tenant=tenant" if tenant_aware else "", owner_kw) if k
    )
    other_kwargs = ", ".join(k for k in ("tenant=TenantFactory()", owner_kw) if k)
    if tenant_aware:
        client, owner_args, other_args = (
            "tenant_client",
            "tenant_client, tenant, user",
            "tenant_client, tenant",
        )
        manager = "all_objects"
    else:
        client, owner_args, other_args = (
            "auth_client",
            "auth_client, user",
            "auth_client",
        )
        manager = "objects"
    theirs_kwargs = ", ".join(
        k
        for k in (
            "tenant=tenant" if tenant_aware else "",
            f"{owner_field}=UserFactory()" if owner_field else "",
        )
        if k
    )
    return render_text(
        "api_test.py.j2",
        app_name=app_name,
        model_name=model_name,
        snake=pascal_to_snake(model_name),
        stem=factory_module_stem(app_name, model_name),
        factory_name=factory_name,
        tenant_aware=tenant_aware,
        anonymous_list_ok=anonymous_list_ok,
        owner_field=owner_field,
        factory_call=f"{factory_name}({kwargs})",
        other_tenant_call=f"{factory_name}({other_kwargs})",
        owner_fixture=", user" if owner_kw else "",
        auth_args="auth_client, user" if owner_kw else "auth_client",
        client=client,
        owner_args=owner_args,
        other_args=other_args,
        manager=manager,
        theirs=f"{factory_name}({theirs_kwargs})",
    )


def build_model_test_source(
    *,
    app_name: str,
    model_name: str,
) -> str:
    return render_text(
        "model_test.py.j2",
        app_name=app_name,
        model_name=model_name,
        stem=factory_module_stem(app_name, model_name),
        factory_name=factory_class_name(model_name),
        snake=pascal_to_snake(model_name),
    )


def ensure_test_fixtures(
    conftest_path: Path, *, use_multitenancy: bool = False
) -> bool:
    """Append missing api_client/user/auth_client (and tenant) fixtures.

    Return True if the file changed.
    """
    if not conftest_path.exists():
        source = render_text("conftest_base.py.j2")
    else:
        source = conftest_path.read_text(encoding="utf-8")
    original = source
    if not (
        "def api_client" in source
        and "def auth_client" in source
        and "def user" in source
    ):
        if "import pytest" not in source:
            source = "import pytest\n" + source
        source = source.rstrip() + "\n\n" + render_text("conftest_fixtures.py.j2")
    if use_multitenancy and "def tenant_client" not in source:
        source = (
            source.rstrip() + "\n\n" + render_text("conftest_tenant_fixtures.py.j2")
        )
    if source == original and conftest_path.exists():
        return False
    conftest_path.write_text(source, encoding="utf-8")
    return True


def _ensure_pkg(dir_path: Path) -> None:
    dir_path.mkdir(parents=True, exist_ok=True)
    init = dir_path / "__init__.py"
    if not init.exists():
        init.write_text("", encoding="utf-8")


def write_tests(
    project_root: Path,
    app_dir: Path,
    *,
    options: StubOptions,
    use_multitenancy: bool,
) -> list[Path]:
    """Write factory + API/model tests. Returns list of paths written/updated."""
    models_path = app_dir / "models.py"
    info = inspect_model_fields_path(models_path, options.model_name)
    snake = pascal_to_snake(options.model_name)
    stem = factory_module_stem(options.app_name, options.model_name)

    tests_dir = project_root / "tests"
    factories_dir = tests_dir / "factories"
    _ensure_pkg(tests_dir)
    _ensure_pkg(factories_dir)

    factory_path = factories_dir / f"{stem}.py"
    user_path = factories_dir / "user.py"
    views_path = app_dir / "views.py"
    has_viewset = views_path.is_file() and class_exists(
        views_path.read_text(encoding="utf-8"), f"{options.model_name}ViewSet"
    )
    api_path = tests_dir / f"test_{options.app_name}_{snake}_api.py"
    model_path = tests_dir / f"test_{options.app_name}_{snake}_model.py"
    target_test = api_path if has_viewset else model_path

    if not options.force:
        if factory_path.exists() and class_exists(
            factory_path.read_text(encoding="utf-8"),
            factory_class_name(options.model_name),
        ):
            raise StubExistsError(
                f"{factory_class_name(options.model_name)} already exists in "
                f"{factory_path}. Use --force to replace it."
            )
        if target_test.exists():
            raise StubExistsError(
                f"{target_test} already exists. Use --force to replace it."
            )

    written: list[Path] = []

    if not user_path.exists() or options.force:
        # Only overwrite user factory on force if we created it empty? Prefer create-if-missing
        if not user_path.exists():
            user_path.write_text(build_user_factory_source(), encoding="utf-8")
            written.append(user_path)

    factory_path.write_text(
        build_model_factory_source(
            app_name=options.app_name,
            model_name=options.model_name,
            info=info,
        ),
        encoding="utf-8",
    )
    written.append(factory_path)

    tenant_aware = use_multitenancy and info.has_tenant_aware
    if tenant_aware:
        tenant_factory = factories_dir / "tenant.py"
        if not tenant_factory.exists():
            tenant_factory.write_text(build_tenant_factory_source(), encoding="utf-8")
            written.append(tenant_factory)
    if has_viewset:
        views_src = views_path.read_text(encoding="utf-8")
        anonymous_ok = detect_viewset_allows_anonymous(
            views_src, f"{options.model_name}ViewSet"
        )
        api_path.write_text(
            build_api_test_source(
                app_name=options.app_name,
                model_name=options.model_name,
                tenant_aware=tenant_aware,
                anonymous_list_ok=anonymous_ok,
                owner_kw=_owner_factory_kw(info),
                owner_field=viewset_owner_field(
                    views_src, f"{options.model_name}ViewSet"
                ),
            ),
            encoding="utf-8",
        )
        format_written_python(api_path)
        written.append(api_path)
    else:
        model_path.write_text(
            build_model_test_source(
                app_name=options.app_name,
                model_name=options.model_name,
            ),
            encoding="utf-8",
        )
        format_written_python(model_path)
        written.append(model_path)

    format_written_python(factory_path)
    ensure_test_fixtures(tests_dir / "conftest.py", use_multitenancy=tenant_aware)
    return written
