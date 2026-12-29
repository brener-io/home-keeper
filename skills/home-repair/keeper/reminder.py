"""
When to remind the person.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any, NamedTuple

from keeper.agent import (
    TOOLS,
    find_own_tool,
    find_session_file,
    find_settings_folders,
    is_typed_by_an_agent,
    name_command,
)
from keeper.errors import SetupError
from keeper.event import find_switched_on, name_tool
from keeper.files import open_work_folder, remove_old_files, write_whole
from keeper.git import find_main_folder
from keeper.records import pick
from keeper.settings import CONFIG, is_reminder_on, load_config_or_defaults
from keeper.window import Reply, find_shortening_point, read_claude_reply, read_codex_reply

IN_A_RECORD = re.compile('"(?:assistant|compact_boundary|compacted|token_count)"')  # the lines that count


class Record(NamedTuple):
    """
    How full a session is, since it was last shortened or else since it began.
    """

    shortened: int  # how often
    first: Reply | None
    last: Reply | None


def remind(event: dict[str, Any], environment: Mapping[str, str]) -> str:
    """
    With the person's message: say once that the session gets shortened soon, and once more each time after it was, also
    when it is nearly full again at once. Nothing is said where that can't be known.
    """
    try:
        project = find_switched_on(event, is_reminder_on)
    except SetupError:  # wrong settings, which the start of a session tells
        return ""
    if not project:
        return ""
    root, config = project
    in_codex = name_tool(event) == "codex"
    record = read_record(Path(str(event.get("transcript_path"))))
    if not record.first or not record.last:
        return ""
    point = config["handoff"]["shortened_at"] or find_shortening_point(root, record.last, in_codex, environment)
    if not point:
        return ""
    first, now = (100 * reply.tokens // point for reply in (record.first, record.last))
    percent = config["handoff"]["remind_at_percent"]
    if now < percent or is_typed_by_an_agent(environment):
        return ""
    started_full = first >= percent
    if started_full and not record.shortened:  # another new one would be just as full
        return ""
    if now >= 100 and not started_full:  # it got past the point, so it is shortened somewhere else
        return ""
    try:
        file = find_session_file(open_work_folder(find_main_folder(root)), event, "reminded")
        if not mark_as_reminded(file, record.shortened):
            return ""
    except (SetupError, OSError):  # without the mark, it would come back with every message
        return ""
    if "home-handoff" in str(event.get("prompt")):
        return ""  # the person does it already
    how_full = (
        f"was just shortened and is already {now}% of the way to the next time"
        if started_full
        else f"is {now}% of the way to where it gets shortened"
    )
    return (
        f"home-keeper: this session {how_full}."
        f" To go on in a new one without losing anything, type"
        f" {name_command(root, in_codex, environment, 'home-handoff')}"
    )


def show_point(root: Path, environment: Mapping[str, str]) -> int:
    """
    Where the session that runs this command gets shortened. home-setup asks the person whether that is right, before
    anything is installed.
    """
    config = load_config_or_defaults(root)
    given, percent = config["handoff"]["shortened_at"], config["handoff"]["remind_at_percent"]
    tool, session = find_own_tool(environment)
    record = find_record(tool, session, environment)
    last = read_record(record).last if record else None
    point = given or (find_shortening_point(root, last, tool == "codex", environment) if last else 0)
    if not point:
        print(
            "home-keeper: nobody can say where this session gets shortened, or it never is. The reminder stays away"
            f" until handoff.shortened_at in {CONFIG} gives that point, in tokens."
        )
        return 0
    who = f"{CONFIG} says that a session is shortened" if given else f"{TOOLS[tool]} shortens this session"
    print(f"home-keeper: {who} at about {point:,} tokens.")
    figure = f"{point * percent // 100:,} tokens"
    print(f"The reminder comes at {percent}% of that, {figure}. handoff.remind_at_percent sets that.")
    return 0


def find_record(tool: str, session: str, environment: Mapping[str, str]) -> Path | None:
    """
    Where the tool writes down this session. A hook is told, and a command has to look.
    """
    claude, codex = find_settings_folders(environment)
    in_codex = codex.glob(f"sessions/*/*/*/rollout-*-{session}.jsonl")
    return next(in_codex if tool == "codex" else claude.glob(f"projects/*/{session}.jsonl"), None)


def mark_as_reminded(file: Path, shortened: int) -> bool:
    """
    Returns whether it wasn't marked yet since the session was last shortened.
    """
    if file.is_file() and file.read_text(encoding="utf-8") == str(shortened):
        return False
    write_whole(file, shortened)
    remove_old_files(file.parent)
    return True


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
