"""
Puts this version of home-keeper in a project, also in the place of an older copy.
"""

from __future__ import annotations

import shlex
import shutil
from contextlib import suppress
from pathlib import Path
from typing import NamedTuple

from keeper.about import explain
from keeper.cleanup import find_days_kept, is_in_last_commit, keep_copy
from keeper.copy_state import NEXT, PARTS, PUT_IN, Copy, State, is_between, look_at_copy
from keeper.errors import SetupError
from keeper.files import insist, open_work_folder, take_turn
from keeper.git import find_changed_files, find_root, git, has_a_commit, split_names
from keeper.settings import HOME, MODULES, OWN_COMMAND, STARTER, WORK
from keeper.trial import try_copy
from keeper.version import LIST, name_version, read_own_files, read_own_version, write_list
from keeper.wording import count_as, name_files

STAYS = (State.LINK, State.OWN, State.NEWER, State.SAME)
YES_TO_CHANGED = "--replace-changed"


class Outcome(NamedTuple):
    said: str  # one line for the person
    is_new: bool = False  # whether there is a new copy now
    needs_a_yes: bool = False  # somebody changed the old one, so it stays until the person says yes


def renew(folder: str, replaces_changed: bool) -> int:
    """
    What this ends with can't change any more: home_keeper.py says why.
    """
    root = find_root(folder)
    if look_at_copy(root).state == State.NONE:
        raise SetupError(
            f"there is no copy of home-keeper in {root}. Put one there with: home_keeper.py install {root}"
        )
    outcome = put_copy(root, replaces_changed)
    print(outcome.said)
    return 1 if outcome.needs_a_yes else 0


def put_copy(root: Path, replaces_changed: bool = False) -> Outcome:
    """
    When it can't be done, the old one is as it was, and the error says so. Killed at any moment it leaves a copy that
    works, and the next one finishes it.
    """
    copy = look_at_copy(root)
    if copy.state in (State.LINK, State.OWN):  # not even a lock in there
        return Outcome(f"{explain(root, copy)} Nothing was copied.")
    try:
        with take_turn(open_work_folder(root) / "renewing", wait=True):
            if copy.state != State.NONE and look_at_copy(root).state == State.NONE:
                raise SetupError("it was taken out of the project at that moment, so it stays out")
            return put_copy_in_turn(root, replaces_changed)
    except (OSError, SetupError) as problem:
        old = "" if look_at_copy(root).state == State.NONE else " The old one is as it was."
        raise SetupError(f"no new copy in {root / HOME}: {' '.join(str(problem).split()).rstrip('.')}.{old}") from None


def put_copy_in_turn(root: Path, replaces_changed: bool) -> Outcome:
    home = root / HOME
    modules, waiting = home / MODULES.name, home / NEXT
    if is_between(home):
        insist(lambda: (waiting / MODULES.name).rename(modules))
    copy = look_at_copy(root)
    if copy.state == State.CHANGED and not replaces_changed:
        yes = f"After the person's yes to losing exactly that: renew {shlex.quote(str(root))} {YES_TO_CHANGED}"
        return Outcome(f"{explain(root, copy)} Nothing was copied. {yes}", needs_a_yes=True)
    if copy.state in STAYS:
        shutil.rmtree(waiting, ignore_errors=True)
        return Outcome(f"{explain(root, copy)} Nothing was copied.")
    kept = keep_changes(root, copy)
    shutil.rmtree(waiting, ignore_errors=True)
    try:
        make_whole_copy(waiting, home / STARTER.name)
        try_copy(waiting / STARTER.name, root)
        take_the_place(home, waiting)
    finally:
        shutil.rmtree(waiting, ignore_errors=True)
    remember_what_was_put_in(root)
    return Outcome(f"{explain_new(home, copy)}{kept}{explain_way_back(root, copy)}", is_new=True)


