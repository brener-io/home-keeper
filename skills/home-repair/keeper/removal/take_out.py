"""
Takes home-keeper out of a project: all that it put there, and nothing that somebody else made.
"""

from __future__ import annotations

import shlex
from collections.abc import Mapping
from functools import partial
from pathlib import Path

from keeper.copies.state import find_link
from keeper.errors import SetupError
from keeper.git import git, has_a_commit, is_try_out, refuse_when_sent_elsewhere
from keeper.older_notes.back import bring_back
from keeper.older_notes.choose import OldNotes, find_old_notes
from keeper.older_notes.view import tell_choices, tell_old_notes, tell_that_they_can_still_come
from keeper.own_project import is_own_project
from keeper.removal.loss import Kept
from keeper.removal.plan import Plan, Step, make_plan
from keeper.settings import HOME, STARTER, WORK
from keeper.wording import count_as, name_files, print_some, put_in_one_line

COMMAND = "home_keeper.py uninstall"
OTHERS = (
    "Others on the project get this through Git, once it is committed and pushed. A commit check that Git has on their"
    " computers stays there, and does nothing without home-keeper's folder. Only its very first line, in a hook of"
    " their own, refuses every commit then: they take that line out by hand."
)


def uninstall(
    root: Path,
    applies: bool,
    loses_changes: bool,
    chosen: list[str] | None,
    shows_all: bool,
    env: Mapping[str, str],
) -> int:
    """
    Without a list of what is chosen, the notes from before a try-out stay out of it.
    """
    refuse_when_sent_elsewhere(env)
    refuse_where_it_belongs(root)
    plan = make_plan(root, loses_changes, env)
    old = find_old_notes(root, chosen or [])  # before the settings go, which remember them
    how = "" if shows_all else f"{COMMAND} --all"
    is_in = bool(plan.goes or plan.kept)
    if is_in:
        is_shared = is_in_git(root)
        tell_plan(root, plan, how)
        if is_shared:
            print(OTHERS)
    else:
        print(f"There is nothing of home-keeper to take out of {root}.")
        tell("This stays:", plan.stays)
    if old and (is_in or chosen is not None or not old.why_not):
        tell_old_notes(old, how)
    elif chosen is not None:
        print("There are no old notes to put back here, because no try-out was kept.")
    if not applies:
        if is_in or (old and (old.back or old.changed or old.separate)):
            tell_how(plan, old)
        return 0
    asked = old.back if old and chosen is not None else []
    notes = [Step(f"the old note {one.path or one.now}", partial(bring_back, root, one)) for one in asked]
    steps = [*plan.parts, *notes, *plan.folders]
    take_steps(steps, name_again(loses_changes, chosen))
    if steps:
        print("Done. Nothing was committed: git status shows what changed, for the person to commit.")
    if plan.kept and not loses_changes:
        tell_what_is_left(plan.kept)
    if chosen is None:
        tell_that_they_can_still_come(find_old_notes(root, []), f"{COMMAND} --apply --old-notes{name_script()}")
    return 0


def refuse_where_it_belongs(root: Path) -> None:
    if is_own_project(root):
        raise SetupError(f"nothing was taken out of {root}, because this is home-keeper's own project")
    link = find_link(root)
    if link:
        raise SetupError(f"nothing was taken out of {root}, because it has no copy of its own: {link}")
    if is_try_out(root):
        raise SetupError(
            f"nothing was taken out of {root}, because this is a try-out. From your own folder, this takes all of it"
            " away: home_keeper.py try-out remove"
        )


def is_in_git(root: Path) -> bool:
    return has_a_commit(root) and bool(git(root, "ls-tree", "--full-tree", "--name-only", "HEAD", "--", HOME))


def name_again(loses_changes: bool, chosen: list[str] | None) -> str:
    more = [] if chosen is None else ["--old-notes", *map(shlex.quote, chosen)]
    return " ".join([COMMAND, "--apply", *(["--lose-changes"] if loses_changes else []), *more])


def take_steps(steps: list[Step], again: str) -> None:
    for step in steps:
        try:
            step.do()
        except (OSError, SetupError, KeyboardInterrupt) as problem:
            why = "it was stopped" if isinstance(problem, KeyboardInterrupt) else put_in_one_line(str(problem))
            raise SetupError(
                f"not all of home-keeper was taken out. It stopped at {step.what}. The reason: {why}. When that is"
                f" solved, this takes out the rest: {again}. If home_keeper.py is gone here, use the one in"
                " the skill home-repair"
            ) from None


# What is told


def tell(title: str, lines: list[str]) -> None:
    if lines:
        print(title)
    for line in lines:
        print(f"  - {line}")


def tell_plan(root: Path, plan: Plan, how: str) -> None:
    print(f"Taking home-keeper out of {root}")
    if plan.here:
        what = "such as handoffs, kept copies and what it remembers"
        print(f"Only on this computer, in {WORK}: {count_as(plan.here, 'file')}, {what}.")
    if plan.kept:
        print("This is nowhere else, so it goes only after a yes of its own:")
    for one in plan.kept:
        print(f"  {one.what}{':' if one.names else ''}")
        print_some(one.names, how)
    tell("This goes:", [step.what for step in plan.goes])
    tell("This stays:", plan.stays)


def tell_how(plan: Plan, old: OldNotes | None) -> None:
    print(
        "Nothing was changed. Agents: show the person this whole list, and end your reply there. Only their answer to"
        " it is a yes: what they asked for earlier isn't. Leave what stays alone, the skills too."
    )
    if plan.goes:
        print(f"After the person's yes to what goes: {COMMAND} --apply")
    if plan.kept:
        print(f"After their yes to losing what is nowhere else too: {COMMAND} --apply --lose-changes")
    if old:
        tell_choices(old, COMMAND)


def tell_what_is_left(kept: list[Kept]) -> None:
    """
    The script that says this can be gone by now, when it was the project's own copy.
    """
    files = [file for one in kept for file in one.files]
    where = name_files(sorted({str(file.parent) for file in files}))
    print(f"What is nowhere else is still there: {count_as(len(files), 'file')} in {where}")
    script = name_script()
    print(
        f"After the person's yes to losing that: {COMMAND} --apply --lose-changes{script}"
        f"{', or delete them by hand' if script else ''}"
    )


def name_script() -> str:
    return "" if STARTER.exists() else ", with the home_keeper.py of the skill home-repair"
