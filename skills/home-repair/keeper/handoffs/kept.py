"""
The handoffs of a project: what each one holds, how it is named and where it is kept.
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterable
from contextlib import suppress
from pathlib import Path
from typing import Any, NamedTuple

from keeper.agent import find_session_file
from keeper.errors import SetupError
from keeper.event import find_project
from keeper.files import open_work_folder, write_whole
from keeper.git import find_main_folder, find_places, find_worktrees
from keeper.records import make_record
from keeper.settings import WORK


class Handoff(NamedTuple):
    session: str  # that saved it
    subject: str
    saved: int
    branch: str
    text: str
    given: str = ""  # the session that got it
    used: int = 0  # when
    folder: str = "."  # where it was saved, seen from the main folder
    asked: int = 0  # when the person was asked whether to keep it
    number: int = 0  # of that question
    kept: bool = False  # by the person's answer


ANY_HANDOFF = Handoff("", "", 0, "", "")


def read_handoffs(root: Path) -> list[Handoff]:
    """
    Newest first. One that waits in a worktree for the way to the main folder counts already.
    """
    places = find_places(root)
    sessions = {file.stem for place in places for file in find_handoff_files(place)}
    found = [handoff for session in sessions if (handoff := find_newest(places, session))]
    return sorted(found, key=lambda handoff: (handoff.saved, handoff.session), reverse=True)


def find_newest(places: Iterable[Path], session: str) -> Handoff | None:
    newest = None
    for place in places:
        handoff = read_handoff(name_handoff_file(place, session))
        if handoff and is_newer(handoff, newest):
            newest = handoff
    return newest


def name_handoff_file(folder: Path, session: str) -> Path:
    return folder / WORK / "handoffs" / f"{session}.json"


def find_handoff_files(folder: Path) -> list[Path]:
    return list((folder / WORK / "handoffs").glob("*.json"))


def read_handoff(file: Path) -> Handoff | None:
    """
    The file's name counts, and not what it says in it, because an agent in a sandbox can write any text.
    """
    try:
        return make_record(ANY_HANDOFF, json.loads(file.read_text(encoding="utf-8")))._replace(session=file.stem)
    except (OSError, ValueError, TypeError):  # damaged, or another session was at work with it
        return None


def is_newer(handoff: Handoff, other: Handoff | None) -> bool:
    """
    What happened to the same one later counts too: it was asked about, kept or used.
    """

    def when(one: Handoff) -> tuple[int, int, int, bool]:
        return one.saved, one.used, one.asked, one.kept

    return not other or when(handoff) > when(other)


def write_handoff(root: Path, handoff: Handoff) -> bool:
    """
    With the main folder, or else in this worktree until a hook brings it there. Returns whether it is there now.
    """
    main = find_main_folder(root)
    try:
        keep_handoff(main, handoff)
        return True
    except OSError:  # a sandbox lets an agent write in the worktree that it works in, and not in the main folder
        if main == root.resolve():
            raise
    keep_handoff(root, handoff)
    return False


def keep_handoff(folder: Path, handoff: Handoff) -> None:
    open_work_folder(folder)
    write_whole(name_handoff_file(folder, handoff.session), handoff._asdict())


def mark_saving(root: Path, session: str, is_home: bool) -> None:
    """
    That this session saved one, until the person's next message. It is kept where the handoff is.
    """
    folder = find_main_folder(root) if is_home else root
    write_whole(find_session_file(open_work_folder(folder), {"session_id": session}, "saved"), "")


def find_marks_of_saving(root: Path, event: dict[str, Any]) -> list[Path]:
    files = [find_session_file(place / WORK, event, "saved") for place in (find_main_folder(root), root)]
    return [file for file in files if file.is_file()]


def change_handoff(root: Path, before: Handoff, now: Handoff) -> bool:
    """
    Unless another session changed it a moment ago, or saved a new one. Returns whether it was changed.
    """
    is_same = find_newest(find_places(root), before.session) == before
    if is_same:
        write_handoff(root, now)
    return is_same


def drop_handoff(root: Path, handoff: Handoff) -> None:
    """
    Unless another session changed it a moment ago.
    """
    for place in find_places(root):
        file = name_handoff_file(place, handoff.session)
        if read_handoff(file) == handoff:
            file.unlink(missing_ok=True)


def bring_home(event: dict[str, Any]) -> None:
    """
    Move what couldn't be kept with the main folder, before its worktree is removed. A hook isn't in the sandbox.
    """
    root = find_project(event)
    if not root:
        return
    try:
        main = find_main_folder(root)
        places = find_worktrees(root) if event.get("hook_event_name") == "SessionStart" else [root.resolve()]
    except SetupError:  # Git can't say. An error here would stop the person's message.
        return
    for place in places:
        for file in find_handoff_files(place) if place != main else []:
            handoff = read_handoff(file)
            if handoff:
                with suppress(OSError):  # it stays where it is, and the next hook tries again
                    if is_newer(handoff, read_handoff(name_handoff_file(main, handoff.session))):
                        keep_handoff(main, handoff)
                    file.unlink(missing_ok=True)


def name_handoff(handoff: Handoff) -> str:
    return f'"{handoff.subject}" of {show_time(handoff.saved)}'


def show_time(seconds: int) -> str:
    return time.strftime("%Y-%m-%d %H:%M %Z", time.localtime(seconds))
