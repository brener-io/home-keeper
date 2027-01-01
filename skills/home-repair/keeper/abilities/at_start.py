"""
Tells the person once, when a conversation starts, what this version can do that nobody here was asked about.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import suppress
from itertools import islice
from pathlib import Path
from typing import Any

from keeper.abilities.new_in import Ability
from keeper.abilities.offers import A_PLAN, Offer, explain_to_person, find_answers, find_offers, keep_startable
from keeper.abilities.unasked import SAID_ABOUT_ABILITIES, find_unasked
from keeper.event import MOST_BYTES, MOST_WAITING, NOTHING, Told
from keeper.person import explain_terminal
from keeper.said import forget_damaged, keep_said, read_said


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
        able = [one for _, one in keep_startable(root, waiting, environment)]
        offers = dict(enumerate(islice(find_what_can_look(root, config, able), MOST_WAITING), len(said) + 1))
        if not offers:
            return NOTHING
        told = explain_offers(root, offers, environment)
        if len(told.agent.encode()) > room:
            return NOTHING
        keep_said(root, SAID_ABOUT_ABILITIES, [offer.ability.name for offer in offers.values()])
    except Exception:  # a look can go wrong in any way, and a session never fails because of it
        return NOTHING
    return told


def find_what_can_look(root: Path, config: dict[str, Any], abilities: list[Ability]) -> Iterator[Offer]:
    """
    Without those whose look goes wrong: they wait until it works, and setup names them.
    """
    for ability in abilities:
        offers: list[Offer] = []
        with suppress(Exception):  # a look can go wrong in any way, and the others are still said
            offers += find_offers(root, config, [ability])
        yield from offers


def explain_offers(root: Path, offers: dict[int, Offer], environment: Mapping[str, str]) -> Told:
    about = "home-keeper: new since this project was set up:"
    about += "".join(f"\n- {number}: {offer.line}." for number, offer in offers.items())
    answers = find_answers(root, offers, environment)
    no = (
        f"they type {answers.no} as their whole message to you."
        if answers.no
        else explain_terminal(answers.no_in_terminal)
    )
    return Told(
        f"{about}\nAt the end of your next reply, whatever it is about, tell the person this once, and leave it to"
        f" them. For it, they type {answers.yes} {A_PLAN} their yes. For a no {no}",
        f"{about}\n{explain_to_person(answers, ' This comes only once.')}",
    )
