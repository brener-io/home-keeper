"""
When the agent has to save a handoff that nobody asked for.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any

from keeper.agent import find_session_file, find_skill, name_session
from keeper.errors import SetupError
from keeper.event import NOTHING, Project, Told, find_switched_on, name_tool
from keeper.files import open_work_folder
from keeper.fullness import Full, find_full_session, has_room, mark_once
from keeper.git import find_main_folder, find_places, find_root_without_git
from keeper.kept_handoffs import find_marks_of_saving, find_newest
from keeper.settings import is_saving_on

AGAIN_AT = 90  # percent: the second point, for what happened since the first
# The skill says how, so that it is written in one place. This costs a part of the room that is left, so it is short.
ASK = (
    "home-keeper: this session is {percent}% of the way to where it gets shortened, so save a handoff now. The person"
    ' didn\'t ask for it. Read {skill} and follow what is under "Save without being asked". Then tell the person'
    ' "Handoff saved."{after}'
)
WORN_OUT = "home-keeper: This conversation is worn out. Your handoff is saved. Type /clear now."


def ask_to_save(event: dict[str, Any], environment: Mapping[str, str]) -> int:
    """
    After a step and at the end of a reply: let the agent do this one thing, once for each of the two points and again
    each time that the session fills up.
    """
    try:
        told = decide(event, environment)
    except (SetupError, OSError):  # wrong settings, or Git can't say. The start of a session tells
        return 0
    name = event.get("hook_event_name")
    if told.person:
        print(json.dumps({"systemMessage": told.person}))
    elif told.agent and name == "Stop" and name_tool(event) == "codex":  # which knows no other way to go on
        print(json.dumps({"decision": "block", "reason": told.agent}))
    elif told.agent:  # at the end of a reply, Claude Code shows the other way to the person as an error
        print(json.dumps({"hookSpecificOutput": {"hookEventName": name, "additionalContext": told.agent}}))
    return 0


def decide(event: dict[str, Any], environment: Mapping[str, str]) -> Told:
    project = find_switched_on(event, is_saving_on, find_root_without_git)
    if not project or has_room(*project, event, environment):  # as after most steps
        return NOTHING
    full = find_past_the_point(project, event, environment)
    if not full:
        return NOTHING
    at_the_end = event.get("hook_event_name") == "Stop"
    # When a hook let a reply go on already, this one or another, it isn't held up again.
    text = "" if at_the_end and event.get("stop_hook_active") else write_request(project, event, environment, full)
    if text or not at_the_end:
        return Told(agent=text)
    return Told(person=say_worn_out(project.root, event, full))


def begin_reply(event: dict[str, Any], environment: Mapping[str, str]) -> None:
    """
    With the person's message: what was saved before it doesn't count for the reply that starts now. When that message
    asks for a handoff, nobody has to ask the agent in the middle of it.
    """
    with suppress(SetupError, OSError):  # wrong settings, or Git can't say. The start of a session tells
        project = find_switched_on(event, is_saving_on)
        for mark in find_marks_of_saving(project.root, event) if project else []:
            mark.unlink(missing_ok=True)
        if project and "home-handoff" in str(event.get("prompt")):
            full = find_past_the_point(project, event, environment)
            if full:
                pass_points(project, event, full)


def find_past_the_point(project: Project, event: dict[str, Any], environment: Mapping[str, str]) -> Full | None:
    kept = find_session_file(open_work_folder(find_main_folder(project.root)), event, "record")
    return find_full_session(*project, event, environment, kept)


def write_request(project: Project, event: dict[str, Any], environment: Mapping[str, str], full: Full) -> str:
    skill = find_skill(project.root, environment, "home-handoff/SKILL.md")
    # The mark comes before the question, so a save that fails isn't asked for again and again.
    if not skill or not pass_points(project, event, full):
        return ""
    after = "" if event.get("hook_event_name") == "Stop" else " and go on with your work."
    return ASK.format(percent=full.percent, skill=skill, after=after)


def pass_points(project: Project, event: dict[str, Any], full: Full) -> bool:
    """
    Mark the points that the session passed. Returns whether it is time to save: at a point that wasn't marked yet,
    unless all is in the handoff already. Then the second point stays open, for the work that can still come.
    """
    root = project.root
    is_new = not is_all_saved(root, event, full)
    if is_new and full.percent >= max(AGAIN_AT, project.config["handoff"]["remind_at_percent"]):
        is_due = mark_once(root, event, "asked-again", full.shortened)
        mark_once(root, event, "asked", full.shortened)  # both at once is one time
        return is_due
    return mark_once(root, event, "asked", full.shortened) and is_new


def is_all_saved(root: Path, event: dict[str, Any], full: Full) -> bool:
    """
    A handoff was saved since the person's last message, and the agent took no step after it.
    """
    saved = [mark.stat().st_mtime for mark in find_marks_of_saving(root, event)]
    return bool(saved) and max(saved) > max(full.worked_at, full.shortened_at)


def say_worn_out(root: Path, event: dict[str, Any], full: Full) -> str:
    """
    To the person, once after each shortening that left no room. Only a handoff from after it counts as saved.
    """
    handoff = find_newest(find_places(root), name_session(event)) if full.from_the_start else None
    if not handoff or handoff.saved < full.shortened_at:
        return ""
    return WORN_OUT if mark_once(root, event, "worn", full.shortened) else ""
