"""
Finds everything that home-keeper put into a project, with for each part how to take it out.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from functools import partial
from pathlib import Path
from typing import NamedTuple

from keeper.copy_state import NEXT, NO_CHANGE
from keeper.errors import SetupError
from keeper.files import insist, open_work_folder, take_turn
from keeper.git import (
    find_in_git_folder,
    find_main_folder,
    find_shared_git_folder,
    find_worktrees,
    git,
    read_setting,
    split_names,
)
from keeper.git_hooks import HOOKS, take_out
from keeper.install import KEEP_OUT, take_keep_out
from keeper.marks import SECRET
from keeper.model_yes import YES_TO_A_MODEL
from keeper.names import NAMES_SETTING
from keeper.settings import CONFIG, HOME, LOADED_WITHOUT_A_LINK, MODULES, STARTER, WORK
from keeper.skills import SKIPPED
from keeper.try_out_place import find_try_out
from keeper.uninstall_loss import Kept, find_kept, find_uncommitted
from keeper.wording import count_as, name_files
from keeper.write_hooks import HOOK_FILES, open_settings, take_out_hooks, write_settings

OWN_PARTS = (STARTER.name, MODULES.name, Path(CONFIG).name, Path(WORK).name, NEXT, *NO_CHANGE)
OWN_SKILL = re.compile(r"(?:.*?/)?skills/home-[^/]+(?=/)")
START_OF_KEEP_OUT = KEEP_OUT.partition(".")[0]
CHANGED = "somebody changed home-keeper's part, so it stays. Take it out by hand: without home-keeper it can stop"


class Step(NamedTuple):
    what: str
    do: Callable[[], None]


class Plan(NamedTuple):
    """
    The one list for what is shown and for what is done.
    """

    goes: list[Step]
    stays: list[str]
    kept: list[Kept]  # nowhere else, so it needs a yes of its own
    here: int  # how many files only this computer has


def make_plan(root: Path, loses_changes: bool, env: Mapping[str, str]) -> Plan:
    """
    The hooks go first and the copy last: a hook without its copy can stop an agent, and a copy without hooks does
    nothing.
    """
    own, main = root.resolve(), find_main_folder(root)
    others = find_other_copies(own)
    goes, stays = find_agent_hooks(own, env)
    more, left, shared = find_git_hooks(own)
    goes += more
    stays += left
    more, left = find_rules_line(own)
    goes += more
    stays += left
    shared += find_git_settings(own)
    folders = [folder for folder in dict.fromkeys((own, main)) if (folder / HOME).is_dir()]
    if others:
        folders = [folder for folder in folders if folder != main]
        stays += explain_others(own, others, [*(step.what for step in shared), f"{main / WORK}: what is kept there"])
    else:
        goes += shared
    kept = [*(one for folder in folders for one in find_kept(folder)), *find_uncommitted(own)]
    but = set() if loses_changes else {file for one in kept for file in one.files}
    key = find_shared_git_folder(own) / SECRET
    if key.exists() and not others:
        if any(file.parent.name in ("fine", "waiting") for file in but):
            stays.append(f"{key}: without it, nothing can read what the person said is fine")
        else:
            goes.append(Step(f"{key}: a key that only home-keeper uses", key.unlink))
    strange = {file for file in (own / HOME).glob("*") if file.name not in OWN_PARTS}
    stays += [f"{HOME}/{file.name}: home-keeper didn't put it there" for file in sorted(strange)]
    but |= strange | (set() if own in folders else {own / WORK})
    if any(is_left(file, but) for file in (own / HOME).glob("*")):
        goes.append(Step(f"{HOME}: home-keeper itself, its settings and what it kept", partial(clear, own, HOME, but)))
    if own != main and main in folders and any(is_left(file, but) for file in (main / WORK).glob("*")):
        goes.append(Step(f"{main / WORK}: what home-keeper kept", partial(clear, main, WORK, but)))
    stays += find_mentions(own)
    if read_setting(own, "--get", NAMES_SETTING):
        stays.append(f"the list of private names, and its place in Git's settings: {NAMES_SETTING}")
    here = [file for folder in folders for file in (folder / WORK).rglob("*") if file.is_file()]
    return Plan(goes, stays, kept, len([file for file in here if file.name != ".gitignore"]))


def find_other_copies(root: Path) -> list[Path]:
    """
    The other folders of this project with a copy. Git's hooks, its settings and what is kept are for them too.
    """
    return [folder for folder in find_worktrees(root) if folder != root and (folder / HOME / STARTER.name).exists()]


def explain_others(root: Path, others: list[Path], shared: list[str]) -> list[str]:
    where = name_files(str(folder) for folder in others)
    stays = [f"{what}. The copy in {where} needs it too" for what in shared]
    one = find_try_out(root)
    if one and one.folder.resolve() in others:
        stays.append(f"the try-out in {one.folder}. Take that away first: home_keeper.py try-out remove")
    return stays


def is_left(path: Path, but: set[Path]) -> bool:
    """
    Whether there is something in it to take out. The note for Git in the work folder counts only when it is alone.
    """
    if path in but:
        return False
    if path.is_dir() and not path.is_symlink():
        parts = [part for part in path.iterdir() if part.name != ".gitignore"]
        return any(is_left(part, but) for part in parts) if parts else True
    return True


def find_agent_hooks(root: Path, env: Mapping[str, str]) -> tuple[list[Step], list[str]]:
    goes, stays = [], []
    for tool, name in HOOK_FILES.items():
        try:
            file, before, settings = open_settings(root, tool, env)
        except SetupError as problem:
            stays.append(f"the hooks in {name}, if there are any: {problem}")
            continue
        gone, left = take_out_hooks(settings)
        if gone:
            does = partial(write_settings, file, settings, before) if settings else partial(remove_file, file)
            goes.append(Step(f"{name}: {count_as(len(gone), 'hook')} of home-keeper", does))
        if left:
            stays.append(f"{name}, the hook on {name_files(left)}: {CHANGED} your agent")
    return goes, stays


def find_rules_line(root: Path) -> tuple[list[Step], list[str]]:
    goes, stays = [], []
    files = {(root / name).resolve(): name for name in reversed(LOADED_WITHOUT_A_LINK) if (root / name).is_file()}
    for file, name in files.items():
        if root not in file.parents:
            continue
        before = read(file)
        now = take_keep_out(before)
        if now != before:
            goes.append(Step(f"{name}: the line about private details", partial(rewrite, file, now)))
        elif START_OF_KEEP_OUT in before:
            stays.append(f"{name}: the line about private details, because somebody changed it")
    return goes, stays


def find_git_hooks(root: Path) -> tuple[list[Step], list[str], list[Step]]:
    """
    Those of this folder alone, what stays, and those that all folders of the project share.
    """
    goes, stays, shared = [], [], []
    for file in find_hook_files(root):
        before = read(file)
        now = take_out(before)
        place = file.resolve()
        is_git = find_shared_git_folder(root) in place.parents
        if now != before:
            step = Step(f"{file}: {'only its own line' if now else 'all of it'}", partial(rewrite, file, now))
            if file.is_symlink():
                stays.append(f"{file}: it is a link to {place}. Take home-keeper's line out there by hand")
            elif is_git:
                shared.append(step)
            elif root in place.parents:
                goes.append(step)
            else:
                stays.append(f"{file}: that folder isn't only this project's. It does nothing without home-keeper")
        if "home_keeper.py" in now:
            stays.append(f"{file}: {CHANGED} a commit or a push")
    return goes, stays, shared


def find_hook_files(root: Path) -> list[Path]:
    """
    Where Git looks for them, and those that a hook manager keeps in the project under the same names.
    """
    names = [hook.name for hook in HOOKS]
    asked = ("ls-files", "-z", "--cached", "--others", "--exclude-standard", "--")
    kept = split_names(git(root, *asked, *(f":(glob)**/{name}" for name in names)))
    files = [*(find_in_git_folder(root, f"hooks/{name}") for name in names), *(root / path for path in kept)]
    return [file for file in dict.fromkeys(files) if file.is_file()]


def find_mentions(root: Path) -> list[str]:
    """
    What somebody else wrote and what would fail without home-keeper, such as the settings of a hook manager. The
    skills came in another way, so each of those is one line.
    """
    known = {*HOOK_FILES.values(), *(hook.name for hook in HOOKS)}
    try:
        found = git(root, "grep", "-lzF", "--untracked", "-e", STARTER.name, "--", f":(exclude){HOME}")
    except SetupError:  # which is also what Git says when no file has it
        return []
    skills, others = {}, []
    for path in split_names(found):
        skill = OWN_SKILL.match(path)
        if skill:
            skills[f"{skill[0]}: a skill of home-keeper. To take it out: npx skills remove"] = None
        elif path not in known and Path(path).name not in known:
            others.append(f"{path}: it names {STARTER.name}, which is gone then. See if something there starts it")
    return [*others, *skills]


def find_git_settings(root: Path) -> list[Step]:
    names = [name for name in (YES_TO_A_MODEL, SKIPPED) if read_setting(root, "--local", "--get-all", name)]
    return [Step(f"{name} in Git's settings", partial(forget_setting, root, name)) for name in names]


# What the steps do


def read(file: Path) -> str:
    """
    With its own line ends, and with letters that aren't UTF-8 as they are.
    """
    return file.read_bytes().decode(errors="surrogateescape")


def rewrite(file: Path, text: str) -> None:
    if text:
        file.write_bytes(text.encode(errors="surrogateescape"))
    else:
        file.unlink()


def forget_setting(root: Path, name: str) -> None:
    git(root, "config", "--local", "--unset-all", name)


def remove_file(file: Path) -> None:
    file.unlink()
    remove_if_empty(file.parent)


def remove_if_empty(folder: Path) -> None:
    if folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()


def clear(root: Path, part: str, but: Iterable[Path]) -> None:
    """
    In its turn, because a newer copy can be on its way in. That one looks again after it waited, and stays out.
    """
    turn = open_work_folder(root) / "renewing"
    with take_turn(turn, wait=True):
        remove_all(root / part, {*but, turn})
    remove_all(root / part, set(but))
    remove_if_empty(root / HOME)


def remove_all(folder: Path, but: set[Path]) -> None:
    """
    All but these files and folders. The script goes last, so that it can be run again after a stop.
    """
    last = (MODULES.name, STARTER.name)
    for path in sorted(folder.iterdir(), key=lambda path: last.index(path.name) if path.name in last else -1):
        if path in but:
            continue
        if path.is_dir() and not path.is_symlink():
            remove_all(path, but)
        elif path.name != ".gitignore" or not any(folder in one.parents for one in but):
            insist(path.unlink)
    remove_if_empty(folder)
