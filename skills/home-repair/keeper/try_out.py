"""
Starts a try-out in a folder of its own, says how far it is, and removes it again.
"""

from __future__ import annotations

import datetime
import os
import shutil
from collections.abc import Generator, Mapping
from contextlib import contextmanager, nullcontext, suppress
from pathlib import Path

from keeper.errors import SetupError
from keeper.files import take_turn
from keeper.git import (
    find_changed_files,
    find_commit,
    find_root,
    find_shared_git_folder,
    find_worktrees,
    git,
    split_names,
)
from keeper.install import find_rules, put_files
from keeper.own_project import refuse_in_own_worktree
from keeper.settings import CONFIG, HOME, STARTER, WORK
from keeper.try_out_place import HEADS, TryOut, find_try_out, name_try_out
from keeper.wording import count_as

COMMAND = "home_keeper.py try-out"
MOST_SHOWN = 20
KEPT = ("cleaned", "handoffs", "fine")  # of its work folder: files that were taken away, handoffs and each yes
EVERYTHING = "everything in that folder, because Git can't say what changed in it"
NOTHING_LEFT = "Nothing of it is left, and your own folder is as it was."
# With one of these, Git works on the folder that it names, whichever folder it is asked about.
SENT_ELSEWHERE = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR")
# For each command that changes something: no hook of the project runs, no clean-up of its history starts, and Git
# doesn't write in the project's settings that its folders are linked in another way.
QUIETLY = (
    *("-c", "core.hooksPath=/dev/null"),
    *("-c", "gc.auto=0"),
    *("-c", "maintenance.auto=false"),
    *("-c", "worktree.useRelativePaths=false"),
)


def show_try_out(root: Path, env: Mapping[str, str]) -> int:
    refuse_when_sent_elsewhere(env)
    one = find_try_out(root)
    if one:
        tell_about(root, one)
        print(f"To take it away again: {COMMAND} remove")
    else:
        tell_there_is_none()
    return 0


def start_try_out(root: Path, env: Mapping[str, str]) -> int:
    refuse_when_sent_elsewhere(env)
    refuse_in_own_worktree(root)
    with take_the_only_turn(root):
        one = find_try_out(root)
        if one:
            print("There is a try-out here already, so no new one was started.")
            tell_about(root, one)
            return 0
        branch = insist_it_can_start(root)
        one = name_try_out(root, datetime.date.today().isoformat())
        make(root, one)
    print("Started a try-out of home-keeper. Your own folder, your branch and every hook are as they were.")
    tell_parts(root, one)
    print(f"The starting point is {branch} as it was at its last commit.")
    left_out = sorted(find_changed_files(root))
    if left_out:
        print(f"Not part of the try-out, because it isn't committed here ({count_as(len(left_out), 'file')}):")
        print_some(left_out)
    print(f"To see how far it is: {COMMAND}. To take it away again: {COMMAND} remove")
    return 0


def remove_try_out(root: Path, applies: bool, loses_changes: bool, env: Mapping[str, str]) -> int:
    refuse_when_sent_elsewhere(env)
    with take_the_only_turn(root) if applies else nullcontext():
        one = find_try_out(root)
        if not one:
            tell_there_is_none()
            return 0
        if applies:
            insist_it_can_go(root, one)
        only_here = find_only_here(root, one)
        print("This goes when the try-out is removed:")
        tell_parts(root, one)
        if only_here:
            print("With it goes this, which is nowhere else:")
            print_some(only_here)
        if not applies or (only_here and not loses_changes):
            more = " --lose-changes" if only_here else ""
            print(f"Nothing was removed. After the person's yes to all of that: {COMMAND} remove --apply{more}")
            return 1 if applies else 0
        try:
            take_away(root, one)
        except (OSError, SetupError) as problem:
            raise SetupError(
                f"not all of the try-out could be removed: {in_one_line(problem)}. "
                f"What is left can still be removed: {COMMAND} remove"
            ) from None
    print("The try-out is removed. Your own folder, your branch and every hook are as they were.")
    return 0


# Before anything is made or removed


