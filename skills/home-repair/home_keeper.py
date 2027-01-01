#!/usr/bin/env python3
"""
home-keeper starts here. Git hooks, settings and people run this file, so its name and place stay. What it does is in
the folder of modules beside it, and --help lists the commands. Needs Python 3.9 and git, with nothing to install.
"""

from __future__ import annotations

import os
import stat
import sys
from collections.abc import Callable
from importlib import import_module
from importlib.machinery import FileFinder, SourceFileLoader
from types import CodeType

# The version. It goes up by one with each change to this file or the modules: a test compares it with the main branch.
#
# A copy in a project can be years older than the skills that renew it, and this is all that it counts on. So it stays:
#   - this file, by this name in the skill's folder, which Python 3.9 can always read
#   - the next line as it is written, with a whole number
#   - "home_keeper.py renew FOLDER": what it prints is the text for the person. It ends with 0 when all is done, and
#     with 1 and a text when somebody changed the copy, which then stays until the person says yes to that text.
#     With anything else, also a 1 without a text, it failed. Without a 0 the old copy is as it was, and works
#   - main() in keeper/commands.py, because for a moment this file can start the modules of another version
VERSION = 19

# Never take these two lines out. The git hooks that projects have already look for "--message" and "check --push" in
# this file, and when they don't find them they check nothing and say nothing.
#   home_keeper.py check --message FILE
#   home_keeper.py check --push

HERE = os.path.dirname(os.path.realpath(__file__))
FOLDER = "keeper"
NEXT = os.path.join(HERE, "next")  # where a new copy waits until it takes the place of the old one
TRIES = 5


def find_cache() -> str:
    """
    Where Python keeps the modules ready to run: outside every project, and only this person can write there, because
    Python runs what it finds in it. Empty when there is no such place. On Windows there never is, because there a
    folder doesn't say who may write in it.
    """
    if not hasattr(os, "getuid"):
        return ""
    try:
        place = os.path.realpath(os.environ.get("TMPDIR") or "/tmp")
        if is_in_a_project(place):
            return ""
        folder = os.path.join(place, f"home-keeper-{os.getuid()}")
        if not os.path.lexists(folder):
            os.mkdir(folder, 0o700)
        found = os.lstat(folder)
    except OSError:
        return ""
    is_own = stat.S_ISDIR(found.st_mode) and found.st_uid == os.getuid() and not found.st_mode & 0o022
    return folder if is_own else ""


def is_in_a_project(place: str) -> bool:
    """
    Git's own mark is what tells, because a command can be about another project than the one it was started in.
    """
    while not os.path.lexists(os.path.join(place, ".git")):
        above = os.path.dirname(place)
        if above == place:
            return False
        place = above
    return True


def explain_broken(problem: Exception, asked: list[str]) -> int:
    """
    A commit and a push go on, as they do without Python. An agent's hook ends with 1, which holds nothing up either.
    """
    reason = f"{type(problem).__name__}: {problem}".splitlines()[0]
    because = f"because its folder {os.path.join(HERE, FOLDER)} is missing or broken ({reason})"
    what_to_do = "Install home-keeper again, or get that folder back from Git."
    said, code = f"it can't start, {because}. {what_to_do}", 2
    if "--push" in asked:
        said, code = f"this push wasn't looked at, {because}. It goes on. {what_to_do}", 0
    elif "--message" in asked or "--staged" in asked:
        said, code = f"this commit wasn't checked, {because}. It goes through. {what_to_do}", 0
        if "--staged" in asked and has_message_hook():
            return code  # that one comes later and says it, so that a commit hears it once
    elif asked[:1] == ["hook"]:
        said, code = f"this wasn't checked, {because}. {what_to_do}", 1
    print(f"home-keeper: {said}", file=sys.stderr)
    return code


def has_message_hook() -> bool:
    import subprocess  # noqa: PLC0415 - only needed here, and slow to load

    asked = ["git", "rev-parse", "--git-path", "hooks/commit-msg"]
    try:
        path = subprocess.run(asked, capture_output=True, check=True).stdout.rstrip(b"\n")
        with open(path, "rb") as file:
            return b"home_keeper.py" in file.read()
    except (OSError, subprocess.CalledProcessError):
        return False


class KeptApart(SourceFileLoader):
    """
    Loads the modules with that cache, or without any. Python's own modules keep the cache that they have: to make a
    second one for them would take longer than all the rest.
    """

    cache = ""  # for all of them, because Python makes the loaders itself and passes nothing else on

    def get_code(self, fullname: str) -> CodeType | None:
        if not self.cache:
            return self.source_to_code(self.get_data(self.path), self.path)
        before, sys.pycache_prefix = sys.pycache_prefix, self.cache
        try:
            return super().get_code(fullname)
        finally:
            sys.pycache_prefix = before


def find_modules(folder: str) -> FileFinder:
    ours = tuple(os.path.join(home, FOLDER, "") for home in (HERE, NEXT))
    if folder not in (HERE, NEXT) and not f"{folder}{os.sep}".startswith(ours):
        raise ImportError  # which tells Python to look there in its own way
    return FileFinder(folder, (KeptApart, [".py"]))


def find_folder() -> tuple[str, int]:
    """
    Where the modules are, and which folder that is. A renewal takes the old ones away right before it puts the new ones
    there, and it can be stopped in between. Those wait in NEXT, and work from there.
    """
    for home in (HERE, NEXT):
        try:
            return home, os.stat(os.path.join(home, FOLDER)).st_ino
        except OSError:
            continue
    return HERE, 0


def load(home: str) -> Callable[[], int]:
    for name in [name for name in sys.modules if name.split(".")[0] == FOLDER]:
        del sys.modules[name]
    for place in [place for place in sys.path_importer_cache if place.startswith(HERE)]:
        del sys.path_importer_cache[place]
    sys.path[:] = [home, *(place for place in sys.path if place not in (HERE, NEXT))]
    return import_module(f"{FOLDER}.commands").main


def start() -> int:
    KeptApart.cache = find_cache()
    sys.path_hooks.insert(0, find_modules)
    main: Callable[[], int] | None = None
    wrong: Exception = ImportError(FOLDER)
    for _ in range(TRIES):
        found = find_folder()
        try:
            main = load(found[0])
        except Exception as problem:  # half a module can fail in any way
            main, wrong = None, problem
        if find_folder() == found:  # or it was renewed meanwhile, and the modules may be of two versions
            break
    return main() if main else explain_broken(wrong, sys.argv[1:])


if __name__ == "__main__":
    sys.exit(start())
