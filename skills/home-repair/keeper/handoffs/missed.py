"""
When the agent was asked for a handoff and saved none.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from keeper.agent import name_command, name_session
from keeper.event import name_tool
from keeper.files import write_whole
from keeper.git import find_places
from keeper.handoffs.fullness import find_main_session_file, mark_once
from keeper.handoffs.kept import find_newest

NOT_SAVED = "home-keeper: Your handoff wasn't saved. To save one now, type {command}"
BY_THE_PERSON = -1  # in the place of how often the session was shortened


def expect_handoff(root: Path, event: dict[str, Any], shortened: int = BY_THE_PERSON) -> None:
    """
    From now on, because home-keeper or the person asks the agent for one. The time of the file says since when.
    """
    write_whole(name_file(root, event), shortened)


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
    name_file(root, event).unlink(missing_ok=True)
    return False


def say_not_saved(root: Path, event: dict[str, Any], environment: Mapping[str, str]) -> str:
    """
    To the person, once until the session is shortened again. Whoever asked for it hears from the agent what came of it.
    """
    if not is_missing(root, event):
        return ""
    shortened = int(name_file(root, event).read_text(encoding="utf-8"))
    if shortened == BY_THE_PERSON or not mark_once(root, event, "missed", shortened):
        return ""
    return NOT_SAVED.format(command=name_command(root, name_tool(event) == "codex", environment, "home-handoff"))


def name_file(root: Path, event: dict[str, Any]) -> Path:
    return find_main_session_file(root, event, "expected")
