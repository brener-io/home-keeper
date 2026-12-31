"""
Which folder, branch and starting point belong to a try-out, read from Git alone.
"""

from __future__ import annotations

import os
import re
import unicodedata
from contextlib import suppress
from itertools import count
from pathlib import Path
from typing import NamedTuple

from keeper.errors import SetupError
from keeper.git import (
    TRY_OUT,
    TRY_OUT_MARKS,
    find_commit,
    find_project_folder,
    find_worktrees,
    git,
    is_added_worktree,
    read_setting,
)
from keeper.settings import CONFIG, WORK

# A name proves nothing: a person can have a branch with such a name, or get one from somebody else. So a start leaves a
# mark in this project, a name of Git's own that no branch list shows and no ordinary push, fetch or clone takes along.
# It is made together with the two branches and removed last. Without it there is no try-out. It is at the commit of the
# start, and from then on at the one that holds only the setup, so that every other commit counts as somebody's work.
#
# The names say the rest. All end with the same day, so a branch that the person renames is no longer part of it.
START = "before-home-keeper-"
HEADS = "refs/heads/"
MARK = re.compile(rf"{TRY_OUT_MARKS}{TRY_OUT}(\d{{4}}-\d\d-\d\d(?:-\d+)?)")


class TryOut(NamedTuple):
    branch: str
    starting_point: str  # a branch too
    folder: Path  # where it is, or where it would be
    setup: str = ""  # the commit that set home-keeper up in it. Empty when it was stopped while it was being made

    # Whole names, because a tag can have the same short one
    @property
    def branch_ref(self) -> str:
        return f"{HEADS}{self.branch}"

    @property
    def starting_ref(self) -> str:
        return f"{HEADS}{self.starting_point}"

    @property
    def mark(self) -> str:
        return f"{TRY_OUT_MARKS}{self.branch}"

    @property
    def plan(self) -> Path:
        """
        What the person said yes to. It can be missing.
        """
        return self.folder / WORK / "try-out" / "plan.json"


def find_try_out(root: Path) -> TryOut | None:
    """
    The one that is there, seen from any folder of the project. Its branches and its folder can be missing.
    """
    days = sorted(found[1] for name in read_refs(root) if (found := MARK.fullmatch(name)))
    if not days:
        return None
    one = describe(root, days[0])
    others = find_worktrees(root)[1:]  # the first one is the project's own folder
    if not any(is_same_folder(folder, one.folder) for folder in others):  # it can have been moved
        moved = (folder for folder in others if folder.name.endswith(f"-{one.branch}"))
        one = one._replace(folder=next(moved, one.folder))
    is_set_up = git(root, "ls-tree", "--full-tree", "--name-only", one.mark, "--", CONFIG)
    return one._replace(setup=find_commit(root, one.mark)) if is_set_up else one


def find_gone_branches(root: Path, one: TryOut) -> list[str]:
    """
    Of the two sides of it that can be compared: its starting point and its own branch.
    """
    both = ((one.starting_point, one.starting_ref), (one.branch, one.branch_ref))
    return [branch for branch, ref in both if not find_commit(root, ref)]


def refuse_in_try_out(root: Path) -> None:
    """
    Comes before the first change to a hook. Git's hooks are in one folder for all worktrees, so one that is added from
    a try-out runs in the person's own folder too, and stays there when the try-out is gone.
    """
    one = find_try_out(root)
    if one and is_same_folder(root, one.folder):
        raise SetupError(
            f"nothing was changed in {root}, because this is the folder of a try-out. No hook goes on in a try-out: "
            "Git's are for the whole project, so they would run in the person's own folder too."
        )


def name_try_out(root: Path, day: str) -> TryOut:
    """
    Names for a new one that nothing has yet, also not on a Git server that was seen here.
    """
    taken = {name.rsplit("/", 1)[-1] for name in read_refs(root)}
    names = (describe(root, day if number == 1 else f"{day}-{number}") for number in count(1))
    return next(
        one for one in names if not taken & {one.branch, one.starting_point} and not os.path.lexists(one.folder)
    )


def find_server_with_copy(root: Path, one: TryOut) -> str:
    """
    The Git server that the starting point was sent to from here. Git's own settings of that branch say it, and they go
    away with the branch.
    """
    there = read_setting(root, "--get", f"branch.{one.starting_point}.merge")
    return read_setting(root, "--get", f"branch.{one.starting_point}.remote") if there == one.starting_ref else ""


def find_copies_left(root: Path) -> list[tuple[str, str]]:
    """
    Each Git server with a starting point on it, as far as Git remembers here. For when no try-out is left to ask.
    """
    left = []
    for server in git(root, "remote").decode().split():
        asked = ("for-each-ref", "--format=%(refname)", f"refs/remotes/{server}/{START}*")
        refs = git(root, *asked).decode(errors="replace").splitlines()
        left += [(server, ref.removeprefix(f"refs/remotes/{server}/")) for ref in refs]
    return left


def find_their_folder(root: Path, one: TryOut) -> Path:
    """
    Where the person works: here, or in the project's own folder when this is the one of the try-out.
    """
    return find_worktrees(root)[0] if is_same_folder(root, one.folder) else root


def is_same_folder(one: Path, other: Path) -> bool:
    """
    Also when an accent in it is written in two ways, which a Mac takes for the same and Git changes.
    """
    with suppress(OSError):
        return os.path.samefile(one, other)
    return unicodedata.normalize("NFC", str(one.resolve())) == unicodedata.normalize("NFC", str(other.resolve()))


def describe(root: Path, day: str) -> TryOut:
    beside = find_outermost(root)
    return TryOut(f"{TRY_OUT}{day}", f"{START}{day}", beside.with_name(f"{beside.name}-{TRY_OUT}{day}"))


def find_outermost(root: Path) -> Path:
    """
    The folder that a try-out comes beside, so that Git doesn't show it as something new. A submodule, for one, is in
    another project. A home folder that is in Git holds everything, so that one doesn't count.
    """
    main = find_project_folder(root) if is_added_worktree(root) else root.resolve()
    home = Path.home().resolve()
    around = [folder for folder in main.parents if folder != home and folder not in home.parents]
    return next((folder for folder in reversed(around) if os.path.lexists(folder / ".git")), main)


def read_refs(root: Path) -> list[str]:
    return git(root, "for-each-ref", "--format=%(refname)").decode(errors="replace").splitlines()
