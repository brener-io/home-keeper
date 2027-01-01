"""
The list of what each version brought that a person can say yes to.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple

from keeper.note_files.long_notes import count_long_notes


class Ability(NamedTuple):
    """
    A skill can do something more with a project, or there is a new switch. A repair isn't one: it needs no yes.
    """

    # Never changes, because what was said and answered is kept by it. For a switch it is its setting, such as
    # sweep.at_commit: that in the settings is the answer, whether setup wrote it or a "skip new"
    name: str
    sentence: str  # without its last full stop. {count} in it becomes what the look found
    skill: str  # that shows a plan or a message first, and waits for a yes
    # How often it fits the project with this folder and these settings, and 0 when it doesn't. It runs when a
    # conversation starts, so it is quick, only reads and asks no model.
    look: Callable[[Path, dict[str, Any]], int]


# Every version has a line here, also one that brings nothing to offer: that one has (). A test checks it.
NEW_IN: dict[int, tuple[Ability, ...]] = {
    17: (),
    18: (),
    19: (
        Ability(
            "split-notes",
            "a long note about several things can become a few short ones in a folder of their own. Notes here that"
            " are long enough to look at: {count}",
            "home-repair",
            count_long_notes,
        ),
    ),
}
