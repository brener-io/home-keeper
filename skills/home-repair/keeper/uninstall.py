"""
Takes home-keeper out of a project: all that it put there, and nothing that somebody else made.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from keeper.copy_state import find_link
from keeper.errors import SetupError
from keeper.git import git, has_a_commit, is_try_out, refuse_when_sent_elsewhere
from keeper.own_project import is_own_project
from keeper.settings import HOME, STARTER, WORK
from keeper.uninstall_loss import Kept
from keeper.uninstall_plan import Plan, Step, make_plan
from keeper.wording import count_as, name_files, print_some, put_in_one_line

COMMAND = "home_keeper.py uninstall"
OTHERS = (
    "Others on the project get this through Git, once it is committed and pushed. A commit check that Git has on their"
    " computers stays there, and does nothing without home-keeper's folder."
)


def uninstall(root: Path, applies: bool, loses_changes: bool, shows_all: bool, env: Mapping[str, str]) -> int:
    refuse_when_sent_elsewhere(env)
    refuse_where_it_belongs(root)
    plan = make_plan(root, loses_changes, env)
    if not plan.goes and not plan.kept:
        print(f"There is nothing of home-keeper to take out of {root}.")
        tell("This stays:", plan.stays)
        return 0
    is_shared = is_in_git(root)
    tell_plan(root, plan, "" if shows_all else f"{COMMAND} --all")
    if is_shared:
        print(OTHERS)
    if not applies:
        tell_how(plan)
        return 0
    take_steps(plan.goes)
    if plan.goes:
        print("Done. Nothing was committed: git status shows what changed, for the person to commit.")
    if plan.kept and not loses_changes:
        tell_what_is_left(plan.kept)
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


def take_steps(steps: list[Step]) -> None:
    for step in steps:
        try:
            step.do()
        except (OSError, SetupError, KeyboardInterrupt) as problem:
            why = "it was stopped" if isinstance(problem, KeyboardInterrupt) else put_in_one_line(str(problem))
            raise SetupError(
                f"not all of home-keeper was taken out. It stopped at {step.what}. The reason: {why}. When that is"
                f" solved, this takes out the rest: {COMMAND} --apply. If home_keeper.py is gone here, use the one in"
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


def tell_how(plan: Plan) -> None:
    print(
        "Nothing was changed. Agents: show the person this whole list, and end your reply there. Only their answer to"
        " it is a yes: what they asked for earlier isn't. Leave what stays alone, the skills too."
    )
    if plan.goes:
        print(f"After the person's yes to what goes: {COMMAND} --apply")
    if plan.kept:
        print(f"After their yes to losing what is nowhere else too: {COMMAND} --apply --lose-changes")


def tell_what_is_left(kept: list[Kept]) -> None:
    """
    The script that says this can be gone by now, when it was the project's own copy.
    """
    files = [file for one in kept for file in one.files]
    where = name_files(sorted({str(file.parent) for file in files}))
    print(f"What is nowhere else is still there: {count_as(len(files), 'file')} in {where}")
    script = "" if STARTER.exists() else ", with the home_keeper.py of the skill home-repair, or delete them by hand"
    print(f"After the person's yes to losing that: {COMMAND} --apply --lose-changes{script}")
