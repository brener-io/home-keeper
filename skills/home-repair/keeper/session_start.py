"""
Puts together what a session gets to hear when it starts.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from keeper.abilities.at_start import notice_abilities
from keeper.agent import find_skill, is_typed_by_an_agent
from keeper.copies.renew_at_start import renew_by_itself
from keeper.errors import SetupError
from keeper.event import MOST_BYTES, NOTHING, Told, find_switched_on, print_at_start
from keeper.handoffs.missed import say_not_saved
from keeper.handoffs.save_and_give import ASK_LATER, NO_SKILL, OFFER, is_given_back, pick_up
from keeper.reviews.before_push import say_what_waits
from keeper.settings import is_in_use, is_pick_up_on, is_reminder_on, is_saving_on
from keeper.skills import notice_skills
from keeper.wording import shorten_line

BETWEEN = "\n\n"  # two things that the agent gets


def answer_start(event: dict[str, Any], environment: Mapping[str, str]) -> int:
    try:
        project = find_switched_on(event, is_in_use)
    except SetupError as reason:
        print_at_start("", f"home-keeper: nothing could be done for this session: {shorten_line(str(reason))}")
        return 0
    told = gather(*project, event, environment) if project else NOTHING
    if any(told):
        print_at_start(*told)
    return 0


def gather(root: Path, config: dict[str, Any], event: dict[str, Any], environment: Mapping[str, str]) -> Told:
    """
    What waits for the session, and that the agent may offer a handoff of its own. The renewal goes first, because a
    handoff is used up by a pick-up. Its text for the agent comes last, because of all of them it can best be missed.
    """
    renewed = renew_by_itself(root, config, event, environment)
    try:
        picked = pick_up(root, config, event) if is_pick_up_on(config) else NOTHING
        was_shortened = event.get("source") == "compact" and is_saving_on(config)
        # The shortening can come right after the second question, before the agent can answer it. That is no loss.
        is_lost = was_shortened and not is_given_back(picked)
        missed = say_not_saved(root, event, environment) if is_lost else ""
    except (SetupError, OSError) as reason:
        failed = f"home-keeper: no handoff could be picked up: {shorten_line(str(reason))}"
        return Told(renewed.agent, join_lines(renewed.person, failed))
    told = Told(picked.agent, join_lines(renewed.person, picked.person, missed))
    if not is_typed_by_an_agent(environment):  # in a session that an agent started, nobody can answer
        source = event.get("source")
        is_saved = is_saving_on(config)
        skill = find_skill(root, environment, "home-handoff/SKILL.md") if is_saved or is_reminder_on(config) else ""
        if skill and source != "resume":  # one that goes on from an earlier one has the offer already
            told = add(told, Told((f"{OFFER}{ASK_LATER}" if is_saved else OFFER).format(skill=skill)))
        elif is_saved and not skill and source != "compact":
            told = add(told, Told(person=NO_SKILL))
        if source in ("startup", "clear"):
            told = add(told, notice_skills(root, config, environment, count_room(told)))
            told = add(told, notice_abilities(root, config, environment, count_room(told)))
        if source != "compact":
            told = add(told, Told(say_what_waits(root, config, environment, room=count_room(told))))
    return add(told, Told(renewed.agent))


def add(told: Told, more: Told) -> Told:
    """
    What the agent gets is left out when it doesn't fit any more, because both tools would cut the whole of it short.
    """
    agent = BETWEEN.join(filter(None, (told.agent, more.agent)))
    return Told(agent if len(agent.encode()) <= MOST_BYTES else told.agent, join_lines(told.person, more.person))


def count_room(told: Told) -> int:
    return MOST_BYTES - len(f"{told.agent}{BETWEEN}".encode())


def join_lines(*lines: str) -> str:
    return "\n".join(filter(None, lines))
