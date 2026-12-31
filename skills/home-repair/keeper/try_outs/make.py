"""
Makes a try-out in a folder of its own, and takes it away again.
"""

from __future__ import annotations

import datetime
import errno
import os
import shutil
from collections.abc import Generator
from contextlib import ExitStack, contextmanager, nullcontext, suppress
from pathlib import Path

from keeper.copies.install import find_rules, put_files
from keeper.errors import SetupError
from keeper.files import open_work_folder, take_turn
from keeper.git import QUIETLY, find_changed_files, find_commit, find_shared_git_folder, find_worktrees, git
from keeper.note_files.clean_up_plan import read_plan
from keeper.note_files.commit_files import CommitFiles
from keeper.own_project import refuse_in_own_worktree
from keeper.settings import CONFIG, HOME, OWN_COMMAND, STARTER, WORK
from keeper.try_out_place import (
    TryOut,
    find_server_with_copy,
    find_try_out,
    is_same_folder,
    name_try_out,
)
from keeper.try_outs.kept import is_starting_point_needed
from keeper.try_outs.loss import find_last_commit_that_goes, find_losses, find_overlooked_files, has_lost_git
from keeper.try_outs.stage import find_stage
from keeper.try_outs.view import (
    COMMAND,
    tell_about,
    tell_copy_that_is_left,
    tell_losses,
    tell_parts,
    tell_there_is_none,
)
from keeper.wording import count_as, print_some, put_in_one_line, start_sentence

NOTHING_LEFT = "Nothing of it is left, and your own folder is as it was."
REFUSED = (errno.EACCES, errno.EPERM, errno.EROFS)  # by the rights of a folder, or by a sandbox
# Folders of Git's own that a try-out can bring into being. Git needs none of them, and leaves them behind.
LEFT_BY_GIT = ("worktrees", "refs/home-keeper", "logs/refs/home-keeper", "logs/refs/heads", "logs/refs", "logs")


def start_try_out(root: Path, today: datetime.date, plan: Path | None) -> int:
    refuse_in_own_worktree(root)
    with take_the_only_turn(root):
        one = find_try_out(root)
        if one:
            print("There is a try-out here already, so no new one was started.")
            tell_about(root, one)
            return 0
        branch = insist_it_can_start(root)
        if plan:
            read_plan(plan, CommitFiles(root, "HEAD"))  # which refuses one that doesn't fit
        left_out = sorted({*find_changed_files(root), *find_overlooked_files(root)})
        one = name_try_out(root, today.isoformat())
        make(root, one, plan.read_bytes() if plan else None)
    print("Started a try-out of home-keeper. Your own folder, your branch and every hook are as they were.")
    tell_parts(root, one)
    print(f"The starting point is {branch} as it was at its last commit.")
    if left_out:
        print(f"Not part of the try-out, because it isn't committed here ({count_as(len(left_out), 'file')}):")
        print_some(left_out, "git status --short --untracked-files=all")
    print(f"To see how far it is: {COMMAND}. To take it away again: {COMMAND} remove")
    return 0


def remove_try_out(root: Path, applies: bool, loses_changes: bool, shows_all: bool) -> int:
    with take_the_only_turn(root) if applies else nullcontext():
        one = find_try_out(root)
        if not one:
            tell_there_is_none()
            return 0
        if applies:
            insist_it_can_go(root, one)
        losses, stays = find_losses(root, one), is_starting_point_needed(root, one)
        warn_when_not_finished(root, one, applies)
        print("This goes when the try-out is removed:")
        tell_parts(root, one, but_start=stays)
        if stays:
            print(f"This stays: {one.starting_point}, the starting point, because a branch has what the try-out made.")
        if losses:
            print("With it goes this, which is nowhere else:")
            tell_losses(losses, "" if shows_all else f"{COMMAND} remove --all")
        if last := find_last_commit_that_goes(root, one):
            print(
                "No branch of your own has the last commit of the try-out itself. Whether its work is in one was "
                "judged by the files. To bring it back, for as long as Git still has it: "
                f"git branch {one.branch} {last[:12]}"
            )
        sent_to = find_server_with_copy(root, one)
        if sent_to and not applies and not stays:
            print(
                f"This stays: the copy of the starting point on the Git server {sent_to}. To delete that one too, ask"
            )
            print(f"the person separately, and do it first: {COMMAND} send --delete")
        if not applies or (losses and not loses_changes):
            more = " --lose-changes" if losses else ""
            print(f"Nothing was removed. After the person's yes to all of that: {COMMAND} remove --apply{more}")
            return 1 if applies else 0
        try:
            take_away(root, one, but_start=stays)
        except (OSError, SetupError, KeyboardInterrupt) as problem:
            raise SetupError(
                f"not all of the try-out could be removed: {explain(problem)}. "
                f"What is left can still be removed: {COMMAND} remove"
            ) from None
    print("The try-out is removed. Your own folder, your branch and every hook are as they were.")
    if stays:
        tell_way_back(one, sent_to)
    elif sent_to:
        tell_copy_that_is_left(sent_to, one.starting_point)
    return 0


