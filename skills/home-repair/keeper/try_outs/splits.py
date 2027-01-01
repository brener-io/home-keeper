"""
Which notes a try-out split, and into which: as its plan says, as far as its commits did it.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

from keeper.errors import SetupError
from keeper.git import git, split_names
from keeper.note_files.clean_up_plan import read_agreed_splits, read_numbered_notes, read_planned_places
from keeper.try_out_place import TryOut
from keeper.try_outs.numbers import Commit, read_numbers


class OpenSplit(NamedTuple):
    number: int
    missing: list[str]  # new notes that aren't there
    as_it_was: list[str]  # what the split didn't touch yet: a new note in the place of another one, and the old note
    is_still_there: str  # the old note with another text, and empty when it isn't there
    written_over: list[tuple[str, int]]  # another old note, and its number, which isn't done

    @property
    def is_open(self) -> bool:
        return bool(self.missing or self.as_it_was or self.is_still_there or self.written_over)


def find_splits(root: Path, one: TryOut) -> dict[str, list[str]]:
    return dict(find_numbered_splits(root, one).values())


def find_open_splits(root: Path, one: TryOut, without: Sequence[int] = ()) -> list[OpenSplit]:
    """
    Those with a commit that still have something to do, or will have once some numbers are left out. A path that was
    there before says nothing by itself: its text has to be another one. The setup can have changed it too, and that was
    no split.
    """
    splits = {number: split for number, split in find_numbered_splits(root, one).items() if number not in without}
    if not splits:
        return []
    done = read_numbers(root, one).kept
    numbered = {spell(note): number for number, note in enumerate(read_numbered_notes(one.plan), 1)}
    now, *before = (read_ids(root, commit) for commit in (one.branch_ref, one.starting_ref, one.setup))
    found = {}
    for number, (note, to) in splits.items():
        names = {path: spell(path) for path in (*to, note)}
        missing = [path for path in to if names[path] not in now]
        as_it_was = [
            path for path, name in names.items() if name in now and any(now[name] == ids.get(name) for ids in before)
        ]
        places = {*map(spell, read_planned_places(one.plan, {*numbered.values()}))}  # of other notes, or of itself
        is_old = names[note] in now and note not in as_it_was and names[note] not in places
        is_still_there = note if is_old and not took_out(done[number], names[note]) else ""
        found[number] = OpenSplit(number, missing, as_it_was, is_still_there, [])
    return find_waiting(
        found, splits, {name: number for name, number in numbered.items() if number not in done or number in without}
    )


def find_waiting(
    found: dict[int, OpenSplit], splits: dict[int, tuple[str, list[str]]], not_begun: dict[str, int]
) -> list[OpenSplit]:
    """
    A split also waits for the number of an old note whose place it took, and that one can wait for another.
    """
    while True:
        begun = {spell(splits[number][0]): number for number, split in found.items() if split.is_open}
        waiting = {**not_begun, **begun}
        longer = {
            number: split._replace(
                written_over=[
                    (path, waiting[spell(path)])
                    for path in splits[number][1]
                    if waiting.get(spell(path), number) != number and path not in (*split.missing, *split.as_it_was)
                ]
            )
            for number, split in found.items()
        }
        if longer == found:
            return [split for split in found.values() if split.is_open]
        found = longer


def took_out(commits: list[Commit], name: str) -> bool:
    """
    A note that the split took out can be there again, because the person wants their own one from their newest work.
    """
    return any(spell(path) == name and not edit.after for commit in commits for path, edit in commit.edits.items())


def spell(path: str) -> str:
    """
    A plan can write an accent in another way than Git, so here there is one way.
    """
    return unicodedata.normalize("NFC", path)


def read_ids(root: Path, commit: str) -> dict[str, str]:
    """
    Git's id of each file, by its path.
    """
    entries = (entry.split("\t", 1) for entry in split_names(git(root, "ls-tree", "-r", "-z", "--full-tree", commit)))
    return {spell(path): about.split()[2] for about, path in entries}


def find_numbered_splits(root: Path, one: TryOut) -> dict[int, tuple[str, list[str]]]:
    """
    Not one without a commit, or that was left out. Without a plan that can be read there is none, and then only Git
    can say what happened to a note.
    """
    if not one.plan.is_file():
        return {}
    try:
        agreed = read_agreed_splits(one.plan)
    except SetupError:
        return {}
    begun = read_numbers(root, one).kept if agreed else {}
    return {number: split for number, split in agreed.items() if number in begun}
