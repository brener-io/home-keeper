"""
How many numbers of its plan a try-out has done, and which are still open.
"""

from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from keeper.errors import SetupError
from keeper.note_files.clean_up_plan import read_numbered_notes
from keeper.try_out_place import TryOut
from keeper.try_outs.numbers import read_numbers
from keeper.wording import join_words, put_in_one_line, start_sentence


class Progress(NamedTuple):
    notes: tuple[str, ...] = ()  # of each number of the plan, from 1 on
    done: tuple[int, ...] = ()
    left_out: tuple[int, ...] = ()  # on purpose. A commit of the try-out says so
    why: str = ""  # nobody can tell, because of its plan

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
            f"Still open: {name_numbers(self.open)}."
        )


def find_progress(root: Path, one: TryOut) -> Progress:
    """
    Also when a branch of the person has all of it already, for as long as its own branch and its folder are there.
    """
    numbers = read_numbers(root, one)
    done, left_out = tuple(numbers.kept), tuple(numbers.out)
    if not one.plan.is_file():
        return Progress((), done, left_out, "there is no plan to compare it with")
    try:
        return Progress(tuple(read_numbered_notes(one.plan)), done, left_out)
    except SetupError as problem:
        return Progress((), done, left_out, put_in_one_line(f"{problem}"))


def name_numbers(numbers: list[int]) -> str:
    return join_words([f"{number}" for number in numbers])