def warn_when_not_finished(root: Path, one: TryOut, applies: bool) -> None:
    found = find_stage(root, one)
    if not found.is_unfinished:
        return
    print(f"{start_sentence(found.where)}: no settings there remember where it began.")
    if applies:
        return
    print(f"That can't be finished yet: {found.why}" if found.why else f"To finish that first: {COMMAND} keep")


def tell_way_back(one: TryOut, sent_to: str) -> None:
    """
    For the person, who can need it months later.
    """
    print(f"How to go back: the branch {one.starting_point} has every file as it was before the try-out.")
    if sent_to:
        print(f"  that branch is on the Git server {sent_to} too")
    print(f"  look at an old note: git show {one.starting_point}:PATH")
    print(f"  put one back, over the one that is there now: git checkout {one.starting_point} -- PATH")
    print(f"  take home-keeper out: {OWN_COMMAND} uninstall")


# Before anything is made or removed


@contextmanager
def take_the_only_turn(root: Path) -> Generator[None]:
    """
    One start or removal at a time in a project. The lock is on a file that Git always has, so nothing is left behind.
    """
    with ExitStack() as held:
        try:
            turn = held.enter_context(take_turn(find_shared_git_folder(root) / "HEAD", wait=False))
        except OSError as problem:
            raise SetupError(f"Git's folder can't be changed from here: {explain(problem)}") from None
        if not turn:
            raise SetupError("a try-out is being started, kept or removed here. Wait until that is done.")
        yield


def insist_it_can_start(root: Path) -> str:
    """
    The branch that the person is on.
    """
    if not find_commit(root, "HEAD"):
        raise SetupError(
            "this project has no commit yet, so there is nothing to go back to. Commit your work first, then start."
        )
    try:
        branch = git(root, "symbolic-ref", "--quiet", "--short", "HEAD").decode(errors="replace").strip()
    except SetupError:
        raise SetupError(
            "you are not on a branch, so there is no branch to compare with. Go to one first, such as with "
            "git switch main, or keep what you have here as a new one: git switch -c NAME"
        ) from None
    home = root / HOME
    is_here = home.is_symlink() or (root / CONFIG).exists() or (home / STARTER.name).exists()
    if is_here or git(root, "ls-tree", "--full-tree", "--name-only", "HEAD", "--", HOME):
        raise SetupError(
            "home-keeper is in this project already, so there is nothing to try out. home-check looks at it."
        )
    try:
        for who in ("GIT_AUTHOR_IDENT", "GIT_COMMITTER_IDENT"):
            git(root, "var", who)
    except SetupError:
        raise SetupError(
            "Git doesn't know whose name to put on a commit. Tell it with git config user.name and "
            "git config user.email, then start."
        ) from None
    return branch


def insist_it_can_go(root: Path, one: TryOut) -> None:
    """
    Before the first thing is deleted, because Git would only refuse the branch when the folder is gone.
    """
    if is_same_folder(root, one.folder):
        own = find_worktrees(root)[0]
        named = f", {own}," if (own / ".git").exists() else ""
        raise SetupError(f"this is the folder of the try-out itself. Go to your own folder{named} and do this there.")
    is_ours = has_lost_git(one.folder) or find_shared_git_folder(one.folder) == find_shared_git_folder(root)
    if one.folder.exists() and not is_ours:
        raise SetupError(f"{one.folder} is another project now. Move it away first. Nothing was removed.")
    shown = "--format=%(refname:lstrip=2)%00%(worktreepath)"
    for line in os.fsdecode(git(root, "for-each-ref", shown, one.branch_ref, one.starting_ref)).splitlines():
        branch, _, folder = line.partition("\0")
        if folder and not is_same_folder(Path(folder), one.folder):
            raise SetupError(f"{branch} is open in {folder}. Go to another branch there first. Nothing was removed.")


