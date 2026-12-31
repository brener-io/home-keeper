"""
When the person hears that a conversation is worn out, and what to do before clearing it.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from keeper.agent import name_session
from keeper.git import find_changed_files, find_places
from keeper.handoffs.fullness import Full, mark_once
from keeper.handoffs.kept import find_newest

WORN_OUT = "home-keeper: This conversation is worn out. Your handoff is saved. Type /clear {when}."
CAREFULLY = "once all your files are committed and nothing runs in the background"


def say_worn_out(root: Path, event: dict[str, Any], full: Full) -> str:
    """
    At the end of a reply, once after each shortening that left no room. Only a handoff from after it counts as saved.
    It never says to clear where the skill home-handoff would call that not safe yet.
    """
    handoff = find_newest(find_places(root), name_session(event)) if full.from_the_start else None
    if not handoff or handoff.saved < full.shortened_at:
        return ""
    # /clear ends what still runs. When that is done the agent starts a reply by itself, and its end comes here again.
    if event.get("background_tasks") or event.get("session_crons"):
        return ""
    is_known = event.get("background_tasks") is not None  # Codex never tells
    # Git ends the folder of another worktree with a slash.
    has_loose_files = any(not path.endswith("/") for path in find_changed_files(root))
    when = "now" if is_known and not has_loose_files else CAREFULLY
    return WORN_OUT.format(when=when) if mark_once(root, event, "worn", full.shortened) else ""
