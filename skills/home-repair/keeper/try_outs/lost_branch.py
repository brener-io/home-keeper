"""
Finds where the branch of a try-out ended, when somebody deleted it after it was joined.
"""

from __future__ import annotations

import re
import shlex
from pathlib import Path

from keeper.git import git
from keeper.try_out_place import TryOut
from keeper.try_outs.kept import find_others, is_copy, is_part_of


def find_last_commit(root: Path, one: TryOut) -> str:
    """
    Only where Git itself wrote down that this very branch went in, because the person can have gone on from it in
    another one. Empty when that isn't sure.
    """
    found = {
        commit
        for ref in find_others(root, one, f"--contains={one.setup}")
        for commit in (*find_merged(root, one, ref), *find_moved_to(root, one, ref))
        if is_part_of(root, commit, ref) and is_copy(root, one, commit)
    }
    # It can have gone in more than once, and the last time has all of it
    ends = git(root, "merge-base", "--independent", *sorted(found)).decode().split() if found else []
    return ends[0] if len(ends) == 1 else ""


def find_merged(root: Path, one: TryOut, ref: str) -> list[str]:
    """
    The other side of each merge that names the branch as what came in.
    """
    named = re.compile(rf"Merge .*{re.escape(one.branch)}(?![\w-])")
    shown = ("log", "--merges", "--no-show-signature", "--no-color", "--format=%P%x00%s", f"{one.setup}..{ref}", "--")
    lines = (line.partition("\0") for line in git(root, *shown).decode(errors="replace").splitlines())
    return [
        commit for parents, _, said in lines if named.match(said.split(" into ")[0]) for commit in parents.split()[1:]
    ]


def find_moved_to(root: Path, one: TryOut, ref: str) -> list[str]:
    """
    Where a branch was moved forward to it, which makes no commit. Git remembers that for a while on this computer.
    """
    moved = f"--grep-reflog=^merge {one.branch}: Fast-forward"
    shown = ("log", "--walk-reflogs", moved, "--no-show-signature", "--format=%H", ref, "--")
    return git(root, *shown).decode().split()


def say_what_is_lost(one: TryOut, last: str) -> str:
    """
    For the person, without the end of the sentence.
    """
    if not last:
        return (
            "its branch is gone, and nobody can tell for sure where it ended. So each old note can only be put back by "
            f"hand, from {one.starting_point}"
        )
    add = f"worktree add --force -b {one.branch} {shlex.quote(str(one.folder))}"
    return (
        f"its branch is gone. Bring it back first: git {f'branch {one.branch}' if one.folder.exists() else add} {last}"
    )
