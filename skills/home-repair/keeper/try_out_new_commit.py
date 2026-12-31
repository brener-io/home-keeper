"""
Whether work of a try-out that went into a branch as one new commit, or as a copy of each, is still in there.
"""

from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from keeper.errors import SetupError
from keeper.git import find_commit, git, read_blobs, read_setting, split_names
from keeper.settings import CONFIG
from keeper.try_out_place import TryOut

LITERALLY = "--literal-pathspecs"  # a name with a star in it is that one file
WE_HAVE_WHAT_THEY_DELETED = {"1", "2"}  # how Git numbers the sides of such a conflict


class Merged(NamedTuple):
    is_clean: bool
    tree: str  # Git's id of all files after it
    conflicts: dict[str, set[str]]  # for each path the sides that have it. A folder can conflict without a path here


def is_in_as_new_commit(root: Path, one: TryOut, commit: str, place: str) -> bool:
    """
    All that the try-out made up to this commit, also when somebody edited the same lines since. Such a branch had a
    moment when merging that commit once more would have changed nothing, and nobody undid a part of it after that.

    What isn't sure counts as not in. That is always so with a Git older than 2.40, after a later edit with one older
    than 2.43, and with a way of merging that the person made up, which could leave work out without a word.
    """
    if read_setting(root, "--get-regexp", r"^merge\..*\.driver$"):
        return False
    if f"{place}:{CONFIG}" not in read_blobs(root, [f"{place}:{CONFIG}"], ""):
        return False  # never in, or home-keeper was taken out again
    paths = find_touched(root, one, commit)
    if not paths:
        return False
    since = ("rev-list", "--full-history", place, "--not", commit, "--", *paths)
    moments = list(dict.fromkeys([find_commit(root, place), *git(root, LITERALLY, *since).decode().split()]))
    changes_nothing = find_same(root, moments, [f"{moment} {commit}" for moment in moments])
    return any(
        has_each_step(root, one, commit, moment) and is_never_undone(root, one, commit, paths, moment, place)
        for moment, is_same in zip(moments, changes_nothing)
        if is_same
    )


def find_touched(root: Path, one: TryOut, commit: str) -> list[str]:
    """
    Every file that the try-out changed up to here, also when it is as it was before by now.
    """
    shown = ("log", "--no-show-signature", "--first-parent", "--no-merges", "--format=", "--name-only", "--no-renames")
    return sorted({*split_names(git(root, *shown, "-z", f"{one.setup}^..{commit}", "--", ":/"))})


def has_each_step(root: Path, one: TryOut, commit: str, moment: str) -> bool:
    """
    Seen from the start alone, a commit that only takes something back looks as if nothing is left to bring in. So this
    looks from every earlier commit of the try-out too.
    """
    steps = git(root, "rev-list", "--first-parent", f"{one.setup}^..{commit}^").decode().split()
    asked = [f"{step} -- {moment} {commit}" for step in (*steps, f"{one.setup}^")]
    return all(find_same(root, [moment] * len(asked), asked))


def is_never_undone(root: Path, one: TryOut, commit: str, paths: list[str], moment: str, place: str) -> bool:
    """
    At no later commit would the clean-up come in again without a conflict: that means that a part of it was put back as
    it was. A line that both sides changed is a later edit.
    """
    last = find_commit(root, place)
    if moment == last:
        return True
    since = ("rev-list", "--full-history", "--ancestry-path", f"{moment}..{last}", "--", *paths)
    later = list(dict.fromkeys([last, *git(root, LITERALLY, *since).decode().split()]))
    merges = merge_each(root, [f"{one.setup} -- {each} {commit}" for each in later], "-Xours")
    return bool(merges) and not any(
        WE_HAVE_WHAT_THEY_DELETED in merged.conflicts.values()
        or find_differences(root, tree, merged.tree) - merged.conflicts.keys()
        for tree, merged in zip(read_trees(root, later), merges)
    )


def find_same(root: Path, commits: list[str], asked: list[str]) -> list[bool]:
    """
    For each merge whether that commit is what comes out of it, to the letter.
    """
    merges = merge_each(root, asked) or [Merged(False, "", {})] * len(asked)
    return [merged.is_clean and merged.tree == tree for tree, merged in zip(read_trees(root, commits), merges)]


def merge_each(root: Path, asked: list[str], *how: str) -> list[Merged]:
    """
    Without a folder, and all in one go. Each line has the two sides, and can have where to start from before them.
    Nothing when this Git can't do that.
    """
    options = ("-c", "merge.renames=true", "merge-tree", "--write-tree", "--no-messages", "--stdin", *how)
    try:
        said = split_names(git(root, *options, stdin="".join(f"{line}\n" for line in asked).encode()))
    except SetupError:
        return []
    merges: list[Merged] = []
    parts = iter(said)
    for is_clean in parts:
        merged = Merged(is_clean == "1", next(parts), {})
        for entry in iter(lambda: next(parts), ""):  # an empty one ends each merge
            about, path = entry.split("\t", 1)
            merged.conflicts.setdefault(path, set()).add(about.split()[-1])
        merges.append(merged)
    return merges


def read_trees(root: Path, commits: list[str]) -> list[str]:
    return git(root, "rev-parse", *(f"{commit}^{{tree}}" for commit in commits)).decode().split()


def find_differences(root: Path, tree: str, other: str) -> set[str]:
    return {*split_names(git(root, "diff-tree", "-r", "-z", "--name-only", "--no-renames", tree, other))}
