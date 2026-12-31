"""
Whether work of a try-out that went into a branch as one new commit, or as a copy of each, is in there.
"""

from __future__ import annotations

import os
from functools import cache
from pathlib import Path
from typing import NamedTuple

from keeper.errors import SetupError
from keeper.git import git, read_blobs, read_setting, split_names
from keeper.settings import CONFIG
from keeper.try_out_place import TryOut

LITERALLY = "--literal-pathspecs"  # a name with a star in it is that one file
WAYS_OF_GIT = {"unspecified", "set", "text"}  # what it calls its own way of joining lines, by .gitattributes


class Merged(NamedTuple):
    is_clean: bool
    tree: str  # Git's id of all files after it
    conflicts: set[str]  # the paths. A folder can conflict without one


@cache  # one command asks this many times, and in a long history each answer can take seconds
def is_in_as_new_commit(root: Path, one: TryOut, commit: str, place: str) -> bool:
    """
    All that the try-out made up to this commit, also when somebody edited the same lines since. Such a branch had a
    moment when merging that commit once more would have changed nothing. Both are Git's own ids.

    What isn't simple to show counts as not in. That is always so with a Git older than 2.40. A part that was put back
    later isn't noticed, so who removes a try-out because of this has to say how to bring it back.
    """
    paths = find_touched(root, one, commit)
    if not paths or not is_joined_as_git_does(root, paths):
        return False
    if f"{place}:{CONFIG}" not in read_blobs(root, [f"{place}:{CONFIG}"], ""):
        return False  # never in, or home-keeper was taken out again
    stretches = find_stretches(root, one, commit)
    if has_work_that_git_left_out(root, stretches):
        return False
    since = ("rev-list", "--full-history", place, "--not", commit, "--", *paths)
    moments = list(dict.fromkeys([place, *git(root, LITERALLY, *since).decode().split()]))
    changes_nothing = find_same(root, moments, [f"{moment} {commit}" for moment in moments])
    return any(is_same and has_each_step(root, stretches[-1], at) for at, is_same in zip(moments, changes_nothing))


def find_touched(root: Path, one: TryOut, commit: str) -> list[str]:
    """
    Every file that the try-out changed up to here, also when it is as it was before by now. Its setup doesn't count,
    because somebody else can have made the same.
    """
    shown = ("log", "--no-show-signature", "--first-parent", "--no-merges", "--format=", "--name-only", "--no-renames")
    return sorted({*split_names(git(root, *shown, "-z", f"{one.setup}..{commit}", "--", ":/"))})


def is_joined_as_git_does(root: Path, paths: list[str]) -> bool:
    """
    Another way of joining lines, such as union, can leave work out or put it back without calling that a conflict.
    """
    asked = os.fsencode("".join(f"{path}\0" for path in paths))
    ways = split_names(git(root, "check-attr", "-z", "--stdin", "merge", stdin=asked))[2::3]
    return {*ways} <= WAYS_OF_GIT and not read_setting(root, "merge.default")


def find_stretches(root: Path, one: TryOut, commit: str) -> list[list[str]]:
    """
    Every step of the try-out up to here, in order. A new stretch starts where newer work of the person came in.
    """
    stretches = [[f"{one.setup}^"]]
    shown = ("log", "--no-show-signature", "--first-parent", "--reverse", "--format=%H %P", f"{one.setup}^..{commit}")
    for line in git(root, *shown, "--").decode().splitlines():
        step, *parents = line.split()
        if len(parents) > 1:
            stretches.append([])
        stretches[-1].append(step)
    return stretches


def has_work_that_git_left_out(root: Path, stretches: list[list[str]]) -> bool:
    """
    A line that the try-out put back, and that the person's branch had cut too: Git cuts it again when that comes in,
    without a word. Where it calls something a conflict, the person chose.
    """
    joined = [(step, after[0], before[-1]) for before, after in zip(stretches, stretches[1:]) for step in before]
    merges = merge_each(root, [f"{step} -- {merge} {last}" for step, merge, last in joined])
    trees = read_trees(root, [merge for _, merge, _ in joined])
    return any(
        tree != merged.tree and find_differences(root, tree, merged.tree) - merged.conflicts
        for tree, merged in zip(trees, merges)
    )


def has_each_step(root: Path, steps: list[str], moment: str) -> bool:
    """
    Seen from the start alone, a commit that only takes something back looks as if nothing is left to bring in. So this
    looks from every step before the last one too.
    """
    asked = [f"{step} -- {moment} {steps[-1]}" for step in steps]
    return all(find_same(root, [moment] * len(asked), asked))


def find_same(root: Path, commits: list[str], asked: list[str]) -> list[bool]:
    """
    For each merge whether that commit is what comes out of it, to the letter.
    """
    merges = merge_each(root, asked) or [Merged(False, "", set())] * len(asked)
    return [merged.is_clean and merged.tree == tree for tree, merged in zip(read_trees(root, commits), merges)]


def merge_each(root: Path, asked: list[str]) -> list[Merged]:
    """
    Without a folder, and all in one go. Each line has the two sides, and can have where to start from before them.
    Nothing when this Git can't do that.
    """
    options = ("-c", "merge.renames=true", "merge-tree", "--write-tree", "--no-messages", "--stdin")
    try:
        said = split_names(git(root, *options, stdin="".join(f"{line}\n" for line in asked).encode()))
    except SetupError:
        return []
    merges: list[Merged] = []
    parts = iter(said)
    for is_clean in parts:
        merged = Merged(is_clean == "1", next(parts), set())
        for entry in iter(lambda: next(parts), ""):  # an empty one ends each merge
            merged.conflicts.add(entry.split("\t", 1)[1])
        merges.append(merged)
    return merges


def read_trees(root: Path, commits: list[str]) -> list[str]:
    return git(root, "rev-parse", *(f"{commit}^{{tree}}" for commit in commits)).decode().split()


def find_differences(root: Path, tree: str, other: str) -> set[str]:
    return {*split_names(git(root, "diff-tree", "-r", "-z", "--name-only", "--no-renames", tree, other))}