# Making and taking away


def make(root: Path, one: TryOut, plan: bytes | None) -> None:
    is_made = False
    try:
        # All or none, and never over one that is there
        refs, commit = (one.mark, one.branch_ref, one.starting_ref), find_commit(root, "HEAD")
        asked = "".join(f"create {ref} {commit}\n" for ref in refs)
        git(root, *QUIETLY, "update-ref", "--stdin", stdin=asked.encode())
        one.folder.mkdir()  # by ourselves, so that a folder of somebody else is never taken for ours
        is_made = True
        git(root, *QUIETLY, "worktree", "add", "--quiet", str(one.folder), one.branch)
        put_files(one.folder)
        commit_setup(one.folder)
        if plan is not None:
            open_work_folder(one.folder)
            one.plan.write_bytes(plan)
        setup = find_commit(one.folder, "HEAD")
        git(root, *QUIETLY, "update-ref", one.mark, setup, commit)
    except (OSError, SetupError, KeyboardInterrupt) as problem:
        left = clear_up(root, one, is_made)
        is_refused = isinstance(problem, OSError) and problem.errno in REFUSED
        sandbox = " Agents: that folder is outside the project, so a sandbox can be what refused it."
        raise SetupError(
            f"no try-out was started in {one.folder}: {explain(problem)}. {left}{sandbox if is_refused else ''}"
        ) from None
    except BaseException:  # a mistake in here, which has to show where it is
        clear_up(root, one, is_made)
        raise


def commit_setup(folder: Path) -> None:
    work = folder / WORK
    paths = [path for path in sorted((folder / HOME).rglob("*")) if path.is_file() and work not in path.parents]
    rules = find_rules(folder).resolve()  # which can be a link to another file
    if rules.is_file() and folder.resolve() in rules.parents:
        paths.append(folder / rules.relative_to(folder.resolve()))
    names = "".join(f"{path.relative_to(folder).as_posix()}\0" for path in paths)
    # By name, because git add leaves out what the project ignores.
    git(folder, *QUIETLY, "update-index", "--add", "-z", "--stdin", stdin=os.fsencode(names))
    git(folder, *QUIETLY, "commit", "--quiet", "-m", "Set home-keeper up, as a try-out")


def clear_up(root: Path, one: TryOut, is_made: bool) -> str:
    """
    After a start that didn't get to its end. Says what is left.
    """
    try:
        if is_made:
            take_away(root, one)
        else:
            delete_names(root, one)
    except (OSError, SetupError, KeyboardInterrupt) as problem:
        return f"Not all of it could be taken away again: {explain(problem)}. For the rest: {COMMAND} remove"
    return NOTHING_LEFT


def take_away(root: Path, one: TryOut, but_start: bool = False) -> None:
    """
    Whatever is there of it.
    """
    is_known = any(is_same_folder(folder, one.folder) for folder in find_worktrees(root)[1:])
    if one.folder.is_dir() and has_lost_git(one.folder):
        shutil.rmtree(one.folder)  # which Git refuses, or forgot when it couldn't delete all of it
    if is_known:
        # Twice, for the lock that is left when Git is killed while it makes a folder.
        git(root, *QUIETLY, "worktree", "remove", "--force", "--force", str(one.folder))
    if os.path.lexists(one.folder):
        raise SetupError(f"{one.folder} is still there, and Git doesn't know it")
    delete_names(root, one, but_start)


def delete_names(root: Path, one: TryOut, but_start: bool = False) -> None:
    """
    The mark goes last, so that a removal that is stopped can be finished. Without it, the branches aren't ours.
    """
    if find_commit(root, one.mark):
        for branch, ref in ((one.starting_point, one.starting_ref), (one.branch, one.branch_ref)):
            if find_commit(root, ref) and not (but_start and ref == one.starting_ref):
                git(root, *QUIETLY, "branch", "--quiet", "-D", branch)
        git(root, *QUIETLY, "update-ref", "-d", one.mark)
    for name in LEFT_BY_GIT:
        with suppress(OSError):  # one that isn't there, or isn't empty
            (find_shared_git_folder(root) / name).rmdir()


def explain(problem: BaseException) -> str:
    return "it was stopped" if isinstance(problem, KeyboardInterrupt) else put_in_one_line(str(problem))
