"""
Which job answers what the tool of an agent tells.
"""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping
from typing import Any

from keeper.abilities.unasked import NEW_ABILITIES
from keeper.check import check_saved_note
from keeper.event import Verdict
from keeper.handoffs.automatic import ask_to_save, begin_reply
from keeper.handoffs.kept import bring_home
from keeper.handoffs.old import take_answer
from keeper.handoffs.reminder import remind
from keeper.handoffs.save_and_give import use_handoff
from keeper.model_use.ask import IN_A_SWEEP
from keeper.model_use.yes import take_model
from keeper.privacy.answers import take_yes
from keeper.privacy.outgoing import look_before_sending, read_ahead
from keeper.privacy.sweep import pass_findings_on, sweep
from keeper.privacy.written import keep_what_was_written
from keeper.reviews.before_push import look_before_push, see_other_review
from keeper.session_start import answer_start
from keeper.skills import ABOUT_SKILLS
from keeper.turn_down import take_no
from keeper.wording import shorten_line


def answer_before_command(event: dict[str, Any], environment: Mapping[str, str]) -> int:
    """
    Turn back a push once, when it has code that nobody reviewed. Then look at the text that the command sends. A tool
    reads only one answer, so what both say goes in one.
    """
    push = look_before_push(event, environment)
    text = Verdict() if push.held else look_before_sending(event)
    held = push.held or text.held
    said = [one for one in (push.said, text.said) if one]
    if held:  # what isn't run needs no line
        output = {"permissionDecision": "deny", "permissionDecisionReason": held}
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", **output}}))
    elif said:
        output = {"additionalContext": "\n".join(f"{one} Tell the person." for one in said)}
        answer = {"systemMessage": "\n".join(said), "hookSpecificOutput": {"hookEventName": "PreToolUse", **output}}
        print(json.dumps(answer))
    return 0


def hook(can_wake: bool, saves: bool = False) -> int:
    if os.environ.get(IN_A_SWEEP):
        return 0
    try:
        event = json.load(sys.stdin)
        if not isinstance(event, dict):
            raise ValueError("no object")
    except ValueError:
        return tell_what_failed("it couldn't read what the tool told it")
    try:
        return ask_to_save(event, os.environ) if saves else answer_event(event, can_wake)
    except OSError as reason:  # such as its own folder, when that can't be written in
        return tell_what_failed(shorten_line(str(reason)))


def tell_what_failed(why: str) -> int:
    """
    Codex shows this line to the person with every event. Claude Code leaves it out for a hook that runs in the
    background, and shows it for the others. Both call a hook that ends with an error broken.
    """
    print(json.dumps({"systemMessage": f"home-keeper: this step wasn't checked: {why}. Work goes on."}))
    return 0


def answer_event(event: dict[str, Any], can_wake: bool) -> int:
    name = event.get("hook_event_name")
    if name in ("SessionStart", "UserPromptSubmit", "Stop"):
        bring_home(event)
    if name in ("PreToolUse", "UserPromptSubmit"):
        see_other_review(event)
    if name == "PreToolUse":
        read_ahead(event)
        return answer_before_command(event, os.environ)
    if name == "SessionStart":
        return answer_start(event, os.environ)
    if name == "UserPromptSubmit":
        use_handoff(event)
        begin_reply(event, os.environ)
        said = (
            take_yes(event, os.environ)
            or take_answer(event, os.environ)
            or take_model(event, os.environ)
            or take_no(event, os.environ, ABOUT_SKILLS)
            or take_no(event, os.environ, NEW_ABILITIES)
        )
        return pass_findings_on(event, said, remind(event, os.environ))
    if name == "Stop":
        return sweep(event, can_wake)
    keep_what_was_written(event)
    return check_saved_note(event)
