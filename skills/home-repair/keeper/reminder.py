"""
When to remind the person.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from keeper.agent import TOOLS, find_own_tool, name_command
from keeper.errors import SetupError
from keeper.event import find_switched_on, is_asking_for_handoff, name_tool
from keeper.fullness import find_full_session, mark_once
from keeper.session_record import find_record, read_record
from keeper.settings import CONFIG, is_reminder_on, is_saving_on, load_config_or_defaults
from keeper.window import find_shortening_point


def remind(event: dict[str, Any], environment: Mapping[str, str]) -> str:
    """
    With the person's message: say once that the session gets shortened soon, and once more each time after it was, also
    when it is nearly full again at once. Nothing is said where that can't be known.
    """
    try:
        project = find_switched_on(event, is_reminder_on)
    except SetupError:  # wrong settings, which the start of a session tells
        return ""
    if not project or is_saving_on(project.config):  # then missed_handoff.py speaks, and only if nothing was saved
        return ""
    full = find_full_session(*project, event, environment)
    if not full:
        return ""
    if full.percent >= 100 and not full.from_the_start:  # it got past the point, so it is shortened somewhere else
        return ""
    if not mark_once(project.root, event, "reminded", full.shortened):
        return ""
    if is_asking_for_handoff(event):
        return ""  # the person does it already
    how_full = (
        f"was just shortened and is already {full.percent}% of the way to the next time"
        if full.from_the_start
        else f"is {full.percent}% of the way to where it gets shortened"
    )
    return (
        f"home-keeper: this session {how_full}."
        f" To go on in a new one without losing anything, type"
        f" {name_command(project.root, name_tool(event) == 'codex', environment, 'home-handoff')}"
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
            "home-keeper: nobody can say where this session gets shortened, or it never is. Nothing is saved by itself,"
            f" and no reminder comes, until handoff.shortened_at in {CONFIG} gives that point, in tokens."
        )
        return 0
    who = f"{CONFIG} says that a session is shortened" if given else f"{TOOLS[tool]} shortens this session"
    print(f"home-keeper: {who} at about {point:,} tokens.")
    figure = f"{point * percent // 100:,} tokens"
    what = "With the automatic handoff on, the agent saves one"
    if is_saving_on(config):
        what = "The agent saves a handoff"
    elif is_reminder_on(config):
        what = "The reminder comes"
    print(f"{what} at {percent}% of that, {figure}. handoff.remind_at_percent sets that.")
    return 0
