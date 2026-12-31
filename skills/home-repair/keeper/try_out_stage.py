"""
Works out which stage a try-out is at, for every command that asks.
"""

from __future__ import annotations

from enum import Enum, auto
from pathlib import Path
from typing import NamedTuple

from keeper.errors import SetupError
from keeper.try_out_kept import find_where_it_is, is_part_of, is_remembered, is_their_own, read_starting_commit
from keeper.try_out_newest import find_last_merge, is_merging
from keeper.try_out_numbers import read_numbers
from keeper.try_out_place import TryOut, find_gone_branches
from keeper.try_out_record import is_up_to_date


class Stage(Enum):
    """
    In the order in which they are looked for. The first that fits is the one.
    """

    STOPPED = auto()  # while it was being made
    PART_GONE = auto()  # its branch, or its starting point
    IN_PROJECT = auto()
    CANNOT_TELL = auto()  # its settings can't be read
    IN_PROJECT_NOT_FINISHED = auto()  # no settings there remember where it began, and the way back needs that
    WAITS_FOR_CHOICE = auto()  # bringing in the person's newest work is half done
    MADE = auto()  # the person can choose
    PARTS_TAKEN_OUT = auto()  # and not made ready since
    MADE_READY = auto()  # more than this only shows from a branch of the person's own
    NEWER_WORK = auto()  # in the person's branch
    CORRECTED = auto()  # after it was made ready, and the settings don't have that yet
    READY = auto()


class FoundStage(NamedTuple):
    stage: Stage
    place: str = ""  # the branch that has all of it, by its name
    can_leave_out: bool = False  # whether a number of the clean-up can still be taken out
    why: str = ""  # it can't tell

    @property
    def lacks_way_back(self) -> bool:
        """
        All of it is in a branch, and no settings there remember where it began.
        """
        return bool(self.place) and self.stage is not Stage.IN_PROJECT


def find_stage(root: Path, one: TryOut, mine: str) -> FoundStage:
    """
    From Git each time, so that a later session and another command hear the same. The last one is the branch that the
    person is on, as a whole name. It can be empty, or one of the try-out itself.
    """
    if not one.setup:
        return FoundStage(Stage.STOPPED)
    if find_gone_branches(root, one):
        return FoundStage(Stage.PART_GONE)
    place = find_where_it_is(root, one)
    if place and is_remembered(root, one):
        return FoundStage(Stage.IN_PROJECT, place)
    try:
        is_made_ready = bool(read_starting_commit(root, one))
    except SetupError as problem:
        return FoundStage(Stage.CANNOT_TELL, place, why=str(problem))
    if place:
        return FoundStage(Stage.IN_PROJECT_NOT_FINISHED, place)
    if is_merging(one):
        return FoundStage(Stage.WAITS_FOR_CHOICE)
    stage = find_stage_once_ready(root, one, mine) if is_made_ready else find_stage_before(root, one)
    return FoundStage(stage, can_leave_out=not find_last_merge(root, one))


def find_stage_before(root: Path, one: TryOut) -> Stage:
    return Stage.PARTS_TAKEN_OUT if read_numbers(root, one).out else Stage.MADE


def find_stage_once_ready(root: Path, one: TryOut, mine: str) -> Stage:
    if not is_their_own(one, mine):
        return Stage.MADE_READY
    if not is_part_of(root, mine, one.branch_ref):
        return Stage.NEWER_WORK
    return Stage.READY if is_up_to_date(root, one) else Stage.CORRECTED
