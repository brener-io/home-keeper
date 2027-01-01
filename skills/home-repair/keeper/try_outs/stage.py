"""
Works out which stage a try-out is at, for every command that asks.
"""

from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import NamedTuple

from keeper.errors import SetupError
from keeper.git import find_same_on_server, git
from keeper.try_out_place import TryOut, find_gone_branches, find_their_folder
from keeper.try_outs.kept import (
    find_first_places,
    find_own_branch,
    find_where_a_part_is,
    find_where_it_is,
    is_joined,
    is_part_of,
    is_remembered,
    is_their_own,
    name_branch,
    read_starting_commit,
)
from keeper.try_outs.lost_branch import find_last_commit, say_what_is_lost
from keeper.try_outs.newest import find_last_merge, is_merging
from keeper.try_outs.progress import Progress, find_progress
from keeper.try_outs.record import is_up_to_date


class Stage(Enum):
    """
    In the order in which they are looked for. The first that fits is the one. Each has its name for people, and
    for the pages of home-setup.
    """

    STOPPED = "stopped while it was being made"
    PART_GONE = "a part of it is gone"  # its branch, or its starting point
    IN_PROJECT = "in your project"
    CANNOT_TELL = "can't tell"  # its settings can't be read
    IN_PROJECT_NOT_FINISHED = "in your project, not finished"  # no settings there know its beginning, for the way back
    WAITS_FOR_CHOICE = "waits for your choice"  # bringing in the person's newest work is half done
    NOT_ALL_DONE = "not all of it is done"  # numbers of its plan are open
    PLAN_UNKNOWN = "made, but maybe not all of it"  # it has no plan, or one that can't be read
    MADE = "made, and you can choose"
    PARTS_TAKEN_OUT = "parts taken out, not ready yet"
    MADE_READY = "made ready"  # more than this only shows from a branch of the person's own
    NEWER_ON_SERVER = "the Git server has newer work"  # than the person's own branch, as far as the last fetch shows
    NEWER_WORK = "your branch has newer work"
    CORRECTED = "the latest corrections aren't written down"  # it was made ready before those
    READY = "ready"


class FoundStage(NamedTuple):
    stage: Stage
    mine: str  # the branch that the person is on, as a whole name. It can be empty, or one of the try-out itself
    place: str = ""  # the branch that has all of it, by its name
    part_in: str = ""  # when none has: a branch that has work of it, by its name
    is_joined: bool = False  # it went into one of those, which isn't just a second branch with the same work
    is_unfinished: bool = False  # one of those has it, and no settings there remember where it began
    can_leave_out: bool = False  # whether a number of the clean-up can still be taken out
    why: str = ""  # it can't tell, or can't be finished without its branch
    last: str = ""  # where that branch ended, when it can come back to finish it
    progress: Progress = Progress()  # with nothing in it when a part of the try-out is gone
    newer_place: str = ""  # the branch on the Git server that has work that theirs doesn't, by its name

    @property
    def is_whole(self) -> bool:
        """
        Its setup is in, and both of its branches are there.
        """
        return self.stage not in (Stage.STOPPED, Stage.PART_GONE)

    @property
    def is_first_choice(self) -> bool:
        """
        The person didn't choose yet what to keep of it.
        """
        return self.stage in (Stage.NOT_ALL_DONE, Stage.PLAN_UNKNOWN, Stage.MADE)

    @property
    def can_leave_out_what_is_open(self) -> bool:
        """
        That is always so for a number without a commit. A split that is half done has one.
        """
        return self.can_leave_out or not self.progress.begun

    @property
    def where(self) -> str:
        """
        For the person, as the start of a sentence. Empty when no branch has any of it.
        """
        if not self.place and not self.part_in:
            return ""
        now = f"all of it is in {self.place}" if self.place else f"work of the try-out is in {self.part_in} already"
        return f"{now}, but going back isn't ready yet" if self.is_unfinished else now

    @property
    def newer_work(self) -> str:
        """
        For the person, as a sentence. Empty when the Git server has nothing new, as far as the last fetch shows.
        """
        return (
            f"{self.newer_place} has work that {name_branch(self.mine)} doesn't have yet." if self.newer_place else ""
        )


