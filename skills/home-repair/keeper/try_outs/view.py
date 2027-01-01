"""
Says how far a try-out is and what is in it, and which commands go on from there.
"""

from __future__ import annotations

import shlex
from pathlib import Path

from keeper.git import find_shared_git_folder, git
from keeper.try_out_place import TryOut, find_gone_branches, find_server_with_copy, find_try_out
from keeper.try_outs.kept import find_own_branch, is_their_own, name_branch
from keeper.try_outs.loss import Loss, find_unsaved, has_lost_git
from keeper.try_outs.stage import FoundStage, Stage, find_stage
from keeper.wording import count_as, print_some, put_in_one_line, start_sentence

COMMAND = "home_keeper.py try-out"
MOST_ON_A_SCREEN = 10  # notes
SHOW_ALL = "Show all notes"  # the choice that means the same command with --all


def show_try_out(root: Path, shows_all: bool) -> int:
    one = find_try_out(root)
    if one:
        found = tell_about(root, one, shows_all)
        if found.is_whole:
            print(f"To see what it made of the notes, before and after: {COMMAND} compare")
            print(f"To keep all of it or a part, and how far that is: {COMMAND} keep")
        print(f"To take it away again: {COMMAND} remove")
    else:
        tell_there_is_none()
    return 0


def tell_there_is_none() -> None:
    print(f"There is no try-out here. To start one, in a folder of its own: {COMMAND} start")


def tell_copy_that_is_left(server: str, branch: str) -> None:
    """
    Nothing here deletes it once the try-out is gone, so this gives Git's own command.
    """
    print(f"On the Git server {server} there is still the branch {branch}. That is as far as this computer knows.")
    print("Deleting it goes for everybody who uses that server. After the person's yes to that:")
    print(f"  git push --delete {shlex.quote(server)} {branch}")


def tell_about(root: Path, one: TryOut, shows_all: bool = False) -> FoundStage:
    """
    Gives back how far it is, for who has more to say about it.
    """
    found = find_stage(root, one)
    print(f"How far it is: {found.stage.value}. {say_how_to_go_on(root, one, found)}")
    tell_parts(root, one)
    if found.stage is Stage.STOPPED:
        return found
    tell_what_is_open(found)
    print("home-keeper is set up in it.")
    if server := find_server_with_copy(root, one):
        print(f"The starting point was sent to the Git server {server} too.")
    how = "" if shows_all else f"{COMMAND} --all"
    if found.is_whole:
        between = f"{one.starting_ref}..{one.branch_ref}"
        said = git(root, "log", "--first-parent", "--reverse", "--format=%s", between).decode(errors="replace")
        print("Its commits so far:")
        print_some(said.splitlines(), how)
    unsaved = find_unsaved(root, one)
    if unsaved:
        print("Not in those commits:")
        tell_losses(unsaved, how)
    return found


def tell_what_is_open(found: FoundStage) -> None:
    """
    Of a try-out that somebody joined into a branch too early, or where nobody can tell.
    """
    place = found.place or found.part_in
    progress = found.progress
    if found.place and progress.why:
        print(progress.said)
    if found.is_joined and progress.open:
        print(f"It went into {place} before all its steps were done. {progress.said}")
        print_some([f"{number}: {progress.notes[number - 1]}" for number in progress.open], "")


def say_how_to_go_on(root: Path, one: TryOut, found: FoundStage) -> str:
    """
    Ends with one command. That one only looks, and says itself what needs a yes.
    """
    if found.stage is Stage.STOPPED:
        return f"Remove it, and start again: {COMMAND} remove"
    where = f"{start_sentence(found.where)}. " if found.where else ""
    if found.stage is Stage.PART_GONE:
        where += f"{start_sentence(found.why)}. " if found.why else ""
        again = f"After that, look again: {COMMAND}"
        return where + (again if found.last else f"To take away what is left: {COMMAND} remove")
    if found.stage is Stage.IN_PROJECT:
        is_in_theirs = found.place == name_branch(found.mine)
        return where + (
            f"The separate folder can go: {COMMAND} remove" if is_in_theirs else f"To go on: {COMMAND} keep"
        )
    first = say_what_its_folder_needs(root, one)
    if not first and found.stage is Stage.CANNOT_TELL:
        first = start_sentence(found.why.replace(" Nothing was changed.", ""))
    if first:
        return f"{where}{put_in_one_line(first)}. After that, look again: {COMMAND}"
    if found.newer_work:
        where += f"{found.newer_work} Before you keep it, bring {name_branch(found.mine)} up to date. "
    if found.progress.said and not found.place:  # then tell_what_is_open says it
        where += f"{found.progress.said} "
    if found.stage is Stage.NOT_ALL_DONE:
        goes_on = f"home-setup goes on with number {found.progress.open[0]}."
        return f"{where}{goes_on} To see what there is so far: {COMMAND} result"
    if found.is_first_choice:
        return f"{where}To see it and choose: {COMMAND} result"
    if found.stage is Stage.MADE_READY:
        return f"{where}The rest shows from a branch of your own. Go to one, and then: {COMMAND} keep"
    if found.stage is Stage.WAITS_FOR_CHOICE:
        where += "Bringing in your newest work is half done. "
    needs = "" if is_their_own(one, found.mine) else ", from a branch of your own"
    return f"{where}To go on{needs}: {COMMAND} keep"


def say_what_its_folder_needs(root: Path, one: TryOut) -> str:
    """
    Nothing when its own branch is open in it. Until then the other commands only refuse.
    """
    again = say_how_to_make_it_again(one)
    if not one.folder.exists():
        return f"Its folder is gone. Bring it back first: {again}"
    if has_lost_git(one.folder):
        return f"Git doesn't know its folder any more. Move it away, and make it again: {again}"
    if find_shared_git_folder(one.folder) != find_shared_git_folder(root):
        return f"Its folder is another project now. Move that away, and make it again: {again}"
    if find_own_branch(one.folder) != one.branch_ref:
        return f"Another branch is open in its folder. Go back to its own there: git switch {one.branch}"
    return ""


def say_how_to_make_it_again(one: TryOut) -> str:
    return f"git worktree add --force {shlex.quote(str(one.folder))} {one.branch}"


def tell_parts(root: Path, one: TryOut, but_start: bool = False) -> None:
    gone = dict.fromkeys(find_gone_branches(root, one), " (this branch is gone)")
    print(f"  folder: {one.folder}{'' if one.folder.exists() else ' (this folder is gone)'}")
    print(f"  branch: {one.branch}{gone.get(one.branch, '')}")
    if not but_start:
        print(f"  starting point: {one.starting_point}{gone.get(one.starting_point, '')}")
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
