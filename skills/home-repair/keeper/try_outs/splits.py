"""
Which notes a try-out split, and into which: as its plan says, as far as its commits did it.
"""

from __future__ import annotations

from pathlib import Path

from keeper.errors import SetupError
from keeper.note_files.clean_up_plan import read_agreed_splits
from keeper.try_out_place import TryOut
from keeper.try_outs.numbers import read_numbers


def find_splits(root: Path, one: TryOut) -> dict[str, list[str]]:
    """
    Not one that is still open, or that was left out. Without a plan that can be read there is none, and then only Git
    can say what happened to a note.
    """
    if not one.plan.is_file():
        return {}
    try:
        agreed = read_agreed_splits(one.plan)
    except SetupError:
        return {}
    done = read_numbers(root, one).kept if agreed else {}
    return {note: to for number, (note, to) in agreed.items() if number in done}
