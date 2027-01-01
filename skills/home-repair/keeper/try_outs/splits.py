"""
Which notes a try-out split, and into which: as its plan says, as far as its commits did it.
"""

from __future__ import annotations

import unicodedata
from pathlib import Path
from typing import NamedTuple

from keeper.errors import SetupError
from keeper.git import git, split_names
from keeper.note_files.clean_up_plan import read_agreed_splits, read_numbered_notes
from keeper.try_out_place import TryOut
from keeper.try_outs.numbers import read_numbers


class OpenSplit(NamedTuple):
    number: int
    missing: list[str]  # new notes that aren't there
    as_it_was: list[str]  # what the split didn't touch yet: a new note in the place of another one, and the old note
    written_over: list[tuple[str, int]]  # another old note, and its number, which isn't done


def find_splits(root: Path, one: TryOut) -> dict[str, list[str]]:
    return dict(find_numbered_splits(root, one).values())


def find_open_splits(root: Path, one: TryOut) -> list[OpenSplit]:
    """
    Those with a commit that still have something to do. A path that was there before says nothing by itself: its text
    has to be another one. The setup can have changed it too, and that was no split.
    """
    splits = find_numbered_splits(root, one)
    if not splits:
        return []
    done = read_numbers(root, one).kept
    waiting = {
        unicodedata.normalize("NFC", note): number
        for number, note in enumerate(read_numbered_notes(one.plan), 1)
        if number not in done
    }
    now, *before = (read_ids(root, commit) for commit in (one.branch_ref, one.starting_ref, one.setup))
    found = []
    for number, (note, to) in splits.items():
        names = {path: unicodedata.normalize("NFC", path) for path in (*to, note)}
        missing = [path for path in to if names[path] not in now]
        as_it_was = [
            path for path, name in names.items() if name in now and any(now[name] == ids.get(name) for ids in before)
        ]
        written_over = [
            (path, waiting[names[path]]) for path in to if names[path] in waiting and path not in (*missing, *as_it_was)
        ]
        found.append(OpenSplit(number, missing, as_it_was, written_over))
    return [split for split in found if split.missing or split.as_it_was or split.written_over]


def read_ids(root: Path, commit: str) -> dict[str, str]:
    """
    Git's id of each file, by its path. A plan can write an accent in another way than Git, so here there is one way.
    """
    entries = (entry.split("\t", 1) for entry in split_names(git(root, "ls-tree", "-r", "-z", "--full-tree", commit)))
    return {unicodedata.normalize("NFC", path): about.split()[2] for about, path in entries}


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
