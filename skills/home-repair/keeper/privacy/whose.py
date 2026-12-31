"""
Which session wrote a file.
"""

from __future__ import annotations

import json
import os
import time
from collections import defaultdict
from contextlib import suppress
from pathlib import Path
from typing import Any, NamedTuple

from keeper.agent import find_nearest_agent, find_session_file, name_session
from keeper.event import name_tool
from keeper.files import find_place, find_shared_folder, write_whole
from keeper.privacy.findings import Waiting, keep_for_next_message, read_waiting
from keeper.programs import NO_LIST_OF_PROGRAMS, list_programs, name_program
from keeper.settings import WORK

QUIET = 3600  # seconds without a sign of a session. If nobody can see whether it is open, it counts as gone then.


class Sign(NamedTuple):
    """
    Of a session, at the person's last message in it.
    """

    program: str  # its number and when it started, or empty when nobody can tell
    tool: str
    seconds: float


class Whose(NamedTuple):
    """
    What it takes to see which session a finding is for.
    """

    session: str  # that asks
    open: set[str]  # sessions that can still hear it
    writers: dict[str, set[str]]  # of each file that an agent wrote with its own tool


def keep_sign(root: Path, event: dict[str, Any]) -> None:
    program = find_nearest_agent()
    sign = Sign(name_program(program) if program else "", name_tool(event), time.time())
    write_whole(find_session_file(find_shared_folder(root), event, "seen"), sign)


def renew_sign(root: Path, event: dict[str, Any]) -> None:
    """
    A reply can take longer than a session may be quiet.
    """
    with suppress(OSError):  # no message yet
        os.utime(find_session_file(find_shared_folder(root), event, "seen"))


def find_whose(root: Path, event: dict[str, Any]) -> Whose:
    folder = find_shared_folder(root) / "sessions"
    writers: dict[str, set[str]] = defaultdict(set)
    for file in folder.glob("*.files"):
        for place in read_places(file):
            writers[place].add(file.stem)
    return Whose(name_session(event), find_open(folder), writers)


def read_places(file: Path) -> list[str]:
    """
    Of the files that a session wrote, each once.
    """
    places: dict[str, None] = {}
    with suppress(OSError):
        for line in file.read_text(encoding="utf-8", errors="replace").splitlines():
            with suppress(ValueError):  # damaged, and then nobody is known to have written it
                places[str(json.loads(line))] = None
    return list(places)


def find_open(folder: Path) -> set[str]:
    """
    The sessions that can still hear something. One is over when its program is, or when Claude Code went on to another
    one in the same program. Codex can have several open in one program, so there the time has to tell.
    """
    signs: dict[str, Sign] = {}
    heard_of: set[str] = set()
    for file in folder.glob("*.seen"):
        with suppress(OSError, ValueError, TypeError):  # damaged, or just removed
            signs[file.stem] = Sign(*json.loads(file.read_text(encoding="utf-8")))
            if file.stat().st_mtime > time.time() - QUIET:
                heard_of.add(file.stem)
    last = {sign.program: sign for sign in sorted(signs.values(), key=lambda sign: sign.seconds)}
    try:
        running = {name_program(program) for _, program in list_programs().values()}
    except NO_LIST_OF_PROGRAMS:
        return heard_of
    return {
        session
        for session, sign in signs.items()
        if (sign.program in running and last[sign.program] == sign)
        or (session in heard_of and (not sign.program or (sign.program in running and sign.tool == "codex")))
    }


def is_for(whose: Whose, file: Path, finder: str) -> bool:
    """
    A finding goes to who wrote the file, or else to who had it read. When those are gone, whoever comes first hears it.
    """
    for theirs in (whose.writers.get(str(find_place(file)), set()), {finder}):
        if whose.session in theirs:
            return True
        if theirs & whose.open:
            return False
    return True


def find_own(root: Path, whose: Whose) -> list[Path]:
    """
    The files with what waits for this session. What another one has to hear goes into a file of its own first.
    """
    own: list[Path] = []
    for file in sorted((root / WORK / "waiting").glob("*.json")):
        finder = file.stem.partition(".")[2]
        waiting = read_waiting([file])
        points = [point for point in waiting.points if is_for(whose, root / point.file, finder)]
        rest = [point for point in waiting.points if point not in points]
        notes = waiting.notes if is_for(whose, root, finder) else []
        if rest and (points or notes):
            keep_for_next_message(root / WORK, Waiting(rest, [] if notes else waiting.notes), finder)
            write_whole(file, Waiting(points, notes))
        if points or notes:
            own.append(file)
    return own
