"""
Has the copy in a project renewed when a session starts, by a newer home-keeper that came with the skills.
"""

from __future__ import annotations

import json
import shlex
import subprocess
import sys
from collections.abc import Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any, NamedTuple

from keeper.agent import is_typed_by_an_agent
from keeper.copies.arrival import Arrived, find_arrived
from keeper.copies.in_git import find_copy_ahead, find_highest_before, is_git_half_done
from keeper.copies.state import find_link_on_disk, is_unfinished
from keeper.copies.version import name_version, read_version
from keeper.errors import SetupError
from keeper.event import NOTHING, Told
from keeper.files import open_work_folder, take_turn, write_whole
from keeper.git import is_added_worktree
from keeper.records import make_record
from keeper.settings import HOME, PYTHON, STARTER, WORK
from keeper.wording import count_as, shorten_line

SECONDS = 30  # that a session waits for it. It takes less than one, and both tools would wait ten minutes
FOR_THE_AGENT = (
    "home-keeper said this to the person when this session started: {said}\n"
    "First do what they ask for. Commit a renewed copy, or run a command from that line, only when the person asks, and"
    ' apart from other work. For "renew" and "undo" in it, the start is: {python} "{start_file}"'
)


class Line(NamedTuple):
    """
    What there is to say to the person, and about which version.
    """

    said: str
    about: Arrived
    is_new: bool = False  # there is a new copy, which is said each time
    failed: bool = False  # so another version may work
    is_slow: bool = False


class Memory(NamedTuple):
    """
    In this copy's own folder, because each worktree has a copy of its own.
    """

    said: str = ""  # why the copy stayed, the last time
    slow: list[int] = []  # noqa: RUF012 - versions that took too long. Those aren't tried again


def renew_by_itself(root: Path, config: dict[str, Any], event: dict[str, Any], environment: Mapping[str, str]) -> Told:
    """
    What there is to say about it when a session starts. It never fails: the copy that runs this goes on as it was.
    """
    is_new_session = event.get("source") in ("startup", "clear")
    if not (config["setup"]["renew_copy"] and is_new_session) or is_typed_by_an_agent(environment):
        return NOTHING
    newer = find_newer(root, find_arrived(root, environment))
    if not newer:
        return NOTHING
    try:
        line = renew_to(root, newer)
    except (OSError, SetupError) as problem:
        line = Line(explain_failure(newer[0], str(problem)), newer[0])
    if not line or not line.said or was_said(root, line):
        return NOTHING
    start_file = line.about.start_file
    return Told(FOR_THE_AGENT.format(said=line.said, python=PYTHON, start_file=start_file), f"home-keeper: {line.said}")


def find_newer(root: Path, arrived: list[Arrived]) -> list[Arrived]:
    """
    The ones that are newer than the copy, the highest first. A link is no copy. A renewal that was stopped halfway can
    have the new number already.
    """
    start_file = root / HOME / STARTER.name
    if not arrived or find_link_on_disk(root) or not start_file.is_file():
        return []
    here = read_version(start_file) or 0
    return [one for one in arrived if one.version > here or (one.version == here and is_unfinished(root / HOME))]


def renew_to(root: Path, newer: list[Arrived]) -> Line | None:
    """
    An added worktree gets its new copy through Git, as other people do. The main folder has it renewed, and otherwise
    each worktree would have the same change to commit, and none could be removed after a session only started there.
    """
    if is_git_half_done(root) or (is_added_worktree(root) and not is_unfinished(root / HOME)):
        return None
    # Of two sessions that start at once, the other one says it.
    with take_turn(open_work_folder(root) / "renewing-by-itself", wait=False) as turn:
        newer = find_newer(root, newer) if turn else []
        if not newer:
            return None
        return explain_wait(root, newer[0]) or try_each(root, newer)


def explain_wait(root: Path, newest: Arrived) -> Line | None:
    """
    Why Git's part goes first. What was stopped halfway is always finished.
    """
    if is_unfinished(root / HOME):
        return None
    here = read_version(root / HOME / STARTER.name) or 0
    ahead = find_copy_ahead(root, here)
    if ahead:
        return Line(
            f"{ahead.branch} already has version {ahead.version} of the copy here, which is {name_version(here)}. So"
            f" nothing was renewed. Get it from there: {ahead.command}",
            newest,
        )
    before = find_highest_before(root)
    if newest.version <= before:
        return Line(
            f"the copy here is {name_version(here)} again after version {before}, so version {newest.version} isn't put"
            f" in again by itself. A newer one is. To have it now: {name_command(root)}",
            newest,
        )
    return None


def try_each(root: Path, newer: list[Arrived]) -> Line | None:
    """
    The highest one that works. When none does, what is said is about the highest.
    """
    slow = read_memory(root).slow
    first = None
    for one in newer:
        if one.version in slow:
            continue
        line = have_it_renewed(root, one)
        if not line.failed:
            return line
        first = first or line
    return first


def was_said(root: Path, line: Line) -> bool:
    """
    Also remembers it. Why a copy stays is said once, until the reason or the version is another.
    """
    if line.is_new:
        return False
    memory = read_memory(root)
    slow = [*memory.slow, line.about.version] if line.is_slow else memory.slow
    with suppress(OSError):  # then it can't be remembered, and is said again
        write_whole(root / WORK / "renewal.json", Memory(line.said, slow)._asdict())
    return line.said == memory.said


def read_memory(root: Path) -> Memory:
    with suppress(OSError, ValueError, TypeError):  # the first time, or damaged
        return make_record(Memory(), json.loads((root / WORK / "renewal.json").read_text(encoding="utf-8")))
    return Memory()


def have_it_renewed(root: Path, newer: Arrived) -> Line:
    """
    The newer version judges for itself whether it may, so that a mistake in an old copy can be put right in a new one.
    It is never stopped: when this session waits no longer, it finishes alone. With -B it leaves no cache behind.
    """
    renewal = subprocess.Popen(
        [sys.executable, "-B", str(newer.start_file), "renew", str(root)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )
    came = f"version {newer.version} came with the skills"
    try:
        said, wrong = (text.decode(errors="replace").strip() for text in renewal.communicate(timeout=SECONDS))
    except subprocess.TimeoutExpired:
        return Line(
            f"{came}. To put it in takes longer than {count_as(SECONDS, 'second')}, so that goes on in the background."
            f" If it works, the change is there to commit. It isn't tried again by itself, only with:"
            f" {name_command(root)}",
            newer,
            is_slow=True,
        )
    is_still_older = bool(find_newer(root, [newer]))
    if not renewal.returncode:  # when it is still older, only the newer one sees that it is no copy, such as a link
        return Line("" if is_still_older else said, newer, is_new=not is_still_older)
    if renewal.returncode == 1 and said:
        return Line(f"{came}. May it take the place of the copy here? {said}", newer)
    if renewal.returncode < 0:
        return Line(f"{came}, but something stopped it halfway. The next session goes on with it", newer)
    # When there is nothing left to renew, somebody took the copy out meanwhile.
    return Line(explain_failure(newer, wrong) if is_still_older else "", newer, failed=is_still_older)


def explain_failure(newer: Arrived, why: str) -> str:
    last = why.splitlines()[-1] if why else "it didn't say why"
    return f"version {newer.version} came with the skills, but the copy here stays as it is: {shorten_line(last)}"


def name_command(root: Path) -> str:
    return f"renew {shlex.quote(str(root))}"
