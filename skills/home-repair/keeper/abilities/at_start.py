"""
Tells the person once, when a conversation starts, what this version can do that nobody here was asked about.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from itertools import islice
from pathlib import Path
from typing import Any, NamedTuple

from keeper.abilities.new_in import NEW_IN, Ability
from keeper.agent import is_codex_at_work, name_command
from keeper.copies.arrival import find_arrived
from keeper.event import MOST_BYTES, MOST_WAITING, NOTHING, Told
from keeper.git import is_try_out
from keeper.said import forget_damaged, keep_said, read_said
from keeper.wording import join_words

SAID_ABOUT_ABILITIES = "abilities.json"  # in the work folder


class Offer(NamedTuple):
    ability: Ability
    line: str


def notice_abilities(
    root: Path, config: dict[str, Any], environment: Mapping[str, str], room: int = MOST_BYTES
) -> Told:
    """
    What is new, fits this project and wasn't said yet. It is marked before it is said, so that it comes only once.
    """
    setup = config["setup"]
    if not (setup["done"] and setup["notice_new"]):
        return NOTHING
    brought = [(version, one) for version, some in sorted(NEW_IN.items()) for one in some]
    new = [(version, one) for version, one in brought if version > setup["asked_up_to"]]
    try:
        # With a damaged memory nobody knows what was said, so this conversation stays quiet and the next begins anew
        if not new or is_try_out(root) or forget_damaged(root, SAID_ABOUT_ABILITIES):
            return NOTHING
        said = read_said(root, SAID_ABOUT_ABILITIES)
        waiting = [(version, one) for version, one in new if one.name not in said]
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
    return Told(
        f"{about}\nAt the end of your next reply, whatever it is about, tell the person this once, and leave it to"
        f" them. For it, they type {skill} {plan} their yes.",
        f"{about}\nType {skill} {plan} your yes. This comes only once.",
    )
