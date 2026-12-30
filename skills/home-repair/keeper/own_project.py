"""
Keeps who tries home-keeper in its own project from changing the hooks of everybody at work there.
"""

from __future__ import annotations

from pathlib import Path

from keeper.errors import SetupError
from keeper.git import A_LINK, find_commit, git, is_added_worktree, split_names
from keeper.settings import HOME, STARTER

LINK = f"{HOME}/{STARTER.name}"  # in every other project this is a copy
SCRIPTS = (STARTER.name, f"skills/home-repair/{STARTER.name}")  # the second is where home-keeper is made
COMMITS = ("HEAD", "main-worktree/HEAD")  # the last one here, and the last one in the main folder


def is_own_project(root: Path) -> bool:
    """
    By what Git has, because a clone can have any name: the script itself, and a link to it in place of a copy. The
    files that are here now don't count: in a half-finished version any of them can be moved or gone. Once that is
    committed too, the main folder still has them.
    """
    return any(has_own_parts(root, commit) for commit in COMMITS)


def has_own_parts(root: Path, commit: str) -> bool:
    if not find_commit(root, commit):
        return False
    listed = split_names(git(root, "ls-tree", "-z", commit, "--", LINK, *SCRIPTS))
    modes = {path: about.split()[0] for about, path in (entry.split("\t", 1) for entry in listed)}
    return modes.get(LINK) == A_LINK and all(path in modes for path in SCRIPTS)


def refuse_in_own_worktree(root: Path) -> None:
    """
    Comes before the first change. All worktrees share one folder of Git hooks, and what is tried can be half-finished.
    """
    if is_added_worktree(root) and is_own_project(root):
        raise SetupError(
            f"nothing was changed in {root}, a worktree of home-keeper's own project. Its hooks, Git's and the"
            " agents', are for everybody who works on it, so try this in a throwaway project."
        )
