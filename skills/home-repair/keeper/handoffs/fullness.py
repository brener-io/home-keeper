"""
How full a session is, on the way to the point where it gets shortened.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any, NamedTuple

from keeper.agent import find_own_tool, find_session_file, is_typed_by_an_agent
from keeper.errors import SetupError
from keeper.event import Project, name_tool
from keeper.files import open_work_folder, remove_old_files, take_turn, write_whole
from keeper.git import find_main_folder
from keeper.handoffs.session_record import find_record, read_last_reply, read_record
from keeper.window import Reply, find_shortening_point


class Full(NamedTuple):
    """
    A session that is past the point where somebody has to hear of it.
    """

    percent: int  # of the way to where it gets shortened
    shortened: int  # how often it was
    from_the_start: bool  # there was no room when it began, or right after it was shortened
    shortened_at: float  # when that was last
    worked_at: float  # when the agent last began a step


def has_room(project: Project, event: dict[str, Any], environment: Mapping[str, str]) -> bool:
    """
    Whether the session is still below the point, or nobody can say. It reads only the end of the record and starts no
    program, so it can be asked after every step.
    """
    last = read_last_reply(name_record(event))
    point = find_point(project, event, environment, last) if last else 0
    return not last or not point or 100 * last.tokens // point < project.config["handoff"]["remind_at_percent"]


def find_full_session(
    project: Project, event: dict[str, Any], environment: Mapping[str, str], kept: Path | None = None
) -> Full | None:
    """
    Nothing when it still has room, or when nobody can say. Nothing either for one that a program started, and for one
    that was full when it began: another new one would be just as full.
    """
    record = read_record(name_record(event), kept)
    if not record.first or not record.last:
        return None
    point = find_point(project, event, environment, record.last)
    if not point:
        return None
    first, now = (100 * reply.tokens // point for reply in (record.first, record.last))
    percent = project.config["handoff"]["remind_at_percent"]
    if now < percent or is_typed_by_an_agent(environment):
        return None
    full = Full(now, record.shortened, first >= percent, record.shortened_at, record.worked_at)
    return None if full.from_the_start and not full.shortened else full


def name_record(event: dict[str, Any]) -> Path:
    return Path(str(event.get("transcript_path")))


def find_point(project: Project, event: dict[str, Any], environment: Mapping[str, str], last: Reply) -> int:
    """
    Where the session gets shortened, in tokens, or 0 when nobody can say.
    """
    given = project.config["handoff"]["shortened_at"]
    return given or find_shortening_point(project.root, last, name_tool(event) == "codex", environment)


def find_own_point(project: Project, environment: Mapping[str, str]) -> int:
    """
    The same for the session that runs this command.
    """
    given = project.config["handoff"]["shortened_at"]
    if given:
        return given
    tool, session = find_own_tool(environment)
    record = find_record(tool, session, environment)
    last = read_record(record).last if record else None
    return find_shortening_point(project.root, last, tool == "codex", environment) if last else 0


def find_main_session_file(root: Path, event: dict[str, Any], what: str) -> Path:
    """
    What home-keeper keeps about this session. All worktrees share it.
    """
    return find_session_file(open_work_folder(find_main_folder(root)), event, what)


def mark_once(root: Path, event: dict[str, Any], what: str, shortened: int) -> bool:
    """
    Returns whether this wasn't marked yet since the session was last shortened. Where no mark can be made it counts as
    marked, because what it is for would come back each time. Steps can end together, so each look takes its turn.
    """
    try:
        file = find_main_session_file(root, event, what)
        with take_turn(file.parent.parent / "marking.lock", wait=True):
            if file.is_file() and file.read_text(encoding="utf-8") == str(shortened):
                return False
            write_whole(file, shortened)
        remove_old_files(file.parent)
    except (SetupError, OSError):
        return False
    return True
