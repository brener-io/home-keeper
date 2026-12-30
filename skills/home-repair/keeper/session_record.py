"""
What Claude Code or Codex wrote down of a session, one thing on each line.
"""

from __future__ import annotations

import json
import math
import os
import re
from collections.abc import Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any, NamedTuple

from keeper.agent import find_settings_folders
from keeper.files import write_whole
from keeper.records import pick, read_time
from keeper.window import Reply, read_claude_reply, read_codex_reply

# The lines that count. A record can be very long, and most of it is something else.
COUNTS = re.compile(rb'"(?:assistant|compact_boundary|compacted|token_count)"|_call"')
FIRST_PART = 64 * 1024  # bytes at the end of a record. The last answer is mostly in it
UNKNOWN = math.inf  # a time that nobody wrote down counts as later than any other


class Record(NamedTuple):
    """
    How full a session is, since it was last shortened or else since it began.
    """

    shortened: int = 0  # how often
    first: Reply | None = None
    last: Reply | None = None
    shortened_at: float = 0  # when that was last
    worked_at: float = 0  # when the agent last began a step, such as a command


def find_record(tool: str, session: str, environment: Mapping[str, str]) -> Path | None:
    """
    Where the tool writes down this session. A hook is told, and a command has to look.
    """
    claude, codex = find_settings_folders(environment)
    in_codex = codex.glob(f"sessions/*/*/*/rollout-*-{session}.jsonl")
    return next(in_codex if tool == "codex" else claude.glob(f"projects/*/{session}.jsonl"), None)


def read_last_reply(file: Path) -> Reply | None:
    """
    From the end of the record, because this is asked after every step. Nothing when the session was shortened after
    its last answer, or when the file can't be read.
    """
    with suppress(OSError), file.open("rb") as record:
        end, size, rest = record.seek(0, os.SEEK_END), FIRST_PART, b""
        while end:
            start = max(0, end - size)
            record.seek(start)
            part = record.read(end - start) + rest
            # The first line can be the end of a longer one, which the next part completes.
            rest, _, whole = part.partition(b"\n") if start else (b"", b"", part)
            for line in reversed(whole.split(b"\n")):
                found = add_line(Record(), line)
                if found.last or found.shortened:
                    return found.last
            end, size = start, size * 2
    return None


def read_record(file: Path, kept: Path | None = None) -> Record:
    """
    The whole of it. Where a file is given to keep that in, the next time only what is new gets read. It holds nothing
    when the record can't be read.
    """
    record, at = read_kept(kept, file) if kept else (Record(), 0)
    with suppress(OSError), file.open("rb") as lines:
        if os.fstat(lines.fileno()).st_size < at:  # it was written anew
            record, at = Record(), 0
        lines.seek(at)
        before = at
        for line in lines:
            if not line.endswith(b"\n"):  # half a line, which is whole the next time
                break
            record, at = add_line(record, line), at + len(line)
        if kept and at != before:
            write_whole(kept, [str(file), at, record])
    return record


def read_kept(kept: Path, file: Path) -> tuple[Record, int]:
    with suppress(OSError, ValueError, TypeError):  # none yet, or damaged
        name, at, (shortened, first, last, *times) = json.loads(kept.read_text(encoding="utf-8"))
        if name == str(file):
            return Record(shortened, first and Reply(*first), last and Reply(*last), *times), int(at)
    return Record(), 0


def add_line(record: Record, line: bytes) -> Record:
    """
    What is known with this line too.
    """
    if not COUNTS.search(line):
        return record
    with suppress(ValueError):  # half a line, or one of another shape
        entry = json.loads(line.decode("utf-8", errors="replace"))
        kind = pick(entry, str, "type")
        if is_shortening(entry):
            return Record(record.shortened + 1, None, None, find_time(entry), record.worked_at)
        if is_step(kind, entry):
            record = record._replace(worked_at=find_time(entry))
        reply = read_reply(entry)
        if reply:
            return record._replace(first=record.first or reply, last=reply)
    return record


def is_shortening(entry: dict[str, Any]) -> bool:
    return entry.get("type") == "compacted" or (
        entry.get("type") == "system" and entry.get("subtype") == "compact_boundary"
    )


def read_reply(entry: dict[str, Any]) -> Reply | None:
    """
    An answer of the agent itself, and not of a helper that it started.
    """
    kind = entry.get("type")
    with suppress(ValueError):  # such as one of Codex with only news about the limits of the plan
        if kind == "assistant" and not entry.get("isSidechain"):
            return read_claude_reply(entry)
        if kind == "event_msg" and pick(entry, str, "payload", "type") == "token_count":
            return read_codex_reply(entry)
    return None


def is_step(kind: str, entry: dict[str, Any]) -> bool:
    if kind == "response_item":
        return pick(entry, str, "payload", "type").endswith("_call")
    content = pick(entry, dict, "message").get("content") if kind == "assistant" else None
    parts = content if isinstance(content, list) and not entry.get("isSidechain") else []
    return any(isinstance(part, dict) and part.get("type") == "tool_use" for part in parts)


def find_time(entry: dict[str, Any]) -> float:
    try:
        return read_time(str(entry.get("timestamp")))
    except ValueError:
        return UNKNOWN
