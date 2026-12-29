"""
Which version of home-keeper a copy is, and whether it is still as that version came.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from contextlib import suppress
from enum import Enum, auto
from pathlib import Path
from typing import NamedTuple

from keeper.git import git, split_names
from keeper.settings import HOME, MODULES, STARTER

# In the folder of modules, so it comes and goes with them: the version, and a hash of each file that came with it.
PROMISE = "copied.json"
NEXT = "next"  # in the project's folder: where a new copy waits. The start file looks there too
LINE = re.compile(rb"^VERSION = (\d+)\s*$", re.MULTILINE)
NO_CHANGE = ("__pycache__", ".DS_Store")  # what computers put in any folder

Files = dict[str, bytes]  # path from the folder of the start file -> what is in it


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


class Promise(NamedTuple):
    version: int
    files: dict[str, str]


def read_version(start_file: Path) -> int | None:
    """
    Without running it. A copy has the version of its modules, because one that is renewed gets its start file first.
    """
    promise = read_promise(start_file.parent / MODULES.name)
    if promise:
        return promise.version
    found = LINE.search(start_file.read_bytes()) if start_file.is_file() else None
    return int(found[1]) if found else None


def read_promise(modules: Path) -> Promise | None:
    with suppress(OSError, ValueError, TypeError, KeyError, AttributeError):  # gone, or damaged in any way
        said = json.loads((modules / PROMISE).read_text(encoding="utf-8"))
        return Promise(int(said["version"]), {str(path): str(mark) for path, mark in said["files"].items()})
    return None


def write_promise(files: Files) -> bytes:
    found = LINE.search(files[STARTER.name])
    version = int(found[1]) if found else 0
    said = {"version": version, "files": {path: mark(content) for path, content in sorted(files.items())}}
    return f"{json.dumps(said, indent=1)}\n".encode()


def mark(content: bytes) -> str:
    """
    The same for each kind of line end, because Git can change those at a checkout.
    """
    return hashlib.sha256(content.replace(b"\r\n", b"\n")).hexdigest()


def find_own_files() -> dict[str, Path]:
    """
    What a copy of this version has.
    """
    return {path.relative_to(STARTER.parent).as_posix(): path for path in [STARTER, *sorted(MODULES.rglob("*.py"))]}


def read_own_files() -> Files:
    return {path: file.read_bytes() for path, file in find_own_files().items()}


def read_own_version() -> int:
    return read_version(STARTER) or 0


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
    promise, half = read_promise(modules), read_promise(waiting)
    here = mark_files(starter, modules)
    if promise:
        # What came with a newer version is nobody's change: an undo in Git leaves it behind, and so does a renewal
        # that was stopped.
        came = [promise.files, *([half.files] if half else [])]
        came += (
            [] if starter.resolve() == STARTER else [{path: mark_file(file) for path, file in find_own_files().items()}]
        )
        changed = [path for path, now in here.items() if all(files.get(path) != now for files in came)]
        return judge(starter, promise.version, changed, is_whole=promise.files.keys() <= here.keys())
    if has_new_start(home):
        return judge(starter, 0, [], is_whole=True)  # the start file is new already, and the modules aren't
    version = read_version(starter) or 0
    is_list_gone = version > 0 and modules.exists()
    return judge(starter, version, [f"{MODULES.name}/{PROMISE}"] if is_list_gone else [], is_whole=not version)


def has_new_start(home: Path) -> bool:
    """
    Whether a renewal was stopped after its first step: the start file is the one that came with what waits.
    """
    half = read_promise(home / NEXT / MODULES.name)
    return bool(half) and mark_file(home / STARTER.name) == half.files.get(STARTER.name)


def is_between(home: Path) -> bool:
    """
    Whether it was stopped right between the old modules and the new ones.
    """
    return not (home / MODULES.name).exists() and has_new_start(home)


def judge(starter: Path, version: int, changed: list[str], is_whole: bool) -> Copy:
    state = find_state(starter, version, bool(changed), is_whole)
    return Copy(state, version, tuple(f"{HOME}/{path}" for path in changed))


def find_state(starter: Path, version: int, is_changed: bool, is_whole: bool) -> State:
    if starter.resolve() == STARTER:
        return State.OWN
    if version > read_own_version():
        return State.NEWER
    if is_changed:
        return State.CHANGED
    if version < read_own_version():
        return State.OLDER
    return State.SAME if is_whole else State.DAMAGED


def find_link(root: Path) -> str:
    """
    Which part of the copy is a link, and to what. On some computers Git makes a file with the path in it instead.
    """
    paths = [f"{HOME}/{part.name}" for part in (STARTER, MODULES)]
    for path in (HOME, *paths):
        is_copy = path != HOME or any((root / part).exists() for part in paths)
        if is_copy and (root / path).is_symlink():
            return f"{root / path} is a link to {os.readlink(root / path)}"
    for entry in split_names(git(root, "ls-files", "-z", "--stage", "--", *paths)):
        about, path = entry.split("\t", 1)
        if about.startswith("120000 "):
            return f"{root / path} is a link in Git"
    return ""


def mark_files(starter: Path, modules: Path) -> dict[str, str]:
    found = {STARTER.name: mark_file(starter)} if starter.exists() else {}
    for path in sorted(modules.rglob("*")):
        inside = path.relative_to(modules)
        is_left_out = path.name == PROMISE or any(part in NO_CHANGE for part in inside.parts)
        if not is_left_out and (path.is_symlink() or not path.is_dir()):
            found[f"{MODULES.name}/{inside.as_posix()}"] = mark_file(path)
    return found


def mark_file(path: Path) -> str:
    try:
        return mark(path.read_bytes())
    except OSError:
        return ""  # it can't be read, so it isn't what came


def name_version(version: int) -> str:
    return f"version {version}" if version else "from before there were versions"
