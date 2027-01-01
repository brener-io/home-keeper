"""
The page to look things up on has every command and setting that the script has, and no others.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import pytest
from conftest import ROOT, SCRIPT, Repo

PAGE = ROOT / "docs/guide/settings-and-commands.md"
CODE = re.compile(r"`([^`]+)`")
WORDS = re.compile(r"[a-z][a-z-]*(?: [a-z][a-z-]*)*")  # of a command, up to what the person fills in, such as FILE
OPTION = re.compile(r"--[a-z][a-z-]*")


# What the script has


def ask_for_help(repo: Repo, command: str, script: Path = SCRIPT) -> str:
    wide = {"COLUMNS": "5000"}  # so that no line is cut in two
    done = repo.run(sys.executable, str(script), *command.split(), "--help", env=wide)
    assert done.returncode == 0, done.stderr
    return done.stdout


def find_commands(repo: Repo, script: Path = SCRIPT) -> set[str]:
    """
    Each command as somebody types it, and each again with every option that it takes, from what the script accepts. The
    text of its help is only asked two things: whether a command like "try-out" also works without a word after it, and
    which first words a command takes that accepts any word, such as "fine file".
    """
    in_help = set(re.findall(rf"^  {SCRIPT.name} ({WORDS.pattern})", ask_for_help(repo, "", script), re.MULTILINE))
    found: set[str] = set()
    waiting = [""]
    while waiting:
        command = waiting.pop()
        usage = ask_for_help(repo, command, script).partition("\n\n")[0]
        if not usage.startswith(f"usage: {SCRIPT.name} {command}".rstrip()):
            found.add(command)  # its last word is a choice, such as "done", and has no help of its own
            continue
        words = [word for some in re.findall(r"\{([^}]+)\}", usage) for word in some.split(",")]
        waiting += [f"{command} {word}".strip() for word in words]
        if command and (not words or command in in_help):
            found.add(command)
        if not words and usage.endswith(" ...]"):
            found.update(name for name in in_help if name.startswith(f"{command} "))
        found.update(f"{command} {option}" for option in OPTION.findall(usage))
    return found


def read_first_settings(repo: Repo) -> dict[str, Any]:
    done = repo.keeper("install", ".", "--without-hooks")
    assert done.returncode == 0, done.stderr
    return json.loads((repo.path / ".home-keeper/config.json").read_text(encoding="utf-8"))


def find_settings(repo: Repo) -> dict[str, str]:
    """
    Each setting with its value at the start, as the page writes it. "limits" is one setting, because the names in it
    are those of files.
    """
    found = {}
    for name, value in read_first_settings(repo).items():
        if isinstance(value, dict) and value and name != "limits":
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
    if isinstance(value, int):
        return str(value)
    return f"`{value}`" if value else "none"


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


def test_a_command_that_only_the_help_still_names_does_not_count(bare_repo: Repo, tmp_path: Path) -> None:
    older = shutil.copytree(SCRIPT.parent, tmp_path / "older")
    help_text = older / "keeper/commands.py"
    line = f"  {SCRIPT.name} list "
    text = help_text.read_text(encoding="utf-8")
    help_text.write_text(text.replace(line, f"  {SCRIPT.name} ghost   walks about\n{line}"), encoding="utf-8")
    assert f"{SCRIPT.name} ghost" in ask_for_help(bare_repo, "", older / SCRIPT.name)
    assert "ghost" not in find_commands(bare_repo, older / SCRIPT.name)


def test_the_page_has_every_setting_and_no_others_each_with_its_value_at_the_start(bare_repo: Repo) -> None:
    on_page, in_script = read_settings(read_page()), find_settings(bare_repo)
    wrong = compare_names("setting", on_page, in_script) + compare_values(on_page, in_script)
    assert not wrong, "\n".join(wrong)


@pytest.mark.parametrize(
    ("page", "words", "group", "setting"),
    [
        ("how-it-works.md", "So they may have {} words.", "limits", "AGENTS.md"),
        ("how-it-works.md", "So they may have {} words.", "limits", "CLAUDE.md"),
        ("how-it-works.md", "`STATUS.md`, which says where the work stands, may have {}.", "limits", "STATUS.md"),
        ("first-look.md", "| `AGENTS.md` or `CLAUDE.md`, over {} words |", "limits", "AGENTS.md"),
        ("first-look.md", "| `AGENTS.md` or `CLAUDE.md`, over {} words |", "limits", "CLAUDE.md"),
        ("first-look.md", "| `STATUS.md` or a to-do list, over {} words |", "limits", "STATUS.md"),
        ("what-it-costs.md", "Mostly 3 to 10 seconds, and {} at most", "sweep", "commit_seconds"),
        ("new-conversation.md", "**A used one** goes after {} days,", "handoff", "old_after_days"),
        ("new-conversation.md", "After {} days your helper asks you,", "handoff", "old_after_days"),
        ("new-conversation.md", "Without an answer it goes after {} days,", "handoff", "delete_after_days"),
    ],
)
def test_a_number_that_another_page_repeats_is_the_one_in_the_script(
    bare_repo: Repo, page: str, words: str, group: str, setting: str
) -> None:
    text = " ".join((PAGE.parent / page).read_text(encoding="utf-8").split())
    assert words.format(read_first_settings(bare_repo)[group][setting]) in text


def test_the_first_look_names_each_note_that_may_stay_in_the_main_folder(bare_repo: Repo) -> None:
    text = (PAGE.parent / "first-look.md").read_text(encoding="utf-8")
    _, _, may_stay = text.partition("These may stay, never split: ")
    named, _, _ = may_stay.partition(", and files")
    assert sorted(CODE.findall(named)) == sorted(read_first_settings(bare_repo)["root_allow"])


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
