"""
Which notes a try-out split, and into which: as its plan says, as far as its commits did it.
"""

from __future__ import annotations

import unicodedata
from pathlib import Path

from keeper.errors import SetupError
from keeper.git import git, split_names
from keeper.note_files.clean_up_plan import read_agreed_splits
from keeper.try_out_place import TryOut
from keeper.try_outs.numbers import read_numbers


def find_splits(root: Path, one: TryOut) -> dict[str, list[str]]:
    return dict(find_numbered_splits(root, one).values())


def find_missing_notes(root: Path, one: TryOut) -> dict[int, list[str]]:
    """
    The new notes that a split still has to make, by its number. A plan can write an accent in another way than Git.
    """
    splits = find_numbered_splits(root, one)
    if not splits:
        return {}
    listed = git(root, "ls-tree", "-r", "-z", "--name-only", "--full-tree", one.branch_ref)
    there = {unicodedata.normalize("NFC", path) for path in split_names(listed)}
    missing = {
        number: [path for path in to if unicodedata.normalize("NFC", path) not in there]
        for number, (_, to) in splits.items()
    }
    return {number: paths for number, paths in missing.items() if paths}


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
