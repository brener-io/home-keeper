"""
Which job answers what the tool of an agent tells.
"""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping
from typing import Any

from keeper.agent import find_skill, is_typed_by_an_agent
from keeper.answers import take_yes
from keeper.check import check_saved_note
from keeper.errors import SetupError
from keeper.event import MOST_BYTES, NOTHING, Verdict, find_switched_on, print_at_start
from keeper.handoff import OFFER, bring_home, pick_up, take_answer, use_handoff
from keeper.model import IN_A_SWEEP
from keeper.model_yes import take_model
from keeper.outgoing import look_before_sending, read_ahead
from keeper.reminder import remind
from keeper.renew_at_start import renew_by_itself
from keeper.review import look_before_push, say_what_waits, see_other_review
from keeper.settings import is_in_use, is_pick_up_on, is_reminder_on
from keeper.skills import notice_skills, take_skip
from keeper.sweep import pass_findings_on, sweep
from keeper.wording import shorten_line
from keeper.written import keep_what_was_written


def start(event: dict[str, Any], environment: Mapping[str, str]) -> int:
    """
    When a session starts: what waits for it, and that the agent may offer a handoff of its own.
    """
    renewed = NOTHING
    try:
        project = find_switched_on(event, is_in_use)
        if not project:
            return 0
        root, config = project
        renewed = renew_by_itself(root, config, event, environment)  # first, because a handoff is used up by a pick-up
        agent, person = pick_up(root, config, event) if is_pick_up_on(config) else NOTHING
    except (SetupError, OSError) as reason:
        failed = f"home-keeper: no handoff could be picked up: {shorten_line(str(reason))}"
        print_at_start(renewed.agent, "\n".join(filter(None, (renewed.person, failed))))
        return 0
    person = "\n".join(filter(None, (renewed.person, person)))
    # A session that goes on from an earlier one has it already, and in one that an agent started nobody can answer.
    is_offered = is_reminder_on(config) and event.get("source") != "resume"
    skill = find_skill(root, environment, "home-handoff/SKILL.md") if is_offered else ""
    if skill and not is_typed_by_an_agent(environment):
        with_offer = "\n\n".join(filter(None, (agent, OFFER.format(skill=skill))))
        agent = with_offer if len(with_offer.encode()) <= MOST_BYTES else agent
    if event.get("source") in ("startup", "clear") and not is_typed_by_an_agent(environment):
        room = MOST_BYTES - len(f"{agent}\n\n".encode())
        skills = notice_skills(root, config, environment, room)
        agent, person = (
            "\n\n".join(filter(None, (agent, skills.agent))),
            "\n".join(filter(None, (person, skills.person))),
        )
    if event.get("source") != "compact" and not is_typed_by_an_agent(environment):
        room = MOST_BYTES - len(f"{agent}\n\n".encode())
        agent = "\n\n".join(filter(None, (agent, say_what_waits(root, config, environment, room=room))))
    with_renewed = "\n\n".join(filter(None, (agent, renewed.agent)))
    agent = with_renewed if len(with_renewed.encode()) <= MOST_BYTES else agent
    if agent or person:
        print_at_start(agent, person)
    return 0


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


def hook(can_wake: bool) -> int:
    if os.environ.get(IN_A_SWEEP):
        return 0
    try:
        event = json.load(sys.stdin)
        if not isinstance(event, dict):
            raise ValueError("no object")
    except ValueError:
        return tell_what_failed("it couldn't read what the tool told it")
    try:
        return answer_event(event, can_wake)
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
        return start(event, os.environ)
    if name == "UserPromptSubmit":
        use_handoff(event)
        said = (
            take_yes(event, os.environ)
            or take_answer(event, os.environ)
            or take_model(event, os.environ)
            or take_skip(event, os.environ)
        )
        return pass_findings_on(event, said, remind(event, os.environ))
    if name == "Stop":
        return sweep(event, can_wake)
    keep_what_was_written(event)
    return check_saved_note(event)
