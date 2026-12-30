"""
How full a session is, on the way to the point where it gets shortened.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any, NamedTuple

from keeper.agent import find_session_file, find_settings_folders, is_typed_by_an_agent
from keeper.errors import SetupError
from keeper.event import name_tool
from keeper.files import open_work_folder, remove_old_files, write_whole
from keeper.git import find_main_folder
from keeper.records import pick
from keeper.window import Reply, find_shortening_point, read_claude_reply, read_codex_reply

IN_A_RECORD = re.compile('"(?:assistant|compact_boundary|compacted|token_count)"')  # the lines that count


class Record(NamedTuple):
    """
    How full a session is, since it was last shortened or else since it began.
    """

    shortened: int  # how often
    first: Reply | None
    last: Reply | None


class Full(NamedTuple):
    """
    A session that is past the point where somebody has to hear of it.
    """

    percent: int  # of the way to where it gets shortened
    shortened: int  # how often it was
    from_the_start: bool  # there was no room when it began, or right after it was shortened


def find_full_session(
    root: Path, config: dict[str, Any], event: dict[str, Any], environment: Mapping[str, str]
) -> Full | None:
    """
    Nothing when it still has room, or when nobody can say. Nothing either for one that a program started, and for one
    that was full when it began: another new one would be just as full.
    """
    record = read_record(Path(str(event.get("transcript_path"))))
    if not record.first or not record.last:
        return None
    in_codex = name_tool(event) == "codex"
    point = config["handoff"]["shortened_at"] or find_shortening_point(root, record.last, in_codex, environment)
    if not point:
        return None
    first, now = (100 * reply.tokens // point for reply in (record.first, record.last))
    percent = config["handoff"]["remind_at_percent"]
    if now < percent or is_typed_by_an_agent(environment):
        return None
    full = Full(now, record.shortened, from_the_start=first >= percent)
    return None if full.from_the_start and not full.shortened else full


def mark_once(root: Path, event: dict[str, Any], what: str, shortened: int) -> bool:
    """
    Returns whether this wasn't marked yet since the session was last shortened. Where no mark can be made it counts as
    marked, because what it is for would come back each time.
    """
    try:
        file = find_session_file(open_work_folder(find_main_folder(root)), event, what)
        if file.is_file() and file.read_text(encoding="utf-8") == str(shortened):
            return False
        write_whole(file, shortened)
        remove_old_files(file.parent)
    except (SetupError, OSError):
        return False
    return True


def find_record(tool: str, session: str, environment: Mapping[str, str]) -> Path | None:
    """
    Where the tool writes down this session. A hook is told, and a command has to look.
    """
    claude, codex = find_settings_folders(environment)
    in_codex = codex.glob(f"sessions/*/*/*/rollout-*-{session}.jsonl")
    return next(in_codex if tool == "codex" else claude.glob(f"projects/*/{session}.jsonl"), None)


def read_record(file: Path) -> Record:
    """
    What Claude Code or Codex wrote down of the session, one thing on each line. It holds nothing when the file can't be
    read.
    """
    shortened, first, last = 0, None, None
    with suppress(OSError), file.open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            if not IN_A_RECORD.search(line):
                continue  # a record can be very long, and most of it is something else
            with suppress(ValueError):  # half a line, or one of another shape
                entry = json.loads(line)
                kind = pick(entry, str, "type")
                if kind == "compacted" or (kind == "system" and entry.get("subtype") == "compact_boundary"):
                    shortened, first, last = shortened + 1, None, None
                elif kind == "assistant" and not entry.get("isSidechain"):
                    last = read_claude_reply(entry) or last
                elif kind == "event_msg" and pick(entry, str, "payload", "type") == "token_count":
                    last = read_codex_reply(entry) or last
                first = first or last
    return Record(shortened, first, last)
