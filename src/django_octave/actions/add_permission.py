"""``add_permission``: create or refresh a DRF BasePermission subclass."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from django_octave.actions.base import (
    PROJECT_PATH_HELP,
    Action,
    ActionOutcome,
    arg_field,
    require_arguments,
)
from django_octave.api_parts.ownership_gen import apply_owner_scoping
from django_octave.api_parts.permission_gen import (
    PRESETS,
    PermissionOptions,
    resolve_viewset_class_name,
    validate_preset,
    viewset_has_tenant_mixin,
    wire_permission_to_viewset,
    write_permission,
)
from django_octave.naming import validate_app_name, validate_model_name
from django_octave.project.detect import detect_project
from django_octave.safe_names import validate_owner_attr

_OWNER_NOT_WIRED = (
    "This class only checks single objects. To also limit list endpoints to the "
    "owner's rows and set the owner on the server, wire it with `--viewset` or "
    "create the viewset with this permission (both add `OwnerScopedMixin`):"
)


@dataclass(frozen=True, slots=True)
class AddPermissionArgs:
    app: str = arg_field("Existing app under apps/.")
    class_name: str = arg_field("Permission class name (PascalCase, e.g. IsOwner).")
    preset: str = arg_field(
        f"Preset: {', '.join(sorted(PRESETS))} (default: owner).", default="owner"
    )
    owner_attr: str = arg_field(
        "Object attribute for owner preset (default: owner).", default="owner"
    )
    viewset: str | None = arg_field(
        "Wire onto Model or ModelViewSet (sets permission_classes).", default=None
    )
    append: bool = arg_field(
        "With viewset: append instead of replacing permission_classes.", default=False
    )
    path: Path = arg_field(PROJECT_PATH_HELP, default=Path("."))
    force: bool = arg_field("Replace an existing permission class.", default=False)


def run(args: AddPermissionArgs) -> ActionOutcome:
    require_arguments(args, "app", "class_name")
    validate_owner_attr(args.owner_attr)
    project = detect_project(args.path)
    app = validate_app_name(args.app)
    # Reuse the PascalCase validator (IsOwner, IsStaffOrRead, ...).
    name = validate_model_name(args.class_name)
    preset_name = validate_preset(
        args.preset, use_multitenancy=project.use_multitenancy
    )
    app_dir = project.apps_dir / app
    if not app_dir.is_dir():
        raise FileNotFoundError(
            f"App apps.{app} not found. Run: django-octave add {app}"
        )

    perm_path = write_permission(
        app_dir,
        options=PermissionOptions(
            app_name=app,
            class_name=name,
            preset=preset_name,
            owner_attr=args.owner_attr,
            viewset=args.viewset,
            append=args.append,
            force=args.force,
        ),
    )
    wired: str | None = None
    scoping_notes: list[str] = []
    warnings: tuple[str, ...] = ()
    if args.viewset:
        viewset_class = resolve_viewset_class_name(args.viewset)
        wire_permission_to_viewset(
            app_dir / "views.py",
            app_name=app,
            viewset_class=viewset_class,
            permission_class=name,
            append=args.append,
        )
        wired = viewset_class
        if preset_name == "owner":
            scoping_notes = apply_owner_scoping(
                app_dir, viewset_class=viewset_class, owner_attr=args.owner_attr
            )
        if preset_name == "tenant_member" and not viewset_has_tenant_mixin(
            app_dir / "views.py", viewset_class
        ):
            warnings = (
                f"{viewset_class} has no TenantScopedMixin, so tenant_member will "
                f"deny every request. Add it first in the class bases "
                f"(from apps.core.tenancy import TenantScopedMixin).",
            )

    notes = [
        f"Preset: `{preset_name}`",
        f"Updated `{perm_path.relative_to(project.root)}`",
    ]
    if wired:
        notes.append(f"Wired to `{wired}` (`append={args.append}`)")
    notes.extend(scoping_notes)
    return ActionOutcome(
        title=f"Permission `{name}`",
        warnings=warnings,
        notes=tuple(notes),
        next_intro=_OWNER_NOT_WIRED if preset_name == "owner" and not wired else "",
        next_steps=(
            f"django-octave add-viewset {app} YourModel --permission {name} --force",
        ),
    )


ACTION = Action(
    name="add_permission",
    summary="Create or refresh a DRF BasePermission subclass in permissions.py.",
    args=AddPermissionArgs,
    run=run,
    force_field="force",
)
