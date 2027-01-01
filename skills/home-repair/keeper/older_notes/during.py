"""
Finds what the project itself changed in its notes while a try-out went on beside it.
"""

from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from keeper.errors import SetupError
from keeper.git import find_commit, git
from keeper.note_files.commit_files import CommitFiles
from keeper.settings import CONFIG
from keeper.try_outs.kept import is_part_of


class Side(NamedTuple):
    """
    The project as it was without the try-out, right before the two were joined.
    """

    commit: str
    changed: dict[str, bool]  # each path that isn't as it was, and whether a file is still there


class Change(NamedTuple):
    path: str
    commit: str  # that has the note as it became
    is_there: bool


class Changes(NamedTuple):
    sides: list[Side]
    unknown: str = ""  # why some of it can't be told

    def find(self, *paths: str) -> tuple[Change, ...]:
        return tuple(
            Change(path, side.commit, side.changed[path])
            for path in dict.fromkeys(paths)
            for side in self.sides
            if path in side.changed
        )


class Walk(NamedTuple):
    ends: list[str]  # the last commits without home-keeper
    ways_in: list[list[str]]  # of each commit that brought it, the ones before that
    is_in: bool  # the last commit has it


def find_changes_during(root: Path, start: CommitFiles) -> Changes:
    """
    From Git's history alone, so it also works for a try-out that an older version kept, however that went in: only a
    project without home-keeper can start one, so until the two were joined its commits don't have that.
    """
    walk = walk_from(root, start.commit)
    ends = [end for end in walk.ends if end != start.commit]
    if len(ends) > 1:
        ends = git(root, "merge-base", "--independent", *ends).decode().split()
    return Changes([find_side(root, start, end) for end in ends], say_what_is_unknown(root, start, walk))


def walk_from(root: Path, start: str) -> Walk:
    between = f"{start}..HEAD"
    shown = ("log", "--no-show-signature", "--full-history", "--no-merges", "--no-renames", "--format=%H")
    added = git(root, "-c", "log.showRoot=true", *shown, "--diff-filter=A", between, "--", CONFIG).decode().split()
    listed = git(root, "rev-list", "--topo-order", "--reverse", "--parents", between).decode().splitlines()
    having = {*added}
    ends: dict[str, None] = {}
    ways_in = []
    for line in listed:
        commit, *parents = line.split()
        without = [parent for parent in parents if parent not in having]
        if commit in having and len(without) == len(parents):
            ways_in.append(parents)
        if commit in having or len(without) < len(parents):
            having.add(commit)
            ends.update(dict.fromkeys(without))
    last = find_commit(root, "HEAD")
    if last not in having:
        ends[last] = None
    return Walk([*ends], ways_in, last in having)


def find_side(root: Path, start: CommitFiles, end: str) -> Side:
    """
    A branch can have begun before the starting point. What was other there isn't what somebody changed in it.
    """
    try:
        base = git(root, "merge-base", start.commit, end).decode().strip()
    except SetupError:  # it has a history of its own
        base = ""
    before = start.ids if base == start.commit else CommitFiles(root, base).ids if base else {}
    after = CommitFiles(root, end).ids
    changed = {
        path: path in after
        for path in {*before, *after}
        if after.get(path) not in (before.get(path), start.ids.get(path))
    }
    return Side(end, changed)


def say_what_is_unknown(root: Path, start: CommitFiles, walk: Walk) -> str:
    if not is_part_of(root, start.commit, "HEAD") or [] in walk.ways_in:
        if git(root, "rev-parse", "--is-shallow-repository") == b"true\n":
            return "this copy of the project has only a part of its history. git fetch --unshallow brings the rest"
        return "the history of this branch doesn't lead back to the starting point"
    if walk.is_in and len(walk.ways_in) != 1:
        return "Git doesn't show one clear moment when home-keeper came into the project"
    return ""
