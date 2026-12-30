"""
The page to look things up on has every command and setting that the script has, and no others.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Iterable

import pytest
from conftest import ROOT, SCRIPT, Repo

PAGE = ROOT / "docs/guide/settings-and-commands.md"
CODE = re.compile(r"`([^`]+)`")
WORDS = re.compile(r"[a-z][a-z-]*(?: [a-z][a-z-]*)*")  # of a command, up to what the person fills in, such as FILE
OPTION = re.compile(r"--[a-z][a-z-]*")


# What the script has


def ask_for_help(repo: Repo, command: str) -> str:
    wide = {"COLUMNS": "5000"}  # so that no line is cut in two
    done = repo.run(sys.executable, str(SCRIPT), *command.split(), "--help", env=wide)
    assert done.returncode == 0, done.stderr
    return done.stdout


def find_commands(repo: Repo) -> set[str]:
    """
    Each command as somebody types it, and each again with every option that it takes. One that only works with a word
    after it, such as "handoff", isn't a command by itself.
    """
    listed = set(re.findall(rf"^  {SCRIPT.name} ({WORDS.pattern})", ask_for_help(repo, ""), re.MULTILINE))
    found, waiting = set(listed), [""]
    while waiting:
        command = waiting.pop()
        usage = ask_for_help(repo, command).partition("\n\n")[0]
        if not usage.startswith(f"usage: {SCRIPT.name} {command}".rstrip()):
            found.add(command)  # its last word is a choice, such as "done", and has no help of its own
            continue
        words = [word for some in re.findall(r"\{([^}]+)\}", usage) for word in some.split(",")]
        waiting += [f"{command} {word}".strip() for word in words]
        if command and (not words or command in listed):
            found.add(command)
        found.update(f"{command} {option}" for option in OPTION.findall(usage))
    return found


def find_settings(repo: Repo) -> dict[str, str]:
    """
    Each setting with its value at the start, as the page writes it. "limits" is one setting, because the names in it
    are those of files.
    """
    done = repo.keeper("install", ".", "--without-hooks")
    assert done.returncode == 0, done.stderr
    first = json.loads((repo.path / ".home-keeper/config.json").read_text(encoding="utf-8"))
    found = {}
    for name, value in first.items():
        if isinstance(value, dict) and value and all(part.isidentifier() for part in value):
            found.update({f"{name}.{part}": write_value(one) for part, one in value.items()})
        else:
            found[name] = write_value(value)
    return found


def write_value(value: object) -> str:
    if isinstance(value, dict):
        return ", ".join(f"`{name}` {one}" for name, one in value.items()) or "none"
    if isinstance(value, list):
        return ", ".join(f"`{one}`" for one in value) or "none"
    if isinstance(value, bool):
        return f"`{str(value).lower()}`"
    return str(value) if isinstance(value, int) else f"`{value}`" if value else "none"


# What the page has


def read_rows(page: str, chapter: str) -> list[list[str]]:
    """
    The cells of every table in a chapter, without the lines at the top of each.
    """
    _, _, after = page.partition(f"\n## {chapter}\n")
    rows = re.findall(r"^\| (`.+) \|$", re.split(r"^## ", after, flags=re.MULTILINE)[0], re.MULTILINE)
    return [row.split(" | ") for row in rows]


def read_commands(page: str) -> set[str]:
    """
    The first cell names the command. An option counts wherever it is in that row.
    """
    found = set()
    for row in read_rows(page, "Commands"):
        for code in CODE.findall(row[0]):
            named = WORDS.match(code)
            assert named, f"{code} is no command"
            found.add(named[0])
            found.update(f"{named[0]} {option}" for option in OPTION.findall(" ".join(row)))
    return found


def read_settings(page: str) -> dict[str, str]:
    return {CODE.findall(row[0])[0]: row[-1] for row in read_rows(page, "Settings")}


def compare_names(kind: str, on_page: Iterable[str], in_script: Iterable[str]) -> list[str]:
    here, there = set(on_page), set(in_script)
    return [
        *(f"{PAGE.name} lacks a line for the {kind} `{name}`" for name in sorted(there - here)),
        *(f"{PAGE.name} has the {kind} `{name}`, which the script doesn't have" for name in sorted(here - there)),
    ]


def compare_values(on_page: dict[str, str], in_script: dict[str, str]) -> list[str]:
    return [
        f"{PAGE.name} says that `{name}` starts as {on_page[name]}, and in the script that is {value}"
        for name, value in in_script.items()
        if name in on_page and on_page[name] != value
    ]


def read_page() -> str:
    return PAGE.read_text(encoding="utf-8")


def test_the_page_has_every_command_and_no_others(bare_repo: Repo) -> None:
    wrong = compare_names("command", read_commands(read_page()), find_commands(bare_repo))
    assert not wrong, "\n".join(wrong)


def test_the_page_has_every_setting_and_no_others_each_with_its_value_at_the_start(bare_repo: Repo) -> None:
    on_page, in_script = read_settings(read_page()), find_settings(bare_repo)
    wrong = compare_names("setting", on_page, in_script) + compare_values(on_page, in_script)
    assert not wrong, "\n".join(wrong)


# The comparison itself, because one that sees nothing would never fail


SMALL_PAGE = """
## Commands

| Type this | What it does |
| --- | --- |
| `list` | Shows every note |
| `undo [NUMBER...]` | Puts one back, with `--to PATH` in another place |

## Settings

| Setting | What it does | At the start |
| --- | --- | --- |
| `mode` | `off` or `warn` | `warn` |
| `sweep.words` | Most words | 8000 |

## Where to go next

| `later` | This is no command |
"""


def test_a_page_with_all_of_it_is_fine() -> None:
    assert compare_names("command", read_commands(SMALL_PAGE), {"list", "undo", "undo --to"}) == []
    assert compare_names("setting", read_settings(SMALL_PAGE), {"mode", "sweep.words"}) == []
    assert compare_values(read_settings(SMALL_PAGE), {"mode": "`warn`", "sweep.words": "8000"}) == []


@pytest.mark.parametrize(
    ("in_script", "said"),
    [
        ({"list", "undo", "undo --to", "uninstall"}, "lacks a line for the command `uninstall`"),
        ({"list", "undo", "undo --to", "undo --all"}, "lacks a line for the command `undo --all`"),
        ({"undo", "undo --to"}, "has the command `list`, which the script doesn't have"),
        ({"list", "undo"}, "has the command `undo --to`, which the script doesn't have"),
    ],
)
def test_a_command_that_is_only_in_one_of_them_is_named(in_script: set[str], said: str) -> None:
    assert compare_names("command", read_commands(SMALL_PAGE), in_script) == [f"settings-and-commands.md {said}"]


def test_another_value_at_the_start_is_named() -> None:
    assert compare_values(read_settings(SMALL_PAGE), {"mode": "`warn`", "sweep.words": "9000"}) == [
        "settings-and-commands.md says that `sweep.words` starts as 8000, and in the script that is 9000"
    ]


def test_what_the_script_has_is_really_found(bare_repo: Repo) -> None:
    commands = find_commands(bare_repo)
    assert commands >= {"check", "check --staged", "fine file", "hooks codex", "review done", "try-out remove --apply"}
    assert "handoff" not in commands  # it does nothing without a word after it
    settings = find_settings(bare_repo)
    assert settings["rules.names"] == "`false`"
    assert settings["limits"].startswith("`AGENTS.md` 800")
