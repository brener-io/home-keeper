"""
Takes the person's no to what was said with a number, from their message or in a terminal.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any, NamedTuple

from keeper.agent import is_run_by_an_agent, is_typed_by_an_agent
from keeper.errors import SetupError
from keeper.event import Project, find_switched_on
from keeper.person import explain_terminal, explain_typing, refuse_an_agent
from keeper.settings import is_in_use, load_config
from keeper.wording import AROUND_A_YES, join_words


class Subject(NamedTuple):
    """
    Something that lines with a number were said about.
    """

    typed: str  # in a message, before the numbers: "skip skills"
    command: str  # the same in a terminal
    word: str  # what has to come after "skip", as a pattern
    find_waiting: Callable[[Project, Mapping[str, str]], dict[int, str]]  # what was said and can still get a no
    leave_alone: Callable[[Path, list[str]], str]  # remembers the no, and returns what to tell the person

    def name_message(self, numbers: Iterable[int]) -> str:
        return f"{self.typed} {join_words(map(str, numbers))}"

    def name_command(self, numbers: Iterable[int]) -> str:
        return f"{self.command} {' '.join(map(str, numbers))}"


def take_no(event: dict[str, Any], environment: Mapping[str, str], subject: Subject) -> str:
    """
    Leave alone from now on what the person's message names. Returns what to tell them.
    """
    said = re.fullmatch(  # their whole message, such as "skip skills 1 and 2"
        rf"[{AROUND_A_YES}]*(?:please )?skip ((?:the |all |both )*){subject.word}( all| both|(?:(?:[ ,]|and)+\d+)*)"
        rf"(?:,? please)?[{AROUND_A_YES}]*",
        str(event.get("prompt")),
        re.IGNORECASE,
    )
    if not said:
        return ""
    try:
        project = find_switched_on(event, is_in_use)
        waiting = subject.find_waiting(project, environment) if project else {}
        if not project or not waiting:
            return ""  # a message like any other
        if is_typed_by_an_agent(environment):
            raise refuse_an_agent(explain_terminal(subject.name_command([min(waiting)])))
        numbers = [int(number) for number in re.findall(r"\d+", said[2])]
        if not numbers and (len(waiting) == 1 or re.search("all|both", said[1] + said[2], re.IGNORECASE)):
            numbers = list(waiting)
        return f"home-keeper: {turn_down(project.root, numbers, waiting, subject)}"
    except (SetupError, OSError) as problem:
        return f"home-keeper: nothing was changed: {problem}"


def take_no_in_terminal(root: Path, numbers: list[int], environment: Mapping[str, str], subject: Subject) -> int:
    if is_run_by_an_agent(environment):
        raise refuse_an_agent(explain_typing(subject.name_message(numbers), subject.name_command(numbers)))
    waiting = subject.find_waiting(Project(root, load_config(root)), environment)
    print(turn_down(root, numbers, waiting, subject))
    return 0


def turn_down(root: Path, numbers: list[int], waiting: dict[int, str], subject: Subject) -> str:
    if not numbers or set(numbers) - set(waiting):
        raise SetupError(f"say it with the numbers: {', '.join(map(str, sorted(waiting))) or 'none is waiting'}")
    return subject.leave_alone(root, [waiting[number] for number in dict.fromkeys(numbers)])