def refuse_when_sent_elsewhere(env: Mapping[str, str]) -> None:
    found = [name for name in SENT_ELSEWHERE if name in env]
    if found:
        raise SetupError(
            f"{', '.join(found)} is set here, which can send Git to your own folder instead of the separate one. "
            "Run this in a terminal without it."
        )


@contextmanager
def take_the_only_turn(root: Path) -> Generator[None]:
    """
    One start or removal at a time in a project. The lock is on a file that Git always has, so nothing is left behind.
    """
    try:
        with take_turn(find_shared_git_folder(root) / "HEAD", wait=False) as turn:
            if not turn:
                raise SetupError("another try-out is being started or removed here. Wait until that is done.")
            yield
    except OSError as problem:
        raise SetupError(f"Git's folder can't be changed from here: {in_one_line(problem)}") from None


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
    if root.resolve() == one.folder.resolve():
        own = find_worktrees(root)[0]
        named = f", {own}," if (own / ".git").exists() else ""
        raise SetupError(f"this is the folder of the try-out itself. Go to your own folder{named} and remove it there.")
    is_ours = has_lost_git(one.folder) or find_shared_git_folder(one.folder) == find_shared_git_folder(root)
    if one.folder.exists() and not is_ours:
        raise SetupError(f"{one.folder} is another project now. Move it away first. Nothing was removed.")
    listed = git(root, "for-each-ref", "--format=%(refname:lstrip=2)%00%(worktreepath)", *name_refs(one))
    for line in os.fsdecode(listed).splitlines():
        branch, _, folder = line.partition("\0")
        if folder and Path(folder).resolve() != one.folder.resolve():
            raise SetupError(f"{branch} is open in {folder}. Go to another branch there first. Nothing was removed.")


# Making and taking away


def make(root: Path, one: TryOut) -> None:
    commit = find_commit(root, "HEAD")
    # Both or neither, and never over one that is there. Its own branch comes first: see find_try_out.
    asked = "".join(f"create {ref} {commit}\n" for ref in name_refs(one))
    try:
        git(root, *QUIETLY, "update-ref", "--stdin", stdin=asked.encode())
    except SetupError as problem:
        raise SetupError(f"no try-out was started: {in_one_line(problem)}. {NOTHING_LEFT}") from None
    is_made = False
    try:
        one.folder.mkdir()  # by ourselves, so that a folder of somebody else is never taken for ours
        is_made = True
        git(root, *QUIETLY, "worktree", "add", "--quiet", str(one.folder), one.branch)
        put_files(one.folder)
        commit_files(one.folder)
    except BaseException as problem:  # also when the person stops it
        why = "it was stopped" if isinstance(problem, KeyboardInterrupt) else in_one_line(problem)
        try:
            take_away(root, one) if is_made else delete_branches(root, one)
        except (OSError, SetupError) as more:
            left = f"Not all of it could be taken away again: {in_one_line(more)}. For the rest: {COMMAND} remove"
        else:
            left = NOTHING_LEFT
        raise SetupError(
            f"no try-out was started in {one.folder}: {why}. {left} "
            "Agents: that folder is outside the project, so a sandbox can be what refused it."
        ) from None


def commit_files(folder: Path) -> None:
    work = folder / WORK
    paths = [path for path in sorted((folder / HOME).rglob("*")) if path.is_file() and work not in path.parents]
    rules = find_rules(folder).resolve()  # which can be a link to another file
    if rules.is_file() and folder.resolve() in rules.parents:
        paths.append(folder / rules.relative_to(folder.resolve()))
    names = "".join(f"{path.relative_to(folder).as_posix()}\0" for path in paths)
    # By name, because git add leaves out what the project ignores.
    git(folder, *QUIETLY, "update-index", "--add", "-z", "--stdin", stdin=os.fsencode(names))
    git(folder, *QUIETLY, "commit", "--quiet", "-m", "Set home-keeper up, as a try-out")


