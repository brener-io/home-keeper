"""
How many numbers of its plan a try-out has done, and which are still open.
"""

from __future__ import annotations

from collections.abc import Collection
from pathlib import Path
from typing import NamedTuple

from keeper.errors import SetupError
from keeper.note_files.clean_up_plan import Do, read_json, read_numbered_notes
from keeper.try_out_place import TryOut
from keeper.try_outs.numbers import read_numbers
from keeper.try_outs.splits import OpenSplit, find_open_splits
from keeper.wording import join_words, put_in_one_line, start_sentence


class Progress(NamedTuple):
    notes: tuple[str, ...] = ()  # of each number of the plan, from 1 on
    done: tuple[int, ...] = ()
    left_out: tuple[int, ...] = ()  # on purpose. A commit of the try-out says so
    why: str = ""  # nobody can tell, because of its plan
    begun: tuple[OpenSplit, ...] = ()  # each split that is half done

    @property
    def planned(self) -> int:
        return len(self.notes)

    @property
    def open(self) -> list[int]:
        return [number for number in range(1, self.planned + 1) if number not in {*self.done, *self.left_out}]

    @property
    def said(self) -> str:
        """
        For the person, as whole sentences. Empty when nothing is open.
        """
        if self.why:
            return f"{start_sentence(self.why)}, so nobody can tell if all of it is done."
        if not self.open:
            return ""
        done, left_out = ([one for one in some if one <= self.planned] for some in (self.done, self.left_out))
        out = f" Left out: {name_numbers(left_out)}." if left_out else ""
        return (
            f"Numbers of the plan that are done: {len(done)} of {self.planned}.{out} "
            f"Still open: {name_numbers(self.open)}.{self.say_what_is_missing(self.open)}"
        )

    def say_what_is_missing(self, numbers: Collection[int]) -> str:
        """
        To go on after a sentence about these numbers.
        """
        said = ""
        for number, missing, as_it_was, written_over in self.begun:
            if number in numbers and missing:
                said += f" Number {number} has no {join_words(missing)} yet."
            if number in numbers and as_it_was:
                so = "is as it was" if len(as_it_was) == 1 else "are as they were"
                said += f" Number {number} isn't done while {join_words(as_it_was)} {so}."
            if number in numbers:
                for path, other in written_over:
                    said += f" Number {number} took the place of {path} before number {other} was done."
        return said


def find_progress(root: Path, one: TryOut) -> Progress:
    """
    Also when a branch of the person has all of it already, for as long as its own branch and its folder are there.
    """
    numbers, begun = read_numbers(root, one), tuple(find_open_splits(root, one))
    half = {split.number for split in begun}
    done, left_out = tuple(number for number in numbers.kept if number not in half), tuple(numbers.out)
    if not one.plan.is_file():
        return Progress((), done, left_out, "there is no plan to compare it with")
    try:
        return Progress(tuple(read_numbered_notes(one.plan)), done, left_out, begun=begun)
    except SetupError as problem:
        return Progress((), done, left_out, put_in_one_line(f"{problem}"))


def find_planned_places(one: TryOut, numbers: Collection[int]) -> set[str]:
    """
    Where these numbers of the plan would put a note. Empty when the plan can't be read, which is said elsewhere.
    """
    try:
        read_numbered_notes(one.plan)
        said = read_json(one.plan)
    except SetupError:
        return set()
    steps = said["notes"] if isinstance(said, dict) else []
    numbered = enumerate((step for step in steps if step["do"] != Do.LEAVE.value), 1)
    going = [step for number, step in numbered if number in numbers]
    places = [step.get("note") if step["do"] == Do.ADD.value else step.get("to") for step in going]
    return {
        place for some in places for place in (some if isinstance(some, list) else [some]) if isinstance(place, str)
    }


def name_numbers(numbers: list[int]) -> str:
    return join_words([f"{number}" for number in numbers])
