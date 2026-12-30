"""
Says how far a try-out is and what is in it.
"""

from __future__ import annotations

import shlex
from pathlib import Path

from keeper.git import find_commit, git
from keeper.try_out_loss import Loss, find_unsaved
from keeper.try_out_place import TryOut, find_server_with_copy, find_try_out
from keeper.wording import count_as, print_some

COMMAND = "home_keeper.py try-out"
MOST_ON_A_SCREEN = 10  # notes
SHOW_ALL = "Show all notes"  # the choice that means the same command with --all


def show_try_out(root: Path, shows_all: bool) -> int:
    one = find_try_out(root)
    if one:
        tell_about(root, one, shows_all)
        if can_be_compared(root, one):
            print(f"To see what it made of the notes, before and after: {COMMAND} compare")
            print(f"To keep all of it or a part, and how far that is: {COMMAND} keep")
        print(f"To take it away again: {COMMAND} remove")
    else:
        tell_there_is_none()
    return 0


def can_be_compared(root: Path, one: TryOut) -> bool:
    return bool(one.setup and find_commit(root, one.branch_ref) and find_commit(root, one.starting_ref))


def tell_there_is_none() -> None:
    print(f"There is no try-out here. To start one, in a folder of its own: {COMMAND} start")


def tell_copy_that_is_left(server: str, branch: str) -> None:
    """
    Nothing here deletes it once the try-out is gone, so this gives Git's own command.
    """
    print(f"On the Git server {server} there is still the branch {branch}. That is as far as this computer knows.")
    print("Deleting it goes for everybody who uses that server. After the person's yes to that:")
    print(f"  git push --delete {shlex.quote(server)} {branch}")


def tell_about(root: Path, one: TryOut, shows_all: bool = False) -> None:
    tell_parts(root, one)
    if not one.setup:
        print("It was stopped while it was being made. Remove it, and start again.")
        return
    print("home-keeper is set up in it.")
    if server := find_server_with_copy(root, one):
        print(f"The starting point was sent to the Git server {server} too.")
    how = "" if shows_all else f"{COMMAND} --all"
    if can_be_compared(root, one):
        between = f"{one.starting_ref}..{one.branch_ref}"
        said = git(root, "log", "--first-parent", "--reverse", "--format=%s", between).decode(errors="replace")
        print("Its commits so far:")
        print_some(said.splitlines(), how)
    if one.folder.is_dir() and find_commit(one.folder, "MERGE_HEAD"):
        print(f"Bringing in your newest work is half done. What it waits for: {COMMAND} keep")
    unsaved = find_unsaved(root, one)
    if unsaved:
        print("Not in those commits:")
        tell_losses(unsaved, how)


def tell_parts(root: Path, one: TryOut, but_start: bool = False) -> None:
    gone = " (this branch is gone)"
    print(f"  folder: {one.folder}{'' if one.folder.exists() else ' (this folder is gone)'}")
    print(f"  branch: {one.branch}{'' if find_commit(root, one.branch_ref) else gone}")
    if not but_start:
        print(f"  starting point: {one.starting_point}{'' if find_commit(root, one.starting_ref) else gone}")
    if one.plan.is_file():
        print(f"  its plan: {one.plan}")


def tell_losses(losses: list[Loss], how: str) -> None:
    for loss in losses:
        print(f"  {loss.what}{':' if loss.names else ''}")
        print_some(loss.names, how)


def say_not_shown(changes: int, others: int) -> str:
    """
    For a screen that leaves notes out.
    """
    counted = [count_as(changes, "smaller change")] * bool(changes) + [count_as(others, "other note")] * bool(others)
    return f"Not shown: {' and '.join(counted)}."
