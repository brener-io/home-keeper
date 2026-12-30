"""
Brings the newest commits of the person into a try-out, and says which notes both sides changed.
"""

from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from keeper.commit_files import CommitFiles
from keeper.errors import SetupError
from keeper.git import find_commit, git, split_names
from keeper.note_changes import find_changes
from keeper.note_moves import find_moves
from keeper.try_out import QUIETLY
from keeper.try_out_kept import name_branch
from keeper.try_out_place import TryOut

# Whatever the person set for their own merges: a note that moved is followed, and no answer of an earlier merge is
# used again without a word.
FOLLOWING = (*QUIETLY, "-c", "merge.renames=true", "-c", "rerere.enabled=false")
OURS, THEIRS = 2, 3  # how Git numbers the sides of a conflict


class Conflict(NamedTuple):
    path: str
    ours: str  # Git's id of the text in the try-out, and empty where it isn't there
    theirs: str


def bring_in_newest(one: TryOut, mine: str) -> None:
    """
    When Git can't join a note, the merge waits in the folder.
    """
    message = f"Bring in the newest work of {name_branch(mine)}"
    try:
        git(one.folder, *FOLLOWING, "merge", "--quiet", "--no-ff", "--no-edit", "-m", message, mine)
    except SetupError:
        if not is_merging(one):
            raise


def is_merging(one: TryOut) -> bool:
    return one.folder.is_dir() and bool(find_commit(one.folder, "MERGE_HEAD"))


def find_conflicts(folder: Path) -> list[Conflict]:
    sides: dict[str, dict[int, str]] = {}
    for entry in split_names(git(folder, "ls-files", "--unmerged", "-z")):
        about, path = entry.split("\t", 1)
        _, blob, side = about.split()
        sides.setdefault(path, {})[int(side)] = blob
    return [Conflict(path, found.get(OURS, ""), found.get(THEIRS, "")) for path, found in sides.items()]


def find_last_merge(root: Path, one: TryOut) -> tuple[str, str] | None:
    """
    Its two sides: the try-out as it was, and what came in.
    """
    shown = ("rev-list", "--first-parent", "--merges", "--parents", "--max-count=1")
    found = git(root, *shown, f"{one.setup}..{one.branch_ref}").decode().split()
    return (found[1], found[2]) if found else None


def find_shared_notes(root: Path, ours: str, theirs: str) -> dict[str, str]:
    """
    Every note that both sides changed since they went apart: its path in the try-out, and the one it had before. Git
    names only those that it can't join.
    """
    start = git(root, "merge-base", ours, theirs).decode().strip()
    old = CommitFiles(root, start)
    went, changed = (
        {change.old_path: change.path for change in find_changes(old, new, find_moves(old, new))}
        for new in (CommitFiles(root, ours), CommitFiles(root, theirs))
    )
    return {went[path]: path for path in sorted(went.keys() & changed.keys())}
