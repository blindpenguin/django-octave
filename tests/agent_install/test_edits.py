"""The safe edits: JSON entry, marked block (Markdown and TOML), and files we own."""

from __future__ import annotations

import json
import tomllib

import pytest

from django_octave.agent_install.base import Block, JsonKey, Whole
from django_octave.agent_install.edits import (
    MARKERS,
    InstallError,
    apply_edit,
    is_untouched,
    merge_json_key,
    replace_block,
    stamp,
    write_whole,
)

ENTRY = {
    "command": "uvx",
    "args": ["--from", "django-octave[mcp]", "django-octave-mcp"],
}
KEY = JsonKey(("mcpServers", "django-octave"), ENTRY)
MD_BEGIN, MD_END = MARKERS["markdown"]
TOML_BEGIN, TOML_END = MARKERS["toml"]


# --- JSON entry --------------------------------------------------------------------


def test_a_new_json_file_gets_the_entry_with_two_space_indentation() -> None:
    text = merge_json_key(None, KEY, "f.json")

    assert json.loads(text) == {"mcpServers": {"django-octave": ENTRY}}
    assert text.startswith('{\n  "mcpServers": {\n    "django-octave": {')
    assert text.endswith("}\n")


@pytest.mark.parametrize("existing", ["", "   \n"])
def test_an_empty_json_file_is_treated_as_new(existing: str) -> None:
    assert json.loads(merge_json_key(existing, KEY, "f.json")) == {
        "mcpServers": {"django-octave": ENTRY}
    }


def test_other_keys_and_other_servers_are_kept_in_their_order() -> None:
    existing = json.dumps(
        {"theme": "dark", "mcpServers": {"other": {"command": "x"}}, "last": [1, 2]},
        indent=2,
    )

    result = json.loads(merge_json_key(existing, KEY, "f.json"))

    assert list(result) == ["theme", "mcpServers", "last"]
    assert result["mcpServers"]["other"] == {"command": "x"}
    assert result["mcpServers"]["django-octave"] == ENTRY
    assert result["last"] == [1, 2]


def test_an_entry_that_is_already_as_wanted_leaves_the_file_byte_identical() -> None:
    # Odd formatting and a key order that json.dumps would change: it must not be touched.
    existing = '{"mcpServers":{"django-octave":' + json.dumps(ENTRY) + ',"b":1},"a":2}'

    assert merge_json_key(existing, KEY, "f.json") == existing


def test_a_changed_entry_is_replaced_and_nothing_else() -> None:
    old = {**ENTRY, "args": ["old"]}
    existing = json.dumps(
        {"mcpServers": {"django-octave": old, "keep": {"command": "k"}}}, indent=2
    )

    result = json.loads(merge_json_key(existing, KEY, "f.json"))

    assert result["mcpServers"]["django-octave"] == ENTRY
    assert result["mcpServers"]["keep"] == {"command": "k"}


@pytest.mark.parametrize(
    ("indent", "first_line"), [(4, '    "mcpServers"'), ("\t", '\t"mcpServers"')]
)
def test_the_indentation_of_the_existing_file_is_kept(
    indent: object, first_line: str
) -> None:
    existing = json.dumps({"other": 1}, indent=indent) + "\n"

    result = merge_json_key(existing, KEY, "f.json")

    assert any(line.startswith(first_line) for line in result.splitlines())


def test_non_ascii_text_is_not_escaped() -> None:
    existing = json.dumps({"name": "Übung — 日本"}, ensure_ascii=False)

    assert "Übung — 日本" in merge_json_key(existing, KEY, "f.json")


