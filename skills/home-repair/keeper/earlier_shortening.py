"""
When a session was shortened before the shortening that it hears of now.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from keeper.records import pick, read_time
from keeper.window import read_claude_reply, read_codex_reply

COUNTS = re.compile('"(?:assistant|compact_boundary|compacted|token_count)"')  # a line that can say something here


def find_earlier_shortening(record: Path) -> float | None:
    """
    When it was, from what Claude Code or Codex wrote down of the session. It is 0 when this is the first one, and None
    when nobody can say. Two without a reply in between count as one, because nothing was done there.
    """
    before, last, has_replied, was_ever_used = 0.0, 0.0, False, False
    try:
        with record.open(encoding="utf-8", errors="replace") as lines:
            for line in filter(COUNTS.search, lines):  # a record can be very long, and most of it is something else
                entry = read_entry(line)
                if is_shortening(entry):
                    before = last if has_replied else before
                    last, has_replied = read_time(pick(entry, str, "timestamp")), False
                elif is_reply(entry):
                    has_replied = was_ever_used = True
    except (OSError, ValueError):  # it isn't there, or a shortening has no time that can be read
        return None
    if not was_ever_used:  # so it has a form that isn't known here
        return None
    # Codex writes a shortening down before it tells the hook, so the last one is this one. Claude Code does it after
    # that, so there the last one is the one before. A reply since then tells which.
    return last if has_replied else before


def read_entry(line: str) -> dict[str, Any]:
    try:
        return pick(json.loads(line), dict)
    except ValueError:  # half a line, or one of another shape
        return {}


def is_shortening(entry: dict[str, Any]) -> bool:
    return entry.get("type") == "compacted" or (
        entry.get("type") == "system" and entry.get("subtype") == "compact_boundary"
    )


def is_reply(entry: dict[str, Any]) -> bool:
    try:
        if entry.get("type") == "assistant":
            return bool(read_claude_reply(entry))
        return pick(entry, str, "payload", "type") == "token_count" and bool(read_codex_reply(entry))
    except ValueError:  # such as one of Codex with only news about the limits of the plan
        return False
