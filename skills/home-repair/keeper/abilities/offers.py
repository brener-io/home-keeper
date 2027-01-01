"""
Which new abilities fit a project, and what the person types for a yes or a no to them.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path
from typing import Any, NamedTuple

from keeper.abilities.new_in import Ability
from keeper.abilities.unasked import NEW_ABILITIES
from keeper.agent import is_codex_at_work, name_command
from keeper.agent_hooks.read import find_hooks
from keeper.copies.arrival import find_started_version
from keeper.settings import OWN_COMMAND
from keeper.wording import join_words

A_PLAN = "to see a plan, which changes nothing before"


class Offer(NamedTuple):
    ability: Ability
    line: str


class Answers(NamedTuple):
    yes: str  # the skill to type, and with several skills the numbers of each
    no: str  # as their whole message, or empty where no hook brings that
    no_in_terminal: str


def keep_startable(
    root: Path, abilities: list[tuple[int, Ability]], environment: Mapping[str, str]
) -> list[tuple[int, Ability]]:
    """
    Those that the command in the offer can do. It starts the skills, and they can be older than what runs now.
    """
    in_codex = is_codex_at_work(environment) if abilities else False
    names = {one.skill for _, one in abilities}
    started = {skill: find_started_version(root, in_codex, environment, skill) for skill in names}
    return [(version, one) for version, one in abilities if version <= started[one.skill]]


def find_offers(root: Path, config: dict[str, Any], abilities: Iterable[Ability]) -> Iterator[Offer]:
    """
    What fits this project.
    """
    for ability in abilities:
        if count := ability.look(root, config):
            yield Offer(ability, ability.sentence.format(count=count))


def find_answers(root: Path, offers: dict[int, Offer], environment: Mapping[str, str]) -> Answers:
    in_codex = is_codex_at_work(environment)
    numbers: dict[str, list[str]] = {}
    for number, offer in offers.items():
        numbers.setdefault(name_command(root, in_codex, environment, offer.ability.skill), []).append(str(number))
    skills = [f"{command} for {join_words(some)}" if len(numbers) > 1 else command for command, some in numbers.items()]
    message = f'"{NEW_ABILITIES.name_message(offers)}"' if hears_messages(root, in_codex, environment) else ""
    return Answers(" or ".join(skills), message, NEW_ABILITIES.name_command(offers))


def explain_to_person(answers: Answers, more: str = "") -> str:
    """
    With more, such as " This comes only once.", before a command that ends the text.
    """
    yes = f"Type {answers.yes} {A_PLAN} your yes"
    if answers.no:
        return f"{yes}, or {answers.no} to leave it.{more}"
    return (
        f"{yes}.{more} To leave it, run this in the project, in a new terminal window that no agent started:"
        f" {OWN_COMMAND} {answers.no_in_terminal}"
    )


def hears_messages(root: Path, in_codex: bool, environment: Mapping[str, str]) -> bool:
    """
    The line at a start needs only the hook for that, and not the one that brings the person's messages.
    """
    hooks, _ = find_hooks(root, "codex" if in_codex else "claude", environment)
    return any(hook.event == "UserPromptSubmit" and hook.is_right() for hook in hooks)
