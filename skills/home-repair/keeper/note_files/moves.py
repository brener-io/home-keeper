"""
Which notes moved between two commits, also those that were cut so much that Git no longer shows it.
"""

from __future__ import annotations

import posixpath
import re
from collections import defaultdict
from collections.abc import Callable

from keeper.git import Notes, git, split_names
from keeper.note_files.commit_files import CommitFiles

# This command of Git's follows no settings of the person, such as diff.renameLimit. The half of a note has to be the
# same, and it looks at any number of them.
LIST_MOVES = ("diff-tree", "--stdin", "--no-commit-id", "-r", "-z", "--name-status", "--diff-filter=RD", "-M50%", "-l0")
ONLY_NOTES = (":(top,icase)*.md", ":(top,icase)*.mdx")
TITLE = re.compile(r"^# +(.*\S)", re.MULTILINE)
RUN = 5  # words after each other, which two texts seldom share by chance
FEWEST_RUNS = 20  # with less there is too little to go by


def find_moves(old: CommitFiles, new: CommitFiles, splits: dict[str, list[str]] | None = None) -> dict[str, str]:
    """
    The path that a note had before, by the path that it has now. In its old place is nothing now, or a link. A note
    that was split didn't move, however much of it is in one of its new notes.
    """
    splits = splits or {}
    parts = {path for to in splits.values() for path in to}
    stayed = new.own_notes.keys() - parts  # a new note can take the place of one that moved
    went = {path: text for path, text in old.own_notes.items() if path not in stayed and path not in splits}
    came = {path: text for path, text in new.own_notes.items() if path not in old.own_notes and path not in parts}
    moves: dict[str, str] = {}
    for find in (  # the most certain way first, and each looks at what is left
        lambda: find_by_commit(old, new),
        lambda: find_by_link(new, went),
        lambda: find_by_mark(went, came, read_file_name),
        lambda: find_by_mark(went, came, read_title),
    ):
        for path, first in find().items():
            if path in came and first in went:
                moves[path] = first
                del came[path], went[first]
    return moves


def find_by_commit(old: CommitFiles, new: CommitFiles) -> dict[str, str]:
    """
    As Git sees it from each commit to the next one.
    """
    between = f"{old.commit}..{new.commit}"
    listed = git(old.root, "rev-list", "--first-parent", "--reverse", "--parents", between).decode()
    # A merge is compared with its first parent only, so what came in with it counts as one step.
    steps = [line.split()[:2] for line in listed.splitlines()]
    pairs = "".join(f"{commit} {' '.join(parent)}\n" for commit, *parent in steps if parent)
    moves: dict[str, str] = {}
    moved_away: set[str] = set()
    fields = iter(split_names(git(old.root, *LIST_MOVES, "--", *ONLY_NOTES, stdin=pairs.encode())))
    for how in fields:
        path = next(fields)
        first = moves.pop(path, "" if path in moved_away else path)  # "" for a new note under the name of one that left
        if how.startswith("R"):
            moves[next(fields)] = first
            moved_away.add(path)
    return moves


def find_by_link(new: CommitFiles, went: Notes) -> dict[str, str]:
    """
    A link in the old place leads to the new one. When several lead to one note, they were joined, and none moved.
    """
    return find_only_ones({path: new.find_file(path) or "" for path in went if path in new.links})


def find_by_mark(went: Notes, came: Notes, read_mark: Callable[[str, str], str]) -> dict[str, str]:
    """
    The only one that went and the only one that came with the same mark, if enough of the text is the same.
    """
    before, after = (
        find_only_ones({path: read_mark(path, text) for path, text in notes.items()}) for notes in (went, came)
    )
    both = [(after[mark], before[mark]) for mark in after if mark in before]
    return {path: first for path, first in both if is_mostly_from(came[path], went[first])}


def find_only_ones(marks: dict[str, str]) -> dict[str, str]:
    """
    By its mark, each path that shares it with no other.
    """
    paths: dict[str, list[str]] = defaultdict(list)
    for path, mark in marks.items():
        paths[mark].append(path)
    return {mark: those[0] for mark, those in paths.items() if mark and len(those) == 1}


def read_file_name(path: str, _: str) -> str:
    return posixpath.basename(path)


def read_title(_: str, text: str) -> str:
    found = TITLE.search(text)
    return found[1] if found else ""


def is_mostly_from(now: str, before: str) -> bool:
    """
    At least half of what a note says now was in the other one.
    """
    there = set(list_runs(before))
    runs = list_runs(now)
    kept = sum(run in there for run in runs)
    return kept >= FEWEST_RUNS and kept * 2 >= len(runs)


def list_runs(text: str) -> list[tuple[str, ...]]:
    words = text.split()
    return list(zip(*(words[start:] for start in range(RUN))))
