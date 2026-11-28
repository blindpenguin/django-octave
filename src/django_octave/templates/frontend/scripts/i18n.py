#!/usr/bin/env python3
"""Convert the locale files of this frontend to gettext .po files and back.

    python scripts/i18n.py export    # src/locales/CODE.json -> locales-po/CODE.po
    python scripts/i18n.py import    # locales-po/CODE.po    -> src/locales/CODE.json

The message id of an entry is its key (for example ``models.notes.fields.title``) and the
message string is its text; the text of the fallback language is added as a comment so a
translator sees the source. Plurals stay in vue-i18n's ``a | b`` form inside the message
string (the .po plural-forms mechanism is not used). Standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCALES = ROOT / "src" / "locales"
PO_DIR = ROOT / "locales-po"
_FALLBACK = re.compile(r"fallbackLocale:\s*['\"]([A-Za-z-]+)['\"]")
_ESCAPES = {"\\": "\\\\", '"': '\\"', "\n": "\\n", "\t": "\\t", "\r": "\\r"}
_UNESCAPES = {"\\": "\\", '"': '"', "n": "\n", "t": "\t", "r": "\r"}


class PoError(Exception):
    """A .po or locale file that cannot be used; the message names the file and line."""


@dataclass
class Entry:
    key: str
    text: str
    fuzzy: bool
    line: int


# --- locale files --------------------------------------------------------------------


def read_json(path: Path) -> dict[str, object]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PoError(f"{path}: cannot read the locale file ({exc})") from exc
    if not isinstance(data, dict):
        raise PoError(f"{path}: a locale file must hold a JSON object")
    return data


def flatten(data: dict[str, object], prefix: str = "") -> dict[str, str]:
    flat: dict[str, str] = {}
    for key, value in data.items():
        path = f"{prefix}{key}"
        if isinstance(value, dict):
            flat.update(flatten(value, f"{path}."))
        elif isinstance(value, str):
            flat[path] = value
        else:
            raise PoError(
                f"{path}: only text values can be exported, not {type(value).__name__}"
            )
    return flat


def set_path(data: dict[str, object], key: str, text: str) -> None:
    node = data
    *parents, leaf = key.split(".")
    for part in parents:
        child = node.get(part)
        if not isinstance(child, dict):
            raise KeyError(key)
        node = child
    if not isinstance(node.get(leaf), str):
        raise KeyError(key)
    node[leaf] = text


def fallback_code() -> str:
    try:
        match = _FALLBACK.search((ROOT / "src" / "i18n.ts").read_text(encoding="utf-8"))
    except OSError:
        match = None
    return match.group(1) if match else "en"


# --- .po writing and parsing ---------------------------------------------------------


def quote(text: str) -> str:
    return '"' + "".join(_ESCAPES.get(ch, ch) for ch in text) + '"'


def build_po(code: str, texts: dict[str, str], source: dict[str, str] | None) -> str:
    lines = [
        'msgid ""',
        'msgstr ""',
        '"Content-Type: text/plain; charset=UTF-8\\n"',
        '"Content-Transfer-Encoding: 8bit\\n"',
        f'"Language: {code}\\n"',
        "",
    ]
    for key, text in texts.items():
        if source is not None and key in source:
            comment = source[key].replace("\n", " ")
            lines.append(f"#. {comment}")
        lines.append(f"msgid {quote(key)}")
        lines.append(f"msgstr {quote(text)}")
        lines.append("")
    return "\n".join(lines)


def unquote(raw: str, path: Path, number: int) -> str:
    raw = raw.strip()
    if len(raw) < 2 or raw[0] != '"' or raw[-1] != '"':
        raise PoError(f"{path}:{number}: expected a quoted string")
    out: list[str] = []
    body = raw[1:-1]
    index = 0
    while index < len(body):
        ch = body[index]
        if ch == "\\":
            index += 1
            if index >= len(body) or body[index] not in _UNESCAPES:
                raise PoError(f"{path}:{number}: unknown escape in the string")
            out.append(_UNESCAPES[body[index]])
        elif ch == '"':
            raise PoError(f"{path}:{number}: unescaped quote in the string")
        else:
            out.append(ch)
        index += 1
    return "".join(out)


def parse_po(path: Path) -> list[Entry]:
    """The entries of a .po file (without the header); raises PoError with file and line."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        raise PoError(f"{path}: cannot read the file ({exc})") from exc
    entries: list[Entry] = []
    msgid: str | None = None
    msgstr: str | None = None
    field: str | None = None
    fuzzy = False
    start = 0

    def flush() -> None:
        nonlocal msgid, msgstr, fuzzy, field
        if msgid is not None:
            if msgstr is None:
                raise PoError(f"{path}:{start}: msgid without msgstr")
            if msgid != "":  # the empty msgid is the header
                entries.append(Entry(msgid, msgstr, fuzzy, start))
        msgid = msgstr = field = None
        fuzzy = False

    for number, raw in enumerate(lines, start=1):
        line = raw.strip()
        if not line:
            flush()
        elif line.startswith("#~"):
            continue
        elif line.startswith("#,"):
            if msgid is not None and msgstr is not None:
                flush()
            fuzzy = fuzzy or "fuzzy" in line
        elif line.startswith("#"):
            if msgid is not None and msgstr is not None:
                flush()
        elif (
            line.startswith("msgctxt")
            or line.startswith("msgid_plural")
            or line.startswith("msgstr[")
        ):
            raise PoError(
                f"{path}:{number}: msgctxt and plural forms are not supported here"
            )
        elif line.startswith("msgid"):
            if msgid is not None and msgstr is not None:
                flush()
            start = number
            msgid = unquote(line[len("msgid") :], path, number)
            field = "msgid"
        elif line.startswith("msgstr"):
            if msgid is None:
                raise PoError(f"{path}:{number}: msgstr without msgid")
            msgstr = unquote(line[len("msgstr") :], path, number)
            field = "msgstr"
        elif line.startswith('"'):
            piece = unquote(line, path, number)
            if field == "msgid" and msgid is not None:
                msgid += piece
            elif field == "msgstr" and msgstr is not None:
                msgstr += piece
            else:
                raise PoError(f"{path}:{number}: a string outside of msgid or msgstr")
        else:
            raise PoError(f"{path}:{number}: cannot read the line")
    flush()
    return entries


