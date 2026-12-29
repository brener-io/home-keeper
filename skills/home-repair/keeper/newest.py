"""
Has the copy in a project renewed when a session starts, by a newer home-keeper that came with the skills.
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any

from keeper.agent import is_typed_by_an_agent
from keeper.arrival import Arrived, find_newest
from keeper.errors import SetupError
from keeper.event import NOTHING, Told
from keeper.files import open_work_folder, take_turn, write_whole
from keeper.git import find_in_git_folder
from keeper.settings import HOME, MODULES, PYTHON, STARTER, WORK
from keeper.version import is_between, read_version
from keeper.wording import count_as, shorten_line

# What Git keeps while a merge, a rebase or a search is half done. A renewal would get into that.
HALF_DONE = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "BISECT_LOG", "rebase-merge", "rebase-apply")
SECONDS = 30  # that a session waits for it. It takes less than one, and both tools would wait ten minutes
FOR_THE_AGENT = (
    "home-keeper said this to the person when this session started: {said}\n"
    "First do what they ask for. Commit a renewed copy only when the person asks, apart from other work. A command in"
    ' that line starts with: {python} "{start_file}"'
)


def renew_by_itself(root: Path, config: dict[str, Any], event: dict[str, Any], environment: Mapping[str, str]) -> Told:
    """
    What there is to say about it when a session starts. It never fails: the copy that runs this goes on as it was.
    """
    is_new_session = event.get("source") in ("startup", "clear")
    if not (config["setup"]["renew_copy"] and is_new_session) or is_typed_by_an_agent(environment):
        return NOTHING
    newest = find_newest(root, environment)
    said = renew_to(root, newest) if newest else ""
    if not newest or not said:
        return NOTHING
    return Told(FOR_THE_AGENT.format(said=said, python=PYTHON, start_file=newest.start_file), f"home-keeper: {said}")


def renew_to(root: Path, newest: Arrived) -> str:
    """
    One line for the person, or nothing. Why a copy stays is said once, until the reason or the version is another.
    """
    try:
        if not is_older(root, newest) or is_git_half_done(root):
            return ""
        # Of two sessions that start at once, the other one says it.
        with take_turn(open_work_folder(root) / "renewing-by-itself", wait=False) as turn:
            if not turn or not is_older(root, newest):
                return ""
            said = have_it_renewed(root, newest)
            is_news = not is_older(root, newest) or not was_said(root, said)
            return said if is_news else ""
    except (OSError, SetupError) as problem:
        return explain_failure(newest, str(problem))


def was_said(root: Path, said: str) -> bool:
    """
    Also remembers it. In this copy's own folder, because each worktree has a copy of its own.
    """
    file = root / WORK / "renewal.json"
    with suppress(OSError, ValueError):  # the first time, or damaged
        if json.loads(file.read_text(encoding="utf-8")) == said:
            return True
    write_whole(file, said)
    return False


def is_older(root: Path, newest: Arrived) -> bool:
    """
    A link is no copy. One that was stopped between the old modules and the new ones already has the new number.
    """
    start_file = root / HOME / STARTER.name
    is_link = any(path.is_symlink() for path in (start_file.parent, start_file, start_file.parent / MODULES.name))
    if is_link or not start_file.is_file():
        return False
    return (read_version(start_file) or 0) < newest.version or is_between(start_file.parent)


def is_git_half_done(root: Path) -> bool:
    folder = find_in_git_folder(root, HALF_DONE[0]).parent  # a worktree has its own
    return any((folder / name).exists() for name in HALF_DONE)


def have_it_renewed(root: Path, newest: Arrived) -> str:
    """
    The newer version judges for itself whether it may, so that a mistake in an old copy can be put right in a new one.
    It is never stopped: when this session waits no longer, it finishes alone. With -B it leaves no cache behind.
    """
    renewal = subprocess.Popen(
        [sys.executable, "-B", str(newest.start_file), "renew", str(root)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )
    came = f"version {newest.version} came with the skills"
    try:
        said, wrong = (text.decode(errors="replace").strip() for text in renewal.communicate(timeout=SECONDS))
    except subprocess.TimeoutExpired:
        return (
            f"{came}. To put it in takes longer than {count_as(SECONDS, 'second')}, so that goes on in the background."
            " After it the change is there to commit."
        )
    if not renewal.returncode:
        return said if not is_older(root, newest) else ""  # only the newer one sees that it is no copy, such as a link
    if renewal.returncode == 1 and said:
        return f"{came}. May it take the place of the copy here? {said}"
    # When there is nothing left to renew, somebody took the copy out meanwhile.
    return explain_failure(newest, wrong) if is_older(root, newest) else ""


def explain_failure(newest: Arrived, why: str) -> str:
    last = why.splitlines()[-1] if why else "it didn't say why"
    return f"version {newest.version} came with the skills, but the copy here stays as it is: {shorten_line(last)}"
