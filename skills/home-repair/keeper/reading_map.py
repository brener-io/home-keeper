"""
How much an agent can be sent to read, starting at the rules for agents.
"""

from __future__ import annotations

import os
import posixpath
import re
import unicodedata
from collections.abc import Callable
from contextlib import suppress
from functools import partial
from pathlib import Path
from typing import NamedTuple, Optional

from keeper.files import is_no_text
from keeper.notes import find_paths
from keeper.paths import is_note
from keeper.settings import LOADED_WITHOUT_A_LINK
from keeper.wording import count_as, count_note, count_words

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


# Opens the first of these paths that is there, or nothing when that one was opened before. On disk, or in a commit.
Opener = Callable[[list[str]], Optional[Note]]


class ReadingMap(NamedTuple):
    loaded: list[Note]
    near: list[Note]
    further: list[Note]
    readme: list[Note]  # for people, so it isn't in what an agent is sent to
    behind: list[Note]  # what only the README leads to

    @property
    def together(self) -> list[Note]:
        return self.loaded + self.near + self.further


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


def follow(opener: Opener, notes: list[Note], find: Callable[[Note], list[list[str]]]) -> list[Note]:
    """
    An accent can be written in two ways that look the same, and Git mostly has the short one.
    """
    named = (paths for note in notes for paths in find(note))
    found = (opener([*paths, *(unicodedata.normalize("NFC", path) for path in paths)]) for paths in named)
    return [note for note in found if note]


def follow_all_links(opener: Opener, notes: list[Note]) -> tuple[list[list[Note]], list[Note]]:
    """
    Step by step, until nothing is new. The README comes apart, and its own links aren't followed.
    """
    steps: list[list[Note]] = []
    readme: list[Note] = []
    while notes:
        found = follow(opener, notes, find_links)
        readme += [note for note in found if note.path.lower() in README]
        notes = [note for note in found if note not in readme]
        steps.append(notes)
    return steps, readme


def count(notes: list[Note]) -> int:
    """
    A note as its limit counts it. An import can be data too.
    """
    return sum(count_note(note.text) if is_note(note.path) else count_words(note.text) for note in notes)


def make_reading_map(opener: Opener) -> ReadingMap:
    """
    Empty when there are no rules for agents.
    """
    loaded = [note for name in LOADED_WITHOUT_A_LINK if (note := opener([name]))]
    step = loaded
    for _ in range(MOST_STEPS):
        step = follow(opener, step, find_imports)
        loaded = loaded + step
    steps, readme = follow_all_links(opener, loaded)
    behind, _ = follow_all_links(opener, readme)
    return ReadingMap(loaded, sum(steps[:1], []), sum(steps[1:], []), readme, sum(behind, []))


def show_reading_map(root: Path) -> int:
    seen: Seen = set()
    found = make_reading_map(partial(open_new, root.resolve(), seen=seen))
    if not found.loaded:
        print("There are no rules for agents here: no AGENTS.md or CLAUDE.md in the root of this project.")
        return 0
    print("From the rules for agents. This is what an agent can reach, not what it really read.\n")
    show_tables({"Loads by itself": found.loaded, "One link away": found.near, "Further away": found.further})
    if found.readme:
        more = f", and {count_as(len(found.behind), 'note')} that only it leads to" if found.behind else ""
        words = count(found.readme + found.behind)
        print(f"\nNot in it: {found.readme[0].path}, which is for people{more}. {words:,} words.")
    return 0


def show_tables(groups: dict[str, list[Note]]) -> None:
    print("| How far | Notes | Words |\n| --- | --- | --- |")
    for name, notes in {**groups, "Together": sum(groups.values(), [])}.items():
        print(f"| {name} | {len(notes)} | {count(notes):,} |")
    print("\n| Note | Words | How far |\n| --- | --- | --- |")
    rows = [(count([note]), note.path, name.lower()) for name, notes in groups.items() for note in notes]
    for words, path, name in sorted(rows, key=lambda row: (-row[0], row[1])):
        print(f"| {path} | {words:,} | {name} |")
