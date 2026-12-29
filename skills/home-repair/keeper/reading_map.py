"""
How much an agent can be sent to read, starting at the rules for agents.
"""

from __future__ import annotations

import os
import posixpath
import re
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from typing import NamedTuple

from keeper.files import is_no_text
from keeper.notes import find_paths
from keeper.paths import is_note
from keeper.settings import LOADED_WITHOUT_A_LINK
from keeper.wording import count_as, count_words

MOST_STEPS = 4  # that Claude Code follows from one import to the next
IMPORT = re.compile(r"(?:^|\s)@((?:[^\s\\]|\\ )+)")  # as Claude Code reads it: a space in a path has a backslash
BEFORE_A_BLOCK = r"(?:\s|>|[-*+]\s|\d+[.)]\s)*"  # it can be in a list or a quote
START_OF_CODE = re.compile(rf"{BEFORE_A_BLOCK}(`{{3,}}(?=[^`]*$)|~{{3,}})")
CODE_IN_A_LINE = re.compile(r"(?<!`)(`+)(?!`)(?:(?!\n\s*\n).)+?(?<!`)\1(?!`)", re.DOTALL)
README = ("readme.md", "readme.mdx")

Seen = set[tuple[int, int]]  # the number of each file on its disk, which is the same however it is reached


class Note(NamedTuple):
    path: str
    text: str


def open_new(root: Path, paths: list[str], seen: Seen) -> Note | None:
    """
    The first of these that is there, or nothing when that one was counted before. A symbolic link goes by the name of
    the file it leads to, because links in that file start from its own folder.
    """
    for path in paths:
        with suppress(OSError, ValueError):  # closed, or no name that a file could have
            place = Path(os.path.abspath(root / path))
            if root not in place.parents or not place.is_file():
                continue
            number = (place.stat().st_dev, place.stat().st_ino)
            if number in seen:
                return None
            if is_no_text(place):
                continue
            text = place.read_text(encoding="utf-8-sig", errors="replace")
            seen.add(number)
            real = place.resolve()
            return Note((real if root in real.parents else place).relative_to(root).as_posix(), text)
    return None


def without_blocks_of_code(text: str) -> str:
    """
    A block ends at a line with only its own sign, at least as long as the one it began with, or else with the text.
    """
    kept = []
    sign = ""
    for line in text.splitlines():
        start = START_OF_CODE.match(line)
        if sign:
            end = line.strip().lstrip("> \t")
            if end.startswith(sign) and not end.strip(sign[0]):
                sign = ""
        elif start:
            sign = start[1]
        else:
            kept.append(line)
    return "\n".join(kept)


def find_imports(note: Note) -> list[list[str]]:
    named = IMPORT.findall(CODE_IN_A_LINE.sub("", without_blocks_of_code(note.text)))
    folder = posixpath.dirname(note.path)
    return [[posixpath.join(folder, name.replace("\\ ", " ").split("#")[0])] for name in named]


def find_links(note: Note) -> list[list[str]]:
    """
    Each as the places where it can be: from the note's own folder, or else from the root.
    """
    named = filter(is_note, find_paths(without_blocks_of_code(note.text))) if is_note(note.path) else ()
    return [
        [posixpath.join(posixpath.dirname(note.path), name.lstrip("/")), name.lstrip("/")] for name in sorted(named)
    ]


def follow(root: Path, notes: list[Note], find: Callable[[Note], list[list[str]]], seen: Seen) -> list[Note]:
    found = (open_new(root, paths, seen) for note in notes for paths in find(note))
    return [note for note in found if note]


def follow_all_links(root: Path, notes: list[Note], seen: Seen) -> tuple[list[list[Note]], list[Note]]:
    """
    Step by step, until nothing is new. The README comes apart, and its own links aren't followed.
    """
    steps: list[list[Note]] = []
    readme: list[Note] = []
    while notes:
        found = follow(root, notes, find_links, seen)
        readme += [note for note in found if note.path.lower() in README]
        notes = [note for note in found if note not in readme]
        steps.append(notes)
    return steps, readme


def count(notes: list[Note]) -> int:
    """
    A note as its limit counts it. An import can be data too.
    """
    return sum(len(note.text.split()) if is_note(note.path) else count_words(note.text) for note in notes)


def show_reading_map(root: Path) -> int:
    root = root.resolve()
    seen: Seen = set()
    loaded = [note for name in LOADED_WITHOUT_A_LINK if (note := open_new(root, [name], seen))]
    if not loaded:
        print("There are no rules for agents here: no AGENTS.md or CLAUDE.md in the root of this project.")
        return 0
    step = loaded
    for _ in range(MOST_STEPS):
        step = follow(root, step, find_imports, seen)
        loaded = loaded + step
    (near, *further), readme = follow_all_links(root, loaded, seen)
    behind, _ = follow_all_links(root, readme, seen)

    print("From the rules for agents. This is what an agent can reach, not what it really read.\n")
    show_tables({"Loads by itself": loaded, "One link away": near, "Further away": sum(further, [])})
    if readme:
        only = sum(behind, [])
        more = f", and {count_as(len(only), 'note')} that only it leads to" if only else ""
        print(f"\nNot in it: {readme[0].path}, which is for people{more}. {count(readme + only):,} words.")
    return 0


def show_tables(groups: dict[str, list[Note]]) -> None:
    print("| How far | Notes | Words |\n| --- | --- | --- |")
    for name, notes in {**groups, "Together": sum(groups.values(), [])}.items():
        print(f"| {name} | {len(notes)} | {count(notes):,} |")
    print("\n| Note | Words | How far |\n| --- | --- | --- |")
    rows = [(count([note]), note.path, name.lower()) for name, notes in groups.items() for note in notes]
    for words, path, name in sorted(rows, key=lambda row: (-row[0], row[1])):
        print(f"| {path} | {words:,} | {name} |")
