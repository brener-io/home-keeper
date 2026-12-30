"""
When the agent has to save a handoff that nobody asked for.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from contextlib import suppress
from typing import Any

from keeper.agent import find_skill
from keeper.errors import SetupError
from keeper.event import find_switched_on, name_tool
from keeper.fullness import find_full_session, mark_once
from keeper.kept_handoffs import find_marks_of_saving
from keeper.settings import is_saving_on

# The skill says how, so that it is written in one place. This costs a part of the room that is left, so it is short.
ASK = (
    "home-keeper: this session is {percent}% of the way to where it gets shortened, so save a handoff now. The person"
    ' didn\'t ask for it. Read {skill} and follow what is under "Save without being asked". Then tell the person'
    ' "Handoff saved."'
)


def ask_to_save(event: dict[str, Any], environment: Mapping[str, str]) -> int:
    """
    At the end of a reply: let the agent go on with this one thing, once each time that the session fills up.
    """
    text = write_request(event, environment)
    if not text:
        return 0
    if name_tool(event) == "codex":  # which knows no other way to go on
        print(json.dumps({"decision": "block", "reason": text}))
    else:  # which shows the other way to the person as an error
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "Stop", "additionalContext": text}}))
    return 0


def begin_reply(event: dict[str, Any]) -> None:
    """
    With the person's message: what was saved before it doesn't count for the reply that starts now.
    """
    with suppress(SetupError, OSError):  # wrong settings, or Git can't say. The start of a session tells
        project = find_switched_on(event, is_saving_on)
        for mark in find_marks_of_saving(project.root, event) if project else []:
            mark.unlink(missing_ok=True)


def write_request(event: dict[str, Any], environment: Mapping[str, str]) -> str:
    if event.get("stop_hook_active"):  # a hook let it go on already, this one or another
        return ""
    try:
        project = find_switched_on(event, is_saving_on)
    except SetupError:  # wrong settings, which the start of a session tells
        return ""
    if not project:
        return ""
    full = find_full_session(*project, event, environment)
    skill = find_skill(project.root, environment, "home-handoff/SKILL.md") if full else ""
    # The mark comes before the question, so a save that fails isn't asked for again and again.
    if not full or not skill or not mark_once(project.root, event, "asked", full.shortened):
        return ""
    if find_marks_of_saving(project.root, event):  # the person asked for one in this reply
        return ""
    return ASK.format(percent=full.percent, skill=skill)
