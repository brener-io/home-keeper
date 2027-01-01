"""
Finds what the project itself changed in its notes while a try-out went on beside it.
"""

from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from keeper.errors import SetupError
from keeper.git import find_commit, git
from keeper.note_files.commit_files import CommitFiles
from keeper.note_files.moves import find_moves
from keeper.settings import CONFIG
from keeper.try_outs.kept import is_part_of


class Change(NamedTuple):
    path: str
    commit: str  # that has the note as it became
    place: str  # where it is in that commit, and empty when somebody took it away
    blob: str


class Changes(NamedTuple):
    sides: list[dict[str, Change]]  # of each line of work without the try-out, by the path that a note had
    unknown: str = ""  # why some of it can't be told

    def find(self, *paths: str) -> tuple[Change, ...]:
        found: dict[tuple[str, str], Change] = {}  # each text once, also when two lines of work have it
        for path in paths:
            for side in self.sides:
                if path in side:
                    found.setdefault((side[path].place or path, side[path].blob), side[path])
        return tuple(found.values())


class Walk(NamedTuple):
    ends: list[str]  # the last commits before home-keeper
    again: dict[str, str]  # the last ones before it came back, each with the commit that had taken it away
    ways_in: list[list[str]]  # of each commit that brought it, the ones before that
    is_in: bool  # the last commit has it, or had it once


def find_changes_during(root: Path, start: CommitFiles) -> Changes:
    """
    From Git's history alone, so it also works for a try-out that an older version kept, however that went in: only a
    project without home-keeper can start one, so until the two were joined its commits don't have that.
    """
    walk = walk_from(root, start.commit)
    ends = [end for end in walk.ends if end != start.commit]
    if len(ends) > 1:
        ends = git(root, "merge-base", "--independent", *ends).decode().split()
    bases = {end: find_shared_commit(root, start.commit, end) for end in ends}
    if is_part_of(root, start.commit, "HEAD") and not is_shallow(root):
        # Without a shared commit it is another project, which came in with a history of its own.
        bases = {end: base for end, base in bases.items() if base}
    sides = [find_side(root, start, end, base) for end, base in {**bases, **walk.again}.items()]
    return Changes(sides, say_what_is_unknown(root, start, walk))


def walk_from(root: Path, start: str) -> Walk:
    between = f"{start}..HEAD"
    listed = git(root, "rev-list", "--topo-order", "--reverse", "--parents", between).decode().splitlines()
    having = find_commits_with_it(root, sorted({commit for line in listed for commit in line.split()}))
    had: set[str] = set()  # since the starting point
    out: dict[str, str] = {}  # of those, the ones without it, each with the commit that took it away
    ends: dict[str, None] = {}
    again: dict[str, str] = {}
    ways_in = []
    for line in listed:
        commit, *parents = line.split()
        is_way_in = commit in having and having.isdisjoint(parents)
        if is_way_in:
            ways_in.append(parents)
        if not is_way_in and had.isdisjoint(parents):
            continue
        had.add(commit)
        ends.update(dict.fromkeys(parent for parent in parents if parent not in had))
        before = {parent: out[parent] for parent in parents if parent in out}
        if commit in having:
            again.update(before)
        else:
            out[commit] = next(iter(before.values()), commit)
    last = find_commit(root, "HEAD")
    if last not in had:
        ends[last] = None
    elif last in out:  # it is back on disk, and that isn't committed yet
        again[last] = out[last]
    return Walk([*ends], again, ways_in, last in had)


def find_commits_with_it(root: Path, commits: list[str]) -> set[str]:
    asked = "".join(f"{commit}:{CONFIG}\n" for commit in commits).encode()
    answers = git(root, "cat-file", "--batch-check", stdin=asked).decode().splitlines()
    return {commit for commit, answer in zip(commits, answers) if not answer.endswith(" missing")}


def find_shared_commit(root: Path, one: str, other: str) -> str:
    """
    A branch can have begun before the starting point. What was other there isn't what somebody changed in it.
    """
    try:
        return git(root, "merge-base", one, other).decode().strip()
    except SetupError:  # each has a history of its own
        return ""


def find_side(root: Path, start: CommitFiles, end: str, base: str) -> dict[str, Change]:
    """
    Each note that isn't as it was at the base, and not as at the starting point either.
    """
    before = start if base == start.commit else CommitFiles(root, base) if base else None
    after = CommitFiles(root, end)
    was = before.ids if before else {}
    changed = [path for path in {*was, *after.ids} if after.ids.get(path) not in (was.get(path), start.ids.get(path))]
    places = {path: path for path in changed if path in after.ids}
    if before and changed:  # a note that moved can have left a link in its old place
        places.update({first: now for now, first in find_moves(before, after).items()})
    found = {}
    for path in changed:
        place = places.get(path, "")
        found[path] = Change(path, end, place, after.ids.get(place, ""))
    return found


def is_shallow(root: Path) -> bool:
    return git(root, "rev-parse", "--is-shallow-repository") == b"true\n"


def say_what_is_unknown(root: Path, start: CommitFiles, walk: Walk) -> str:
    if not is_part_of(root, start.commit, "HEAD") or [] in walk.ways_in:
        if is_shallow(root):
            return "this copy of the project has only a part of its history. git fetch --unshallow brings the rest"
        return "the history of this branch doesn't lead back to the starting point"
    if walk.is_in and len(walk.ways_in) != 1:
        return "Git doesn't show one clear moment when home-keeper came into the project"
    return ""
