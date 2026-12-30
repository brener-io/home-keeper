"""
When the agent was asked for a handoff and saved none.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from keeper.agent import find_session_file, name_command, name_session
from keeper.event import name_tool
from keeper.files import open_work_folder, write_whole
from keeper.fullness import mark_once
from keeper.git import find_main_folder, find_places
from keeper.kept_handoffs import find_newest

NOT_SAVED = "home-keeper: Your handoff wasn't saved. To save one now, type {command}"


def expect_handoff(root: Path, event: dict[str, Any], shortened: int) -> None:
    """
    From now on, because the agent is asked for one. The time of the file says since when.
    """
    write_whole(name_file(root, event), shortened)


def stop_expecting(root: Path, event: dict[str, Any]) -> None:
    name_file(root, event).unlink(missing_ok=True)


def is_missing(root: Path, event: dict[str, Any]) -> bool:
    """
    One that was saved isn't expected any more, because it can be used and deleted later.
    """
    try:
        since = int(name_file(root, event).stat().st_mtime)  # a handoff has whole seconds
    except FileNotFoundError:
        return False
    handoff = find_newest(find_places(root), name_session(event))
    if not handoff or handoff.saved < since:
        return True
    stop_expecting(root, event)
    return False


def say_not_saved(root: Path, event: dict[str, Any], environment: Mapping[str, str]) -> str:
    """
    To the person, once until the session is shortened again.
    """
    if not is_missing(root, event):
        return ""
    shortened = name_file(root, event).read_text(encoding="utf-8")
    if not mark_once(root, event, "missed", int(shortened)):
        return ""
    return NOT_SAVED.format(command=name_command(root, name_tool(event) == "codex", environment, "home-handoff"))


def name_file(root: Path, event: dict[str, Any]) -> Path:
    return find_session_file(open_work_folder(find_main_folder(root)), event, "expected")
