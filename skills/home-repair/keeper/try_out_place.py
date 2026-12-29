"""
Which folder, branch and starting point belong to a try-out, read from Git alone.
"""

from __future__ import annotations

import os
import re
from itertools import count
from pathlib import Path
from typing import NamedTuple

from keeper.git import TRY_OUT, find_own_folder, find_worktrees, git, is_added_worktree
from keeper.settings import CONFIG

# The names are the whole record. The two branches of one try-out end with the same day, and its folder ends with the
# name of its own branch. So whoever renames one of them takes it out of the try-out, and it is never removed with it.
START = "before-home-keeper-"
OWN_BRANCH = re.compile(rf"refs/heads/{TRY_OUT}(\d{{4}}-\d\d-\d\d(?:-\d+)?)")
HEADS = "refs/heads/"


class TryOut(NamedTuple):
    branch: str
    starting_point: str  # a branch too
    folder: Path  # where it is, or where it would be
    is_set_up: bool = False  # home-keeper is committed in its branch, so it wasn't stopped while it was being made


def find_try_out(root: Path) -> TryOut | None:
    """
    The one that is there, seen from any folder of the project. Its own branch is made first and removed last, so there
    is a try-out for as long as that one is there. The other parts can be missing.
    """
    marks = sorted(found[1] for name in read_refs(root) if (found := OWN_BRANCH.fullmatch(name)))
    if not marks:
        return None
    one = describe(root, marks[0])
    others = find_worktrees(root)[1:]  # the first one is the project's own folder
    known = next((folder for folder in others if folder.name.endswith(f"-{one.branch}")), one.folder)
    held = git(root, "ls-tree", "--full-tree", "--name-only", f"{HEADS}{one.branch}", "--", CONFIG)
    return one._replace(folder=known, is_set_up=bool(held))


def name_try_out(root: Path, day: str) -> TryOut:
    """
    Names for a new one that nothing has yet, also not on a Git server that was seen here.
    """
    taken = {name.rsplit("/", 1)[-1] for name in read_refs(root)}
    names = (describe(root, day if number == 1 else f"{day}-{number}") for number in count(1))
    return next(
        one for one in names if not taken & {one.branch, one.starting_point} and not os.path.lexists(one.folder)
    )


def describe(root: Path, mark: str) -> TryOut:
    beside = find_outermost(root)
    return TryOut(f"{TRY_OUT}{mark}", f"{START}{mark}", beside.with_name(f"{beside.name}-{TRY_OUT}{mark}"))


def find_outermost(root: Path) -> Path:
    """
    The folder that a try-out comes beside, so that Git doesn't show it as something new. A submodule, for one, is in
    another project. A home folder that is in Git holds everything, so that one doesn't count.
    """
    main = find_own_folder(root) if is_added_worktree(root) else root.resolve()
    home = Path.home().resolve()
    around = [folder for folder in main.parents if folder != home and folder not in home.parents]
    return next((folder for folder in reversed(around) if os.path.lexists(folder / ".git")), main)


def read_refs(root: Path) -> list[str]:
    return git(root, "for-each-ref", "--format=%(refname)").decode(errors="replace").splitlines()
