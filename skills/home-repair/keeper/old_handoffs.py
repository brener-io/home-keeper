"""
Which old handoffs go, and what the person answers about them.
"""

from __future__ import annotations

import re
import time
from collections.abc import Iterable, Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any

from keeper.agent import count_agents, is_run_by_an_agent, is_typed_by_an_agent
from keeper.errors import SetupError
from keeper.event import MOST_WAITING, NOTHING, Told, find_switched_on
from keeper.files import DAY
from keeper.kept_handoffs import Handoff, change_handoff, drop_handoff, name_handoff, read_handoffs
from keeper.person import explain_terminal, explain_typing, refuse_an_agent
from keeper.settings import is_in_use
from keeper.wording import AROUND_A_YES, count_as

DAYS_TO_ANSWER = 7  # at least, before one that was never used is deleted
# The person's whole message, such as "keep handoff 1" or "let go of handoffs 1 and 2, keep handoff 3".
WHICH = r"(?:(?:the|old|all|both) )*handoffs?(?:(?:[ ,]|and|handoffs?)+\d+)*"
ANSWERS = re.compile(rf"\b(?:(?:keep|let go of|delete|drop) {WHICH}|let {WHICH} go)\b", re.IGNORECASE)
ANSWER = re.compile(
    rf"[{AROUND_A_YES}]*(?:(?:yes|okay|ok|please),? )?{ANSWERS.pattern}(?:(?:,? and |[,;.] ){ANSWERS.pattern})*"
    rf"(?:,? please)?[{AROUND_A_YES}]*",
    re.IGNORECASE,
)


def clear_up(root: Path, config: dict[str, Any], mine: Iterable[str] = ()) -> list[Handoff]:
    """
    A used one goes once the session that got it has saved its own, because that one takes over what still counts.
    One that was never used goes only after a question. Those of the sessions in `mine` are needed now. Returns the ones
    that are gone.
    """
    handoffs, now = read_handoffs(root), time.time()
    gone = []
    for one in handoffs:
        others = [other for other in handoffs if other is not one]
        is_replaced = any(other.session == one.given and other.saved >= one.used for other in others)
        is_old = one.used < now - config["handoff"]["old_after_days"] * DAY
        is_unanswered = one.asked and not one.kept and now > find_last_moment(one, config)
        is_mine = bool({one.session, one.given} & set(filter(None, mine)))
        if not is_mine and ((is_old or is_replaced) if one.used else is_unanswered):
            with suppress(OSError):  # one that a sandbox keeps here goes the next time
                drop_handoff(root, one)
                gone.append(one)
    return gone


def find_last_moment(handoff: Handoff, config: dict[str, Any]) -> float:
    """
    When one that nobody answers about is deleted. The person has some days for that, also after a long time away.
    """
    return max(handoff.saved + config["handoff"]["delete_after_days"] * DAY, handoff.asked + DAYS_TO_ANSWER * DAY)


def explain_clearing_up(config: dict[str, Any]) -> str:
    old, last = (count_as(config["handoff"][name], "day") for name in ("old_after_days", "delete_after_days"))
    return (
        f"Whatever the switches say, saving a handoff deletes old ones: a used one after {old}"
        " (handoff.old_after_days), or sooner, when the session that got it saves its own. About one that was never"
        f" used, the person is asked after {old}. Without an answer it is deleted after {last}"
        f" (handoff.delete_after_days), and never less than {DAYS_TO_ANSWER} days after the question."
    )


def ask_once_about_old(root: Path, config: dict[str, Any], room: int, but: str = "") -> Told:
    """
    Which ones were never used, except the one of the session in `but`. Each one is marked, so that it is asked about
    only once. When the question has no room, or nobody can answer it, it waits for another time.
    """
    handoffs, now = read_handoffs(root), int(time.time())
    long_ago = now - config["handoff"]["old_after_days"] * DAY
    unused = [one for one in handoffs if not one.used and not one.asked and one.session != but]
    old = [one for one in unused if one.saved < long_ago][:MOST_WAITING]
    if not old or count_agents() > 1:
        return NOTHING
    first = max(one.number for one in handoffs) + 1
    planned = [one._replace(asked=now, number=number) for number, one in enumerate(old, first)]
    if len(explain_question(planned, config).agent.encode()) > room:
        return NOTHING
    asked = [after for before, after in zip(old, planned) if change_handoff(root, before, after)]
    return explain_question(asked, config) if asked else NOTHING


