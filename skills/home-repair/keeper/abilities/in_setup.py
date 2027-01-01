"""
Shows setup all that is new in a project, said before or not, and apart from that what was turned down.
"""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any

from keeper.abilities.new_in import NEW_IN, Ability
from keeper.abilities.offers import Offer, explain_to_person, find_answers, find_offers
from keeper.abilities.unasked import SAID_ABOUT_ABILITIES, find_unasked
from keeper.agent import is_codex_at_work, name_command
from keeper.agent_hooks.write import find_off
from keeper.copies.arrival import find_arrived
from keeper.copies.state import State, look_at_copy
from keeper.said import keep_said
from keeper.settings import load_config
from keeper.wording import join_words, show


def show_new(root: Path, environment: Mapping[str, str]) -> int:
    """
    It answers also with setup.notice_new off, because here the person asked.
    """
    config = load_config(root)
    if not config["setup"]["done"]:
        show("new here", ["setup.done isn't true yet, so setup still asks about everything."])
        return 0
    off = find_off(root, config)
    # A new switch has a message of its own in setup, so it is named once, as a switch
    abilities = [(version, one) for version, one in find_unasked(root, config) if one.name not in off.new]
    new = list_abilities(root, config, abilities, environment)
    if off.new:
        new.append(f"switches that are off, and nobody was asked about: {join_words(off.new)}")
    show("new since this project was set up", new or ["nothing."])
    turned_down = [describe_turned_down(root, config, name, environment) for name in config["setup"]["turned_down"]]
    if off.asked:
        turned_down.append(f"switches that are off: {join_words(off.asked)}")
    show("turned down, and still there when the person asks for it", turned_down)
    return 0


def list_abilities(
    root: Path, config: dict[str, Any], abilities: list[tuple[int, Ability]], environment: Mapping[str, str]
) -> list[str]:
    """
    A line for each that fits, with its number, and then what the person types.
    """
    copy = look_at_copy(root)
    if copy.state is State.OWN:  # the skills do the work, and they can be older than the copy that runs now
        arrived = find_arrived(root, environment)
        abilities = [(version, one) for version, one in abilities if arrived and version <= arrived[0].version]
    found: list[Offer] = []
    broken: list[str] = []
    for _, ability in abilities:
        try:
            found += find_offers(root, config, [ability])
        except Exception as problem:  # a look can go wrong in any way, and the person still gets the rest
            broken.append(f"{ability.name}: nobody can see whether it fits here: {problem}")
    if not found:
        return broken
    try:
        said = keep_said(root, SAID_ABOUT_ABILITIES, [offer.ability.name for offer in found])
    except OSError as problem:  # without a number nobody can say no to it
        return [*(f"{offer.line}." for offer in found), *broken, f"these got no number: {problem}"]
    offers = {said[offer.ability.name]: offer for offer in found}
    # The copy takes the no, and an older one doesn't know what it is about
    versions = {ability.name: version for version, ability in abilities}
    is_older = copy.state not in (State.OWN, State.LINK) and any(
        versions[offer.ability.name] > copy.version for offer in found
    )
    later = " A no can be kept once the copy in this project is renewed." if is_older else ""
    answers = find_answers(root, offers, environment)
    return [
        *(f"{number}: {offer.line}." for number, offer in offers.items()),
        *broken,
        explain_to_person(answers, later),
    ]


def describe_turned_down(root: Path, config: dict[str, Any], name: str, environment: Mapping[str, str]) -> str:
    ability = next((one for some in NEW_IN.values() for one in some if one.name == name), None)
    if not ability:
        return f"{name}. This version doesn't know it."
    skill = name_command(root, is_codex_at_work(environment), environment, ability.skill)
    with suppress(Exception):  # a look can go wrong in any way, and the person can still ask for it
        for offer in find_offers(root, config, [ability]):
            return f"{name}, with {skill}: {offer.line}."
    return f"{name}, with {skill}. It doesn't fit here now."