@pytest.mark.parametrize(
    ("existing", "fragment"),
    [
        ("{not json", "is not valid JSON"),
        ('{"a": 1,}', "is not valid JSON"),
        ("// comment\n{}", "is not valid JSON"),
        ("[1, 2]", "must contain a JSON object"),
        ('{"mcpServers": []}', "mcpServers must be a JSON object"),
        ('{"mcpServers": {"django-octave": 1}, "x": 1}', ""),  # replaced: not an error
    ],
)
def test_a_file_that_is_not_the_expected_json_is_refused_with_its_name(
    existing: str, fragment: str
) -> None:
    if not fragment:
        assert merge_json_key(existing, KEY, "f.json")
        return

    with pytest.raises(InstallError, match="f.json") as info:
        merge_json_key(existing, KEY, "f.json")

    assert fragment in str(info.value)


def test_a_single_key_path_sets_a_top_level_entry() -> None:
    result = merge_json_key('{"a": 1}', JsonKey(("servers",), {"x": 1}), "f.json")

    assert json.loads(result) == {"a": 1, "servers": {"x": 1}}


# --- marked block: Markdown --------------------------------------------------------


def test_a_new_markdown_file_is_just_the_block() -> None:
    text = replace_block(None, Block("Use django-octave.", "markdown"), "AGENTS.md")

    assert text == f"{MD_BEGIN}\nUse django-octave.\n{MD_END}\n"


def test_the_block_is_appended_after_the_users_text_which_stays_identical() -> None:
    mine = "# Rules\n\nBe kind.\n"

    text = replace_block(mine, Block("body", "markdown"), "AGENTS.md")

    assert text.startswith(mine)
    assert text == f"{mine}\n{MD_BEGIN}\nbody\n{MD_END}\n"


def test_an_existing_file_without_a_final_newline_gets_one_before_the_block() -> None:
    text = replace_block("# Rules", Block("body", "markdown"), "AGENTS.md")

    assert text == f"# Rules\n\n{MD_BEGIN}\nbody\n{MD_END}\n"


def test_only_the_text_between_the_markers_is_replaced() -> None:
    before, after = "# Top\n\nintro\n\n", "\n\n## Bottom\n\nmine\n"
    existing = f"{before}{MD_BEGIN}\nold\nlines\n{MD_END}{after}"

    text = replace_block(existing, Block("new", "markdown"), "AGENTS.md")

    assert text == f"{before}{MD_BEGIN}\nnew\n{MD_END}{after}"


def test_replacing_a_block_twice_gives_the_same_text() -> None:
    once = replace_block("# Rules\n", Block("body", "markdown"), "AGENTS.md")

    assert replace_block(once, Block("body", "markdown"), "AGENTS.md") == once


def test_crlf_line_endings_of_the_file_are_kept() -> None:
    existing = "# Rules\r\n\r\nBe kind.\r\n"

    text = replace_block(existing, Block("line one\nline two", "markdown"), "AGENTS.md")

    assert text.startswith(existing)
    assert "\r\n" in text
    assert "\n" not in text.replace("\r\n", "")


@pytest.mark.parametrize(
    "existing",
    [
        f"{MD_BEGIN}\nonly begin\n",
        f"only end\n{MD_END}\n",
        f"{MD_END}\nswapped\n{MD_BEGIN}\n",
        f"{MD_BEGIN}\na\n{MD_END}\n{MD_BEGIN}\nb\n{MD_END}\n",
    ],
    ids=["only-begin", "only-end", "swapped", "twice"],
)
def test_unbalanced_or_repeated_markers_are_refused(existing: str) -> None:
    with pytest.raises(InstallError, match="unbalanced or repeated") as info:
        replace_block(existing, Block("x", "markdown"), "AGENTS.md")

    assert "AGENTS.md" in str(info.value)


# --- marked block: TOML ------------------------------------------------------------

TOML_BODY = '[mcp_servers.django-octave]\ncommand = "uvx"\nargs = ["django-octave-mcp"]'


