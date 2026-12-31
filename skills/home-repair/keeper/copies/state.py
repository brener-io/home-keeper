"""
Judges the copy in a project: is it older than this version, changed by somebody, damaged, or no copy but a link.
"""

from __future__ import annotations

import os
from enum import Enum, auto
from pathlib import Path
from typing import NamedTuple

from keeper.copies.version import LIST, find_own_files, hash_text, read_list, read_own_version, read_version
from keeper.git import A_LINK, git, split_names
from keeper.settings import HOME, MODULES, STARTER, WORK

PUT_IN = "put-in.json"  # in the work folder: the list of files of the last copy that was put in here
NEXT = "next"  # in the project's folder: where a new copy waits. The start file looks there too
PARTS = (f"{HOME}/{STARTER.name}", f"{HOME}/{MODULES.name}")
NO_CHANGE = ("__pycache__", ".DS_Store")  # what computers put in any folder


class State(Enum):
    NONE = auto()
    LINK = auto()
    OWN = auto()
    NEWER = auto()
    CHANGED = auto()
    OLDER = auto()
    DAMAGED = auto()  # a file is gone, and nothing else
    SAME = auto()


class Copy(NamedTuple):
    state: State
    version: int = 0  # 0 is from before there were versions
    changed: tuple[str, ...] = ()  # paths in the project
    link: str = ""


def look_at_copy(root: Path) -> Copy:
    home = root / HOME
    starter, modules, waiting = home / STARTER.name, home / MODULES.name, home / NEXT / MODULES.name
    link = find_link(root)
    if link:
        return Copy(State.LINK, link=link)
    if is_between(home):
        modules = waiting
    if not starter.exists() and not modules.exists():
        return Copy(State.NONE)
    listed = read_list(modules / LIST)
    here = hash_files(starter, modules)
    if not listed and has_new_start(home):  # the start file is new already, and the modules aren't
        version, changed, is_whole = 0, [], True
    elif not listed:
        version = read_version(starter) or 0
        is_list_gone = version > 0 and modules.exists()
        changed, is_whole = [f"{MODULES.name}/{LIST}"] if is_list_gone else [], not version
    else:
        # What came with a newer version is nobody's change: an undo in Git leaves it behind, and so does a renewal
        # that was stopped.
        came = [listed.files]
        came += [other.files for other in (read_list(waiting / LIST), read_list(root / WORK / PUT_IN)) if other]
        if starter.resolve() != STARTER:
            came.append({path: hash_file(file) for path, file in find_own_files().items()})
        changed = [path for path, now in here.items() if all(files.get(path) != now for files in came)]
        version, is_whole = listed.version, listed.files.keys() <= here.keys()
    if starter.resolve() == STARTER:
        state = State.OWN
    elif version > read_own_version():
        state = State.NEWER
    elif changed:
        state = State.CHANGED
    elif version < read_own_version():
        state = State.OLDER
    else:
        state = State.SAME if is_whole else State.DAMAGED
    return Copy(state, version, tuple(f"{HOME}/{path}" for path in changed))


def has_new_start(home: Path) -> bool:
    """
    Whether a renewal was stopped after its first step: the start file is the one that came with what waits.
    """
    half = read_list(home / NEXT / MODULES.name / LIST)
    return bool(half) and hash_file(home / STARTER.name) == half.files.get(STARTER.name)


def is_between(home: Path) -> bool:
    """
    Whether it was stopped right between the old modules and the new ones.
    """
    return not (home / MODULES.name).exists() and has_new_start(home)


def is_unfinished(home: Path) -> bool:
    """
    Whether it was stopped after its first step and before its last, which takes the old modules away.
    """
    return has_new_start(home) or (home / NEXT / "old").exists()


def find_link(root: Path) -> str:
    """
    Which part of the copy is a link, and to what. On some computers Git makes a file with the path in it instead.
    """
    link = find_link_on_disk(root)
    if link:
        return link
    for entry in split_names(git(root, "ls-files", "-z", "--stage", "--", *PARTS)):
        about, path = entry.split("\t", 1)
        if about.startswith(f"{A_LINK} "):
            return f"{root / path} is a link in Git"
    return ""


def find_link_on_disk(root: Path) -> str:
    for path in (HOME, *PARTS):
        is_copy = path != HOME or any((root / part).exists() for part in PARTS)
        if is_copy and (root / path).is_symlink():
            return f"{root / path} is a link to {os.readlink(root / path)}"
    return ""


def hash_files(starter: Path, modules: Path) -> dict[str, str]:
    found = {STARTER.name: hash_file(starter)} if starter.exists() else {}
    for path in sorted(modules.rglob("*")):
        inside = path.relative_to(modules)
        is_left_out = path.name == LIST or any(part in NO_CHANGE for part in inside.parts)
        if not is_left_out and (path.is_symlink() or not path.is_dir()):
            found[f"{MODULES.name}/{inside.as_posix()}"] = hash_file(path)
    return found


def hash_file(path: Path) -> str:
    try:
        return hash_text(path.read_bytes())
    except OSError:
        return ""  # it can't be read, so it isn't what came