# --- commands ------------------------------------------------------------------------


def codes() -> list[str]:
    return sorted(p.stem for p in LOCALES.glob("*.json"))


def export() -> int:
    fallback = fallback_code()
    if not codes():
        print(f"No locale files in {LOCALES}", file=sys.stderr)
        return 1
    source = (
        flatten(read_json(LOCALES / f"{fallback}.json"))
        if (LOCALES / f"{fallback}.json").is_file()
        else None
    )
    outputs: dict[Path, str] = {}
    for code in codes():
        texts = flatten(read_json(LOCALES / f"{code}.json"))
        outputs[PO_DIR / f"{code}.po"] = build_po(
            code, texts, None if code == fallback else source
        )
    PO_DIR.mkdir(exist_ok=True)
    for path, text in outputs.items():
        path.write_text(text, encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)}")
    return 0


def do_import() -> int:
    updates: dict[Path, dict[str, object]] = {}
    reports: list[str] = []
    for po in sorted(PO_DIR.glob("*.po")):
        target = LOCALES / f"{po.stem}.json"
        if not target.is_file():
            reports.append(f"{po.name}: no locale file {target.name}; skipped")
            continue
        data = read_json(target)
        before = json.dumps(data, sort_keys=False)
        for entry in parse_po(po):
            if entry.fuzzy:
                reports.append(
                    f"{po.name}:{entry.line}: fuzzy entry {entry.key!r} skipped"
                )
            elif entry.text == "":
                continue  # untranslated: keep the text in the locale file
            else:
                try:
                    set_path(data, entry.key, entry.text)
                except KeyError:
                    reports.append(
                        f"{po.name}:{entry.line}: unknown key {entry.key!r} ignored"
                    )
        if json.dumps(data, sort_keys=False) != before:
            updates[target] = data
    for target, data in updates.items():
        target.write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(f"updated {target.relative_to(ROOT)}")
    for report in reports:
        print(f"note: {report}", file=sys.stderr)
    if not updates:
        print("nothing to update")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Convert locale files to .po files and back."
    )
    parser.add_argument("command", choices=["export", "import"])
    args = parser.parse_args(argv)
    try:
        return export() if args.command == "export" else do_import()
    except PoError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
