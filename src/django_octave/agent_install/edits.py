"""Change one file's text safely.

Each function takes the file's current text (``None`` if it does not exist) and returns
the new text, or raises :class:`InstallError` with a message that names the file and the
fix. None of them writes anything. The rules they keep:

* a file that cannot be parsed is refused, never rewritten;
* text the user wrote is never changed: only our own entry, block or owned file is;
* applying the same edit twice gives the same text.
"""

from __future__ import annotations

import hashlib
import json
import re
import tomllib

from django_octave.agent_install.base import Block, Edit, JsonKey, Whole
from django_octave.errors import OctaveError

MARKERS: dict[str, tuple[str, str]] = {
    "markdown": ("<!-- django-octave:begin -->", "<!-- django-octave:end -->"),
    "toml": ("# >>> django-octave >>>", "# <<< django-octave <<<"),
}
_STAMP_RE = re.compile(r"\n?<!-- django-octave:sha256=([0-9a-f]{64}) -->\n?")


class InstallError(OctaveError, ValueError):
    """Raised when a file cannot be changed safely; the message says why and what to do."""


# --- JSON entry --------------------------------------------------------------------


def _indent_of(text: str) -> str | int:
    """The indentation an existing JSON file uses, so a merge does not reformat it."""
    for line in text.splitlines():
        stripped = line.lstrip(" \t")
        if stripped and stripped != line:
            lead = line[: len(line) - len(stripped)]
            return lead if lead.startswith("\t") else len(lead)
    return 2


def merge_json_key(existing: str | None, edit: JsonKey, where: str) -> str:
    """Set ``edit.key_path`` to ``edit.value`` in a JSON object, keeping every other key."""
    if existing is None or not existing.strip():
        data: dict[str, object] = {}
        indent: str | int = 2
    else:
        try:
            parsed = json.loads(existing)
        except json.JSONDecodeError as exc:
            msg = (
                f"{where} is not valid JSON ({exc.msg}, line {exc.lineno}); "
                "fix it or remove it, then run the command again"
            )
            raise InstallError(msg) from exc
        if not isinstance(parsed, dict):
            msg = f"{where} must contain a JSON object, not {type(parsed).__name__}"
            raise InstallError(msg)
        data, indent = parsed, _indent_of(existing)

    *parents, leaf = edit.key_path
    node = data
    for depth, key in enumerate(parents, start=1):
        child = node.setdefault(key, {})
        if not isinstance(child, dict):
            msg = f"{where}: {'.'.join(edit.key_path[:depth])} must be a JSON object"
            raise InstallError(msg)
        node = child
    if node.get(leaf) == edit.value and existing is not None:
        return existing  # already as wanted: do not reformat the user's file
    node[leaf] = dict(edit.value)
    return json.dumps(data, indent=indent, ensure_ascii=False) + "\n"


# --- marked block ------------------------------------------------------------------


def _newline(existing: str) -> str:
    return "\r\n" if "\r\n" in existing else "\n"


def replace_block(existing: str | None, edit: Block, where: str) -> str:
    """Put ``edit.body`` between our markers, adding the block at the end if it is new."""
    begin, end = MARKERS[edit.style]
    newline = _newline(existing or "")
    block = newline.join([begin, *edit.body.rstrip("\n").splitlines(), end])
    if existing is None or not existing.strip():
        return block + newline

    starts = [m.start() for m in re.finditer(re.escape(begin), existing)]
    ends = [m.start() for m in re.finditer(re.escape(end), existing)]
    if not starts and not ends:
        separator = "" if existing.endswith(("\n", "\r\n")) else newline
        return f"{existing}{separator}{newline}{block}{newline}"
    if len(starts) != 1 or len(ends) != 1 or ends[0] < starts[0]:
        msg = (
            f"{where} has an unbalanced or repeated django-octave block "
            f"({len(starts)} begin, {len(ends)} end marker(s)); "
            "keep exactly one pair or remove them, then run the command again"
        )
        raise InstallError(msg)
    return existing[: starts[0]] + block + existing[ends[0] + len(end) :]


def _check_unique(text: str, edit: Block, where: str) -> None:
    """No second array entry may carry the same key value as our block's entry."""
    assert edit.unique is not None
    array, key = edit.unique
    ours = tomllib.loads(edit.body).get(array, [{}])[0].get(key)
    entries = tomllib.loads(text).get(array, [])
    if sum(1 for entry in entries if entry.get(key) == ours) > 1:
        msg = (
            f"{where} already has a [[{array}]] entry with {key} = {ours!r} outside the "
            "django-octave block; keep only one"
        )
        raise InstallError(msg)


def _check_toml(text: str, where: str, *, before: str | None) -> None:
    """The result must parse; say whether the user's file or our change is the problem."""
    if before is not None and before.strip():
        try:
            tomllib.loads(before)
        except tomllib.TOMLDecodeError as exc:
            msg = (
                f"{where} is not valid TOML ({exc}); fix it, then run the command again"
            )
            raise InstallError(msg) from exc
    try:
        tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        msg = (
            f"{where} would not be valid TOML after the change ({exc}). If it already "
            "defines the same table outside the django-octave block, keep only one"
        )
        raise InstallError(msg) from exc


# --- file we own -------------------------------------------------------------------


def stamp(text: str) -> str:
    """``text`` followed by a hash line, which later shows whether the user edited it."""
    body = text if text.endswith("\n") else text + "\n"
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    return f"{body}\n<!-- django-octave:sha256={digest} -->\n"


def _last_stamp(existing: str) -> re.Match[str] | None:
    matches = list(_STAMP_RE.finditer(existing))
    return matches[-1] if matches else None


def is_untouched(existing: str) -> bool:
    """True if ``existing`` is a stamped file that nobody has edited since."""
    match = _last_stamp(existing)
    if match is None or existing[match.end() :].strip():
        return False  # no stamp, or text was added after it
    body = existing[: match.start()]  # stamp() put its separator newline in the match
    return hashlib.sha256(body.encode("utf-8")).hexdigest() == match.group(1)


def write_whole(existing: str | None, edit: Whole, where: str, *, force: bool) -> str:
    """The stamped text of a file we own; refuses to replace a file the user changed."""
    wanted = stamp(edit.text)
    if existing is None or existing == wanted:
        return wanted
    if is_untouched(existing) or force:
        return wanted
    reason = (
        "was edited since django-octave wrote it"
        if _STAMP_RE.search(existing)
        else ("exists and was not written by django-octave")
    )
    msg = f"{where} {reason}; use --force to replace it"
    raise InstallError(msg)


# --- dispatch ----------------------------------------------------------------------


def apply_edit(
    existing: str | None, edit: Edit, where: str, *, force: bool = False
) -> str:
    """The new text of a file after ``edit``."""
    if isinstance(edit, JsonKey):
        return merge_json_key(existing, edit, where)
    if isinstance(edit, Block):
        text = replace_block(existing, edit, where)
        if edit.style == "toml":
            _check_toml(text, where, before=existing)
            if edit.unique is not None:
                _check_unique(text, edit, where)
        return text
    return write_whole(existing, edit, where, force=force)


__all__ = [
    "InstallError",
    "apply_edit",
    "is_untouched",
    "merge_json_key",
    "replace_block",
    "stamp",
    "write_whole",
]