def test_a_toml_block_is_valid_toml_and_keeps_the_users_settings() -> None:
    mine = 'model = "x"\n\n[profiles.fast]\nspeed = 1\n'

    text = apply_edit(mine, Block(TOML_BODY, "toml"), "config.toml")

    data = tomllib.loads(text)
    assert data["model"] == "x"
    assert data["profiles"]["fast"] == {"speed": 1}
    assert data["mcp_servers"]["django-octave"]["command"] == "uvx"
    assert text.startswith(mine)
    assert TOML_BEGIN in text and TOML_END in text


def test_a_new_toml_file_is_just_the_block() -> None:
    text = apply_edit(None, Block(TOML_BODY, "toml"), "config.toml")

    assert text == f"{TOML_BEGIN}\n{TOML_BODY}\n{TOML_END}\n"
    assert tomllib.loads(text)["mcp_servers"]["django-octave"]["args"] == [
        "django-octave-mcp"
    ]


def test_a_toml_block_is_updated_in_place_and_stays_idempotent() -> None:
    once = apply_edit("a = 1\n", Block(TOML_BODY, "toml"), "config.toml")
    changed = apply_edit(
        once, Block(TOML_BODY.replace("uvx", "uv"), "toml"), "config.toml"
    )

    assert tomllib.loads(changed)["mcp_servers"]["django-octave"]["command"] == "uv"
    assert changed.count(TOML_BEGIN) == 1
    assert (
        apply_edit(
            changed, Block(TOML_BODY.replace("uvx", "uv"), "toml"), "config.toml"
        )
        == changed
    )


def test_the_same_table_outside_our_block_is_refused_instead_of_duplicated() -> None:
    existing = '[mcp_servers.django-octave]\ncommand = "mine"\n'

    with pytest.raises(InstallError, match="outside the django-octave block") as info:
        apply_edit(existing, Block(TOML_BODY, "toml"), "config.toml")

    assert "config.toml" in str(info.value)


def test_a_toml_file_the_user_already_broke_is_refused_before_our_change() -> None:
    with pytest.raises(InstallError, match="is not valid TOML") as info:
        apply_edit("this is = = not toml", Block(TOML_BODY, "toml"), "config.toml")

    assert "fix it" in str(info.value)


def test_a_block_body_that_is_not_toml_is_refused() -> None:
    with pytest.raises(InstallError, match="would not be valid TOML"):
        apply_edit("a = 1\n", Block("[[[oops", "toml"), "config.toml")


# --- files we own ------------------------------------------------------------------


def test_a_new_owned_file_is_written_with_its_hash_line() -> None:
    text = write_whole(None, Whole("# Rule\nbody"), "rule.mdc", force=False)

    assert text.startswith("# Rule\nbody\n")
    assert text.rstrip().endswith("-->")
    assert is_untouched(text)


def test_an_owned_file_that_is_already_current_is_returned_unchanged() -> None:
    current = stamp("# Rule\n")

    assert write_whole(current, Whole("# Rule\n"), "rule.mdc", force=False) == current


def test_an_owned_file_nobody_edited_is_upgraded_without_force() -> None:
    old = stamp("# Rule v1\n")

    text = write_whole(old, Whole("# Rule v2\n"), "rule.mdc", force=False)

    assert text.startswith("# Rule v2\n")
    assert is_untouched(text)


def test_an_owned_file_the_user_edited_is_refused_without_force() -> None:
    edited = stamp("# Rule v1\n").replace("v1", "v1 (mine)")

    assert not is_untouched(edited)
    with pytest.raises(
        InstallError, match="was edited since django-octave wrote it"
    ) as info:
        write_whole(edited, Whole("# Rule v2\n"), "rule.mdc", force=False)

    assert "--force" in str(info.value)
    assert write_whole(edited, Whole("# Rule v2\n"), "rule.mdc", force=True).startswith(
        "# Rule v2"
    )


def test_a_file_we_did_not_write_is_refused_without_force() -> None:
    with pytest.raises(InstallError, match="was not written by django-octave"):
        write_whole("someone else's rule\n", Whole("# Rule\n"), "rule.mdc", force=False)

    assert write_whole(
        "someone else's rule\n", Whole("# Rule\n"), "rule.mdc", force=True
    )


