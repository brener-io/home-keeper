"""
Says how a try-out gets into the person's branch, and what would happen to their own files and branch besides.
"""

from __future__ import annotations

import os
from contextlib import suppress
from pathlib import Path

from keeper.errors import SetupError
from keeper.git import find_main_on_server, git, split_names
from keeper.note_files.commit_files import find_starts
from keeper.try_out_place import TryOut
from keeper.try_outs.kept import is_part_of, name_branch
from keeper.try_outs.loss import read_commits
from keeper.try_outs.newest import FOLLOWING
from keeper.try_outs.view import COMMAND
from keeper.wording import print_some

MERGE = "git -c merge.autostash=false merge"
# Git writes over a file that it ignores without a word. This stops it, but only in a merge that makes no commit.
SAFELY = "--ff-only --no-overwrite-ignore"
JOINED = "--ff --no-edit"  # with a commit of its own, also for a person who set that Git never makes one


def tell_ways_in(root: Path, one: TryOut, mine: str) -> None:
    tell_what_comes_along(root, one, mine)
    is_held_up = tell_files_in_the_way(root, mine, one.branch_ref)
    print("Then one of these, each only after the person's yes to exactly that:")
    print(f"  merge it here: {'not before those are moved' if is_held_up else f'{MERGE} {SAFELY} {one.branch}'}")
    print(f"  a pull request from the branch {one.branch}, the way this project makes them")


def tell_how_to_catch_up(root: Path, mine: str, place: str) -> bool:
    """
    With what the Git server has, and the person's own branch doesn't. False when files have to be moved first.
    """
    if tell_files_in_the_way(root, mine, place, place):
        return False
    how = SAFELY if is_part_of(root, mine, place) else JOINED
    print(f"To bring {name_branch(mine)} up to date, after the person's yes:")
    print(f"  {MERGE} {how} {place}")
    return True


def tell_what_comes_along(root: Path, one: TryOut, mine: str) -> None:
    """
    A merge here goes into the person's own branch, and a pull request into the main one of the Git server.
    """
    places: dict[tuple[str, ...], list[str]] = {}
    for place in (mine, find_main_on_server(root)):
        others = find_what_comes_along(root, one, place) if place else []
        if others:
            places.setdefault(tuple(others), []).append(name_branch(place or ""))
    for others, names in places.items():
        print(f"This isn't the try-out's own, and would come along into {' and '.join(names)}:")
        print_some(list(others), "")
        if name_branch(mine) in names:
            print("It needs a yes of its own, before the one for the try-out.")
        else:
            print("It needs a yes of its own, but only before a pull request: a merge here sends nothing.")


def find_what_comes_along(root: Path, one: TryOut, place: str) -> list[str]:
    """
    Commits that it began on, or that came in from another branch since, and that this place doesn't have.
    """
    own = {*git(root, "rev-list", "--first-parent", f"{one.setup}^..{one.branch_ref}").decode().split()}
    return [said for commit, said in read_commits(root, (), [one.branch_ref, "--not", place]) if commit not in own]


def tell_files_in_the_way(root: Path, mine: str, coming: str, whose: str = "the try-out") -> bool:
    files = find_files_in_the_way(root, mine, coming)
    if files:
        print(f"These are only in the person's own folder, and a file of {whose} would take their place:")
        print_some(files, "")
        print(f"Ask where each one can go, and move it there. Then look again: {COMMAND} keep")
    return bool(files)


def find_files_a_merge_takes(folder: Path, start: str, coming: str) -> set[str]:
    """
    Before Git brings what changed from the start to there into the branch that is open in this folder.
    """
    steps = [(start, coming)]
    asked = f"{start} -- HEAD {coming}\n".encode()
    with suppress(SetupError):  # an older Git can't tell. It matters for a file whose folder has another name by now
        said = split_names(git(folder, *FOLLOWING, "merge-tree", "--write-tree", "--stdin", stdin=asked))
        steps.append(("HEAD", said[1]))
    return {path for before, after in steps for path in find_files_in_the_way(folder, before, after)}


def find_files_in_the_way(root: Path, mine: str, coming: str) -> list[str]:
    """
    Files that Git doesn't have, where the other branch has one, or has a folder.
    """
    added = ("diff-tree", "-r", "-z", "--no-renames", "--name-only", "--diff-filter=A")
    new = {*split_names(git(root, *added, mine, coming))}
    there = [path for path in {start for path in new for start in find_starts(path)} if os.path.lexists(root / path)]
    taken = [path for path in there if path in new or (root / path).is_symlink() or not (root / path).is_dir()]
    if not taken:
        return []
    # Without a word about what is ignored, Git lists those too. A Mac takes Status.md for STATUS.md.
    asked = (f":(literal,icase){path}" for path in sorted(taken))
    return sorted(split_names(git(root, "ls-files", "--others", "-z", "--", *asked)))
