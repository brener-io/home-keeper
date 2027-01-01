"""
Tells the person once, when a conversation starts, what this version can do that nobody here was asked about.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from itertools import islice
from pathlib import Path
from typing import Any, NamedTuple

from keeper.abilities.new_in import Ability
from keeper.abilities.unasked import NEW_ABILITIES, SAID_ABOUT_ABILITIES, find_unasked
from keeper.agent import is_codex_at_work, name_command
from keeper.agent_hooks.read import find_hooks
from keeper.copies.arrival import find_arrived
from keeper.event import MOST_BYTES, MOST_WAITING, NOTHING, Told
from keeper.person import explain_terminal
from keeper.said import forget_damaged, keep_said, read_said
from keeper.settings import OWN_COMMAND
from keeper.wording import join_words


class Offer(NamedTuple):
    ability: Ability
    line: str


def notice_abilities(
    root: Path, config: dict[str, Any], environment: Mapping[str, str], room: int = MOST_BYTES
) -> Told:
    """
    What is new, fits this project and wasn't said yet. It is marked before it is said, so that it comes only once.
    """
    if not config["setup"]["notice_new"]:
        return NOTHING
    try:
        unasked = find_unasked(root, config)
        # With a damaged memory nobody knows what was said, so this conversation stays quiet and the next begins anew
        if not unasked or forget_damaged(root, SAID_ABOUT_ABILITIES):
            return NOTHING
        said = read_said(root, SAID_ABOUT_ABILITIES)
        waiting = [(version, one) for version, one in unasked if one.name not in said]
        # The skills on this computer do the work, and they can be older than the copy in the project
        arrived = find_arrived(root, environment) if waiting else []
        able = [one for version, one in waiting if arrived and version <= arrived[0].version]
        offers = dict(enumerate(islice(find_offers(root, config, able), MOST_WAITING), len(said) + 1))
        if not offers:
            return NOTHING
        told = explain_offers(root, offers, environment)
        if len(told.agent.encode()) > room:
            return NOTHING
        keep_said(root, SAID_ABOUT_ABILITIES, [offer.ability.name for offer in offers.values()])
    except Exception:  # a look can go wrong in any way, and a session never fails because of it
        return NOTHING
    return told


def find_offers(root: Path, config: dict[str, Any], abilities: Iterable[Ability]) -> Iterator[Offer]:
    """
    What fits this project.
    """
    for ability in abilities:
        if count := ability.look(root, config):
            yield Offer(ability, ability.sentence.format(count=count))


def explain_offers(root: Path, offers: dict[int, Offer], environment: Mapping[str, str]) -> Told:
    about = "home-keeper: new since this project was set up:"
    about += "".join(f"\n- {number}: {offer.line}." for number, offer in offers.items())
    in_codex = is_codex_at_work(environment)
    numbers: dict[str, list[str]] = {}
    for number, offer in offers.items():
        numbers.setdefault(name_command(root, in_codex, environment, offer.ability.skill), []).append(str(number))
    skill = " or ".join(
        f"{command} for {join_words(some)}" if len(numbers) > 1 else command for command, some in numbers.items()
    )
    plan = "to see a plan, which changes nothing before"
    ask = (
        f"{about}\nAt the end of your next reply, whatever it is about, tell the person this once, and leave it to"
        f" them. For it, they type {skill} {plan} their yes. For a no"
    )
    answer = f"{about}\nType {skill} {plan} your yes"
    no = f'"{NEW_ABILITIES.name_message(offers)}"'
    if hears_messages(root, in_codex, environment):
        return Told(
            f"{ask} they type {no} as their whole message to you.",
            f"{answer}, or {no} to leave it. This comes only once.",
        )
    command = NEW_ABILITIES.name_command(offers)
    return Told(
        f"{ask} {explain_terminal(command)}",
        f"{answer}. This comes only once. To leave it, run this in the project, in a new terminal window that no agent"
        f" started: {OWN_COMMAND} {command}",
    )


def hears_messages(root: Path, in_codex: bool, environment: Mapping[str, str]) -> bool:
    """
    This line needs only the hook for a start, and not the one that brings the person's messages.
    """
    hooks, _ = find_hooks(root, "codex" if in_codex else "claude", environment)
    return any(hook.event == "UserPromptSubmit" and hook.is_right() for hook in hooks)