def explain_new(home: Path, copy: Copy) -> str:
    now = name_version(read_own_version())
    if copy.state == State.NONE:
        return f"Copied into {home}, {now}."
    if copy.state == State.DAMAGED:
        return f"Repaired the copy of home-keeper in {home}, {now}. The change is there to commit."
    was = name_version(copy.version)
    return f"The copy of home-keeper in {home} is {now} now. It was {was}. The change is there to commit."


def remember_what_was_put_in(root: Path) -> None:
    """
    So that an undo is seen as one, also when nobody committed the new copy.
    """
    with suppress(OSError):  # the new copy is there already, and works without it
        shutil.copyfile(root / HOME / MODULES.name / LIST, root / WORK / PUT_IN)


def explain_way_back(root: Path, copy: Copy) -> str:
    """
    A pull or a switch that brings a copy too is refused for as long as this one isn't committed.
    """
    in_git = split_names(git(root, "ls-tree", "-z", "--name-only", "HEAD", "--", *PARTS)) if has_a_commit(root) else []
    if copy.state == State.NONE or not in_git:
        return ""
    return (
        " If it is in the way of a pull or a switch, this puts the old one back:"
        f" git checkout HEAD -- {' '.join(in_git)} && git clean -fdq {PARTS[1]}"
    )


def keep_changes(root: Path, copy: Copy) -> str:
    """
    What Git doesn't have. A copy from before there were versions can't say what was changed in it, but Git can.
    """
    changed = [path for path in copy.changed if (root / path).is_file()]
    if not copy.version and copy.state != State.NONE:
        parts = (f"{HOME}/{STARTER.name}", f"{HOME}/{MODULES.name}/")
        changed = [
            path
            for path, how in find_changed_files(root).items()
            if path.startswith(parts) and "M" in how and (root / path).is_file()
        ]
    changed = [path for path in changed if not (has_a_commit(root) and is_in_last_commit(root, path))]
    if not changed:
        return ""
    days = find_days_kept(root)
    if not days:
        raise SetupError(
            f"Commit {name_files(changed)} first, because sweep.keep_cleaned_days is 0 and Git has no copy"
        )
    for path in changed:
        keep_copy(root, path, is_removed=False)
    return (
        f" Git had no copy of {name_files(changed)} as it was, so one is kept for {count_as(days, 'day')}:"
        f" {OWN_COMMAND} undo"
    )


def make_whole_copy(waiting: Path, starter: Path) -> None:
    """
    Its list of files comes last, so a copy that has one is whole.
    """
    files = read_own_files()
    waiting.mkdir(parents=True)
    (waiting / ".gitignore").write_text("*\n", encoding="utf-8")
    for path, content in files.items():
        (waiting / path).parent.mkdir(parents=True, exist_ok=True)
        (waiting / path).write_bytes(content)
    if starter.exists():
        shutil.copymode(starter, waiting / STARTER.name)
    if read_own_files() != files:
        raise SetupError("the version that it comes from was replaced at that moment")
    (waiting / MODULES.name / LIST).write_bytes(write_list(files))


def take_the_place(home: Path, waiting: Path) -> None:
    """
    The start file goes first. It finds the modules in the waiting place for as long as they aren't in their own, so
    there is a copy that works after each of these steps.
    """
    starter, modules, new = home / STARTER.name, home / MODULES.name, waiting / MODULES.name
    before, old, first = waiting / "before.py", waiting / "old", waiting / "first.py"
    shutil.copy2(waiting / STARTER.name, first)
    if starter.exists():
        shutil.copy2(starter, before)
    try:
        insist(lambda: first.replace(starter))
        if modules.exists():
            insist(lambda: modules.rename(old))
        insist(lambda: new.rename(modules))
    except BaseException:  # also when the person stops it
        if not new.exists():
            modules.rename(new)
        if old.exists():
            old.rename(modules)
        if before.exists():
            before.replace(starter)
        elif not first.exists():
            starter.unlink()
        raise