def test_is_untouched_is_false_for_text_without_a_hash_line_or_with_a_wrong_one() -> (
    None
):
    assert not is_untouched("plain\n")
    assert not is_untouched("x\n\n<!-- django-octave:sha256=" + "0" * 64 + " -->\n")


# --- dispatch ----------------------------------------------------------------------


def test_apply_edit_dispatches_on_the_kind_of_edit() -> None:
    assert json.loads(apply_edit(None, KEY, "f"))["mcpServers"]
    assert MD_BEGIN in apply_edit(None, Block("x", "markdown"), "f")
    assert apply_edit(None, Whole("x"), "f").startswith("x\n")


def test_text_added_after_the_hash_line_counts_as_an_edit() -> None:
    appended = stamp("# Rule v1\n") + "my own note\n"

    assert not is_untouched(appended)
    with pytest.raises(InstallError, match="was edited since django-octave wrote it"):
        write_whole(appended, Whole("# Rule v2\n"), "rule.mdc", force=False)


def test_a_hash_like_line_quoted_inside_the_body_does_not_confuse_the_check() -> None:
    body = (
        "Docs quote a stamp:\n<!-- django-octave:sha256="
        + "a" * 64
        + " -->\nmore text\n"
    )
    written = stamp(body)

    assert is_untouched(written)
    assert not is_untouched(written + "added\n")


# --- unique entries of a TOML array of tables --------------------------------------

TOML_ENTRY = (
    '[[mcp_servers]]\nname = "django_octave"\ntransport = "stdio"\ncommand = "uvx"'
)
UNIQUE_KEY = ("mcp_servers", "name")


def test_our_entry_is_added_beside_the_users_other_array_entries() -> None:
    mine = '[[mcp_servers]]\nname = "other"\ntransport = "stdio"\ncommand = "x"\n'

    text = apply_edit(mine, Block(TOML_ENTRY, "toml", unique=UNIQUE_KEY), "config.toml")

    names = [s["name"] for s in tomllib.loads(text)["mcp_servers"]]
    assert names == ["other", "django_octave"]
    assert text.startswith(mine)


def test_a_second_entry_with_the_same_name_outside_our_block_is_refused() -> None:
    mine = '[[mcp_servers]]\nname = "django_octave"\ntransport = "stdio"\ncommand = "mine"\n'
    assert (
        len(tomllib.loads(mine + TOML_ENTRY)["mcp_servers"]) == 2
    )  # TOML itself allows this

    with pytest.raises(
        InstallError, match="already has a .*mcp_servers.* entry with name"
    ) as info:
        apply_edit(mine, Block(TOML_ENTRY, "toml", unique=UNIQUE_KEY), "config.toml")

    assert "outside the django-octave block" in str(info.value)
    assert "config.toml" in str(info.value)


def test_updating_our_own_block_does_not_count_as_a_duplicate() -> None:
    once = apply_edit(
        "a = 1\n", Block(TOML_ENTRY, "toml", unique=UNIQUE_KEY), "config.toml"
    )

    again = apply_edit(
        once,
        Block(TOML_ENTRY.replace("uvx", "uv"), "toml", unique=UNIQUE_KEY),
        "config.toml",
    )

    assert [s["command"] for s in tomllib.loads(again)["mcp_servers"]] == ["uv"]
    assert (
        apply_edit(
            again,
            Block(TOML_ENTRY.replace("uvx", "uv"), "toml", unique=UNIQUE_KEY),
            "c",
        )
        == again
    )


def test_without_the_unique_option_duplicate_entries_are_not_checked() -> None:
    mine = '[[mcp_servers]]\nname = "django_octave"\ntransport = "stdio"\ncommand = "mine"\n'

    assert apply_edit(mine, Block(TOML_ENTRY, "toml"), "config.toml")