def explain_question(asked: list[Handoff], config: dict[str, Any]) -> Told:
    which = "; ".join(f"handoff {one.number}, {name_handoff(one)}, {say_last_day(one, config)}" for one in asked)
    days = count_as(config["handoff"]["old_after_days"], "day")
    title = f"home-keeper: never used, and saved more than {days} ago: {which}."
    return Told(
        f"{title} At the end of your first reply, whatever it is about, ask the person this once, about each of them:"
        f" keep it, or let it go? That is for them to say, and not for you. {explain_answer(asked)}",
        f"{title} Type {name_answer(asked)}.",
    )


def name_question(handoff: Handoff, config: dict[str, Any]) -> str:
    return f"handoff {handoff.number}, {say_last_day(handoff, config)}"


def say_last_day(handoff: Handoff, config: dict[str, Any]) -> str:
    return f"deleted after {time.strftime('%Y-%m-%d', time.localtime(find_last_moment(handoff, config)))}"


def explain_answer(asked: list[Handoff]) -> str:
    return (
        f"They type {name_answer(asked)} as their whole message to you. home-keeper then does it before you see that"
        f" message, and tells you. If it doesn't tell you, {explain_answer_command(asked[0].number)}"
    )


def name_answer(asked: list[Handoff]) -> str:
    first, *others = [one.number for one in asked]
    both = f', or "keep handoff {first} and let go of handoff {others[0]}"' if others else ""
    return f'"keep handoff {first}" or "let go of handoff {first}"{both}'


def explain_answer_command(number: int) -> str:
    return explain_terminal(f"handoff keep {number}, or handoff let-go {number}.")


def take_answer(event: dict[str, Any], environment: Mapping[str, str]) -> str:
    """
    Keep or delete the handoffs that the person's message names. Returns what to tell them.
    """
    message = str(event.get("prompt"))
    if not ANSWER.fullmatch(message):
        return ""
    try:
        project = find_switched_on(event, is_in_use)
        asked = find_asked(project.root) if project else {}
        if not project or not asked:
            return ""  # a message like any other
        if is_typed_by_an_agent(environment):
            raise refuse_an_agent(explain_answer_command(min(asked)))
        done = carry_out(project.root, read_answer(message, project.root, asked))
        return f"home-keeper: done, as the person said: {done}"
    except (SetupError, OSError) as problem:
        return f"home-keeper: nothing was changed: {problem}"


def find_asked(root: Path) -> dict[int, Handoff]:
    return {one.number: one for one in read_handoffs(root) if one.asked and not one.used}


def read_answer(message: str, root: Path, asked: dict[int, Handoff]) -> dict[int, bool]:
    """
    The number of each handoff that the person names, and whether to keep it.
    """
    answers: dict[int, bool] = {}
    for part in ANSWERS.findall(message):
        numbers = [int(number) for number in re.findall(r"\d+", part)]
        if not numbers and re.search(r"\b(all|both)\b", part, re.IGNORECASE):
            numbers = [number for number, one in asked.items() if not one.kept]
        elif not numbers and len([one for one in read_handoffs(root) if not one.used]) == 1:
            numbers = list(asked)
        if not numbers or answers.keys() & set(numbers):
            raise SetupError(f"say it once for each number. These wait for it: {', '.join(map(str, sorted(asked)))}.")
        answers.update(dict.fromkeys(numbers, part.lower().startswith("keep")))
    return answers


def carry_out(root: Path, answers: dict[int, bool]) -> str:
    asked = find_asked(root)
    check_numbers(answers, asked)
    for number, keep in answers.items():
        if keep:
            change_handoff(root, asked[number], asked[number]._replace(kept=True))
        else:
            drop_handoff(root, asked[number])
    kept = [f"kept {name_handoff(asked[number])}" for number, keep in answers.items() if keep]
    gone = [f"let go of {name_handoff(asked[number])}" for number, keep in answers.items() if not keep]
    return f"{', '.join(kept + gone)}."


def check_numbers(numbers: Iterable[int], asked: dict[int, Handoff]) -> None:
    unknown_numbers = [str(number) for number in numbers if number not in asked]
    if unknown_numbers:
        raise SetupError(f"nobody asked about handoff {', '.join(unknown_numbers)}, or it is gone already.")


def answer_in_terminal(root: Path, numbers: list[int], keep: bool, environment: Mapping[str, str]) -> int:
    if is_run_by_an_agent(environment):
        check_numbers(numbers, find_asked(root))
        typed, command = ("keep", "keep") if keep else ("let go of", "let-go")
        raise refuse_an_agent(explain_typing(f"{typed} handoff {numbers[0]}", f"handoff {command} {numbers[0]}"))
    try:
        print(carry_out(root, dict.fromkeys(numbers, keep)))
    except (SetupError, OSError) as problem:
        raise SetupError(f"nothing was changed: {problem}") from None
    return 0