def take_away(root: Path, one: TryOut) -> None:
    """
    Whatever is there of it. Its own branch goes last: see find_try_out.
    """
    is_known = one.folder.resolve() in find_worktrees(root)[1:]
    if one.folder.is_dir() and has_lost_git(one.folder):
        shutil.rmtree(one.folder)  # which Git refuses, or forgot when it couldn't delete all of it
    if is_known:
        # Twice, for the lock that is left when Git is killed while it makes a folder.
        git(root, *QUIETLY, "worktree", "remove", "--force", "--force", str(one.folder))
    with suppress(OSError):  # an empty folder of Git's own, which it can leave behind
        (find_shared_git_folder(root) / "worktrees").rmdir()
    if os.path.lexists(one.folder):
        raise SetupError(f"{one.folder} is still there, and Git doesn't know it")
    delete_branches(root, one)


def delete_branches(root: Path, one: TryOut) -> None:
    for branch in (one.starting_point, one.branch):
        if find_commit(root, f"{HEADS}{branch}"):
            git(root, *QUIETLY, "branch", "--quiet", "-D", branch)


def name_refs(one: TryOut) -> list[str]:
    return [f"{HEADS}{one.branch}", f"{HEADS}{one.starting_point}"]


# What is there


def find_only_here(root: Path, one: TryOut) -> list[str]:
    """
    What would be gone for good, besides the commits of its own branch.
    """
    found = find_unsaved(one.folder) if one.folder.exists() else []
    if all(find_commit(root, ref) for ref in name_refs(one)):
        ahead = int(git(root, "rev-list", "--count", f"{HEADS}{one.branch}..{HEADS}{one.starting_point}"))
        if ahead:
            found.append(f"{count_as(ahead, 'commit')} on {one.starting_point}, made after the start")
    return found


def has_lost_git(folder: Path) -> bool:
    """
    Its own link to Git is gone or leads nowhere. Git can then answer about another project around it.
    """
    try:
        return find_root(folder).resolve() != folder.resolve()
    except SetupError:
        return True


def find_unsaved(folder: Path) -> list[str]:
    try:
        if has_lost_git(folder):
            return [EVERYTHING] if any(folder.iterdir()) else []
        loose = int(git(folder, "rev-list", "--count", "HEAD", "--not", "--branches", "--tags", "--remotes"))
        ignored = ("ls-files", "--others", "--ignored", "--exclude-standard", "--directory", "-z")
        paths = [*find_changed_files(folder), *split_names(git(folder, *ignored))]
    except (OSError, SetupError):
        return [EVERYTHING]
    loose_ends = [f"{count_as(loose, 'commit')} on no branch"] if loose else []
    kept = [file for part in KEPT for file in (folder / WORK / part).glob("*") if file.is_file()]
    if kept:
        loose_ends.append(f"what home-keeper kept there itself, in {WORK}: {count_as(len(kept), 'file')}")
    found = sorted({path for path in paths if not f"{path}/".startswith(f"{WORK}/")})
    return [*found, *loose_ends]


def tell_there_is_none() -> None:
    print(f"There is no try-out here. To start one, in a folder of its own: {COMMAND} start")


def tell_about(root: Path, one: TryOut) -> None:
    tell_parts(root, one)
    if not one.is_set_up:
        print("It was stopped while it was being made. Remove it, and start again.")
        return
    print("home-keeper is set up in it.")
    if find_commit(root, f"{HEADS}{one.starting_point}"):
        between = f"{HEADS}{one.starting_point}..{HEADS}{one.branch}"
        said = git(root, "log", "--first-parent", "--reverse", "--format=%s", between).decode(errors="replace")
        print("Its commits so far:")
        print_some(said.splitlines())
    unsaved = find_unsaved(one.folder) if one.folder.exists() else []
    if unsaved:
        print("Not committed in it yet:")
        print_some(unsaved)


def tell_parts(root: Path, one: TryOut) -> None:
    has_start = find_commit(root, f"{HEADS}{one.starting_point}")
    print(f"  folder: {one.folder}{'' if one.folder.exists() else ' (this folder is gone)'}")
    print(f"  branch: {one.branch}")
    print(f"  starting point: {one.starting_point}{'' if has_start else ' (this branch is gone)'}")


def print_some(lines: list[str]) -> None:
    for line in lines[:MOST_SHOWN]:
        print(f"  - {line}")
    if len(lines) > MOST_SHOWN:
        print(f"  - and {len(lines) - MOST_SHOWN} more")


def in_one_line(problem: BaseException) -> str:
    return " ".join(str(problem).split()).rstrip(".")