def find_stage(root: Path, one: TryOut) -> FoundStage:
    """
    From Git each time, so that a later session and another command hear the same.
    """
    mine = find_own_branch(find_their_folder(root, one))
    if not one.setup:
        return FoundStage(Stage.STOPPED, mine)
    if gone := find_gone_branches(root, one):
        found = FoundStage(Stage.PART_GONE, mine)
        return describe_what_is_in(root, one, found) if gone == [one.branch] else found
    place = find_where_it_is(root, one)
    part_in = "" if place else find_where_a_part_is(root, one)
    is_unfinished = bool(place or part_in) and not is_remembered(root, one)
    found = FoundStage(
        Stage.IN_PROJECT,
        mine,
        place,
        part_in,
        is_joined=bool(place) or is_joined(root, one, part_in),
        is_unfinished=is_unfinished,
        progress=find_progress(root, one),
    )
    if place and not is_unfinished:
        return found
    try:
        is_made_ready = bool(read_starting_commit(root, one))
    except SetupError as problem:
        return found._replace(stage=Stage.CANNOT_TELL, why=str(problem))
    if place:
        return found._replace(stage=Stage.IN_PROJECT_NOT_FINISHED)
    if is_merging(one):
        return found._replace(stage=Stage.WAITS_FOR_CHOICE)
    newer_place = find_newer_on_server(root, one, mine)
    # What is in a branch already has to be finished first, for the way back. The rest can come after that.
    if found.progress.open and not (found.is_joined and is_made_ready):
        stage = Stage.NOT_ALL_DONE
    elif not is_made_ready:
        stage = find_stage_before(found.progress)
    else:
        stage = Stage.NEWER_ON_SERVER if newer_place else find_stage_once_ready(root, one, mine)
    can_leave_out = not part_in and not find_last_merge(root, one)
    return found._replace(stage=stage, can_leave_out=can_leave_out, newer_place=newer_place)


def describe_what_is_in(root: Path, one: TryOut, found: FoundStage) -> FoundStage:
    """
    Once only its branch is gone. Then a branch of the person can still have its work, as after any clean-up in Git.
    """
    part_in = find_where_a_part_is(root, one)
    if not part_in:
        return found
    last = find_last_commit(root, one)
    place = next((ref for ref in find_first_places(root, one) if last and is_part_of(root, last, ref)), "")
    found = found._replace(place=name_branch(place), part_in="" if place else part_in, is_joined=True)
    if is_remembered(root, one):
        return found
    return found._replace(is_unfinished=True, last=last, why=say_what_is_lost(one, last))


def find_newer_on_server(root: Path, one: TryOut, mine: str) -> str:
    """
    What is in the try-out already doesn't count, because it comes into the person's branch together with that. Nor does
    a commit that was made here on their branch: they rewrote that, and Git remembers it for a while on this computer.
    """
    place = find_same_on_server(root, mine) if is_their_own(one, mine) else ""
    if not place:
        return ""
    made_here = ("log", "--walk-reflogs", "--grep-reflog=^commit", "--no-show-signature", "--format=%H", mine, "--")
    newer = {*git(root, "rev-list", place, "--not", mine, one.branch_ref).split()}
    return name_branch(place) if newer - {*git(root, *made_here).split()} else ""


def find_stage_before(progress: Progress) -> Stage:
    if progress.left_out:
        return Stage.PARTS_TAKEN_OUT
    return Stage.PLAN_UNKNOWN if progress.why else Stage.MADE


def find_stage_once_ready(root: Path, one: TryOut, mine: str) -> Stage:
    if not is_their_own(one, mine):
        return Stage.MADE_READY
    if not is_part_of(root, mine, one.branch_ref):
        return Stage.NEWER_WORK
    return Stage.READY if is_up_to_date(root, one) else Stage.CORRECTED
