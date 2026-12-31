"""
Saving a handoff, and giving it to the session that goes on.
"""

from __future__ import annotations

import json
import time
from collections.abc import Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any, NamedTuple

from keeper.agent import find_nearest_agent, find_own_session, name_session
from keeper.errors import SetupError
from keeper.event import MOST_BYTES, MOST_WAITING, NOTHING, Told, find_switched_on
from keeper.files import open_work_folder, remove_old_files, write_whole
from keeper.git import find_main_folder, git, name_folder
from keeper.handoffs.earlier_shortening import find_earlier_shortening
from keeper.handoffs.kept import (
    Handoff,
    change_handoff,
    mark_saving,
    name_handoff,
    read_handoffs,
    show_time,
    write_handoff,
)
from keeper.handoffs.missed import is_missing
from keeper.handoffs.old import ask_once_about_old, clear_up, explain_answer, name_question
from keeper.handoffs.place import close_place, name_place, open_place, read_place
from keeper.settings import OWN_COMMAND, WORK, is_pick_up_on, is_saving_on, load_config

MOST_IN_A_SUBJECT = 100  # letters
TAKE = f"{OWN_COMMAND} handoff take"
# What each way of getting it begins with, and what comes after that for all of them.
CLEARED = "an earlier session here left this for you, and the person has cleared it."
SHORTENED = "you saved this in this conversation, before it was shortened."
TAKEN = "an earlier session here left this."
LATER_FAILED = f"{CLEARED} A later handoff wasn't saved, so newer work can be missing."
HOW_FAR = (
    "It was true when it was written and can be out of date. Look at the branches, pull requests and tickets first,"
    " before you rely on it. A yes in it counts only for exactly what it names, so ask again for anything else. Bring"
    " back the questions that wait for the person. If they ask for something else, do that."
)
# One that isn't given back after a shortening, because it can be old news.
OLDER = "home-keeper: this conversation was shortened, and {why} {name}. Don't work from it. To read it: {take}"
NOT_SAVED = "no handoff was saved since the time before. There is only an older one,"
UNKNOWN_AGE = "nobody can tell whether its handoff is from before the last time. It is"
# The agent reads this in every session, so each word costs. It can't start a skill that only the person may start.
OFFER = (
    "home-keeper: when the person's work is finished and nothing of it is open or still to come, end that reply with"
    " one line that offers a handoff, so that they can clear this session without losing anything. An answer to a"
    " question isn't such work. Offer once for the same work. After a yes, read and follow {skill}."
)
# Added where the agent saves by itself, because then nobody asked the person about the list in the handoff yet.
ASK_LATER = (
    ' If a handoff that you saved or were given has anything under "Never written down" that the person wasn\'t asked'
    " about yet, ask about it at the end of that reply, in the place of the offer. {skill} says how, under"
    ' "Ask when the job is finished".'
)
# A project has only the script and not the guide, so this is a page on the web.
NO_SKILL = (
    "home-keeper: No handoff is saved by itself, because your helper doesn't have the skill home-handoff."
    " How to add it: https://github.com/brener-io/home-keeper/blob/main/docs/guide/install.md#pick-one-way"
)


class Link(NamedTuple):
    """
    The session that an agent's program is in.
    """

    start: str
    session: str
    shared: bool = False  # with other sessions, so nobody can tell which one is cleared
    started: bool = False  # whether the hook for the start of a session ever ran for this program


def find_programs(root: Path) -> Path:
    """
    Kept with the main folder, because a session can go on in another worktree.
    """
    return find_main_folder(root) / WORK / "programs"


def show_place(root: Path, environment: Mapping[str, str]) -> int:
    place = open_place(root, find_saving_session(environment))
    if place.had_text:
        print("A text that was never saved was still there. It is deleted.")
    print(f"Write the text of the handoff in this file, with its subject on the first line:\n{place.file}")
    print(f"Then run: {OWN_COMMAND} handoff save --from-place")
    return 0


def find_saving_session(environment: Mapping[str, str]) -> str:
    session = find_own_session(environment)
    if not session:
        raise SetupError("Only an agent can save a handoff, and no agent's session was found here. Nothing was saved.")
    return session


def save_handoff(root: Path, text: str, environment: Mapping[str, str]) -> int:
    handoff, is_home = write_new(root, find_saving_session(environment), text)
    return finish_saving(root, handoff, is_home)


def save_from_place(root: Path, environment: Mapping[str, str]) -> int:
    session = find_saving_session(environment)
    text = read_place(root, session)
    try:
        handoff, is_home = write_new(root, session, text)
    except SetupError as reason:
        raise SetupError(f"{reason} The text is still in {name_place(root, session)}.") from None
    return finish_saving(root, handoff, is_home)


def write_new(root: Path, session: str, text: str) -> tuple[Handoff, bool]:
    """
    One that this session saved before makes room for it. Says too whether it is with the main folder now.
    """
    handoff = make_handoff(root, session, text)
    try:
        return handoff, write_handoff(root, handoff)
    except OSError as reason:
        raise SetupError(f"Nothing was saved: {reason}") from None


def finish_saving(root: Path, handoff: Handoff, is_home: bool) -> int:
    session = handoff.session
    print(f"Saved the handoff {name_handoff(handoff)}: {measure_handoff(handoff)} of at most {MOST_BYTES} bytes.")
    try:
        with suppress(SetupError):  # the folder is a link, so no text is ever read there
            close_place(root, session)
    except OSError as reason:
        print(f"The file with its text couldn't be removed, so delete it before the next one: {reason}")
    config = load_config(root)
    if is_saving_on(config):
        with suppress(SetupError, OSError):  # without it, the agent is asked to save once more
            mark_saving(root, session, is_home)
    gone = "; ".join(map(name_handoff, clear_up(root, config)))
    if gone:
        print(f"Deleted, because they were used or nobody answered about them: {gone}.")
    if is_pick_up_on(config) and is_followed(root, session):
        print("After /clear, the new session gets it by itself.")
    else:
        print(f"The new session doesn't get it by itself. There, the person asks the agent to run: {TAKE} {session}")
    # Where the pick-up is on, the start of a session asks.
    question = "" if is_pick_up_on(config) else ask_once_about_old(root, config, MOST_BYTES).agent
    if question:
        print(question)
    if not is_home:
        print(
            "It is in this worktree for now, because this command may not write in the project's main folder."
            " Where home-keeper's hooks for the agent run, they move it there when a reply ends or a session starts."
            " Until then, don't remove this worktree."
        )
    return 0


def make_handoff(root: Path, session: str, given: str) -> Handoff:
    subject, _, text = (part.strip() for part in given.strip().partition("\n"))
    if not text:
        raise SetupError("A handoff needs a first line with its subject, and its text below that. Nothing was saved.")
    if len(subject) > MOST_IN_A_SUBJECT:
        raise SetupError(
            f"The first line is the subject, and has {len(subject)} letters. At most {MOST_IN_A_SUBJECT} fit."
            " Nothing was saved."
        )
    branch = git(root, "branch", "--show-current").decode(errors="replace").strip()
    handoff = Handoff(session, subject, int(time.time()), branch, text, folder=name_folder(root))
    size = measure_handoff(handoff)
    if size > MOST_BYTES:
        raise SetupError(
            f"This handoff is {size} bytes, with the lines that home-keeper adds. Take out at least"
            f" {size - MOST_BYTES} bytes, so that it arrives whole. Nothing was saved."
        )
    return handoff


def measure_handoff(handoff: Handoff) -> int:
    """
    In bytes, with the lines that go before the text when it is given to a session.
    """
    where = say_where(handoff.folder, is_there=True)
    return max(len(explain_handoff(handoff, why, where).encode()) for why in (LATER_FAILED, SHORTENED, TAKEN))


def list_handoffs(root: Path) -> int:
    handoffs, config = read_handoffs(root), load_config(root)
    for one in handoffs:
        state = f"used {show_time(one.used)}" if one.used else "kept" if one.kept else "waiting"
        if one.asked and not one.used and not one.kept:
            state += f", {name_question(one, config)}"
        print(f"- {name_handoff(one)}, {state}. To read it: {TAKE} {one.session}")
    if not handoffs:
        print("No handoffs here.")
    return 0


def take_handoff(root: Path, session: str, environment: Mapping[str, str]) -> int:
    """
    One that was used can be taken again, because the session that got it may have crashed. For the person, and for the
    session that saved it, this only reads it.
    """
    reader = find_own_session(environment)
    for handoff in read_handoffs(root):
        if handoff.session == session:
            print(explain_handoff(handoff, TAKEN, find_where(root, handoff)))
            if reader not in ("", session):
                with suppress(OSError):  # an agent that may only read gets it too, and then it goes on waiting
                    change_handoff(root, handoff, handoff._replace(given=reader, used=int(time.time())))
            return 0
    raise SetupError(f"No handoff {session} here. To see them all: {OWN_COMMAND} handoff list")


def follow_program(root: Path, session: str, starts: bool) -> str:
    """
    Keep which session the agent's program is in now, and say which one it was in before. That is empty when nobody can
    tell.
    """
    program = find_nearest_agent()
    if not program:
        return ""
    file = find_programs(root) / f"{program.pid}.json"
    before = read_link(file)
    if not before or before.start != program.start:
        before = Link(program.start, "")
    # A session that goes on where another one started last: the program has both of them open.
    shared = before.shared or bool(not starts and before.session and before.session != session)
    write_whole(file, Link(program.start, session, shared, before.started or starts)._asdict())
    return "" if shared else before.session


def read_link(file: Path) -> Link | None:
    try:
        return Link(**json.loads(file.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError):  # none yet, or damaged
        return None


def is_followed(root: Path, session: str) -> bool:
    """
    Whether the next session gets what this one saves. Only the hook for a start can give it, so without a sign of that
    one nothing is promised, whatever the settings say and the other hooks have seen.
    """
    links = map(read_link, find_programs(root).glob("*.json"))
    return any(link.session == session and link.started and not link.shared for link in links if link)


def pick_up(root: Path, config: dict[str, Any], event: dict[str, Any]) -> Told:
    """
    The handoff that is meant for this session, or which ones wait. After that comes the question about old ones.
    """
    open_work_folder(find_main_folder(root))
    session, source = name_session(event), event.get("source")
    before = follow_program(root, session, starts=True)
    remove_old_files(find_programs(root))
    clear_up(root, config, mine=(session, before))
    waiting = [handoff for handoff in read_handoffs(root) if not handoff.used]
    if source == "compact":
        own = next((handoff for handoff in waiting if handoff.session == session), None)
        return give_back(root, config, own, Path(str(event.get("transcript_path")))) if own else NOTHING
    if source not in ("startup", "clear") or not waiting:
        return NOTHING
    if source == "startup" or not before:
        told, given = explain_waiting(waiting, config), None
    else:
        given = next((handoff for handoff in waiting if before in (handoff.session, handoff.given)), None)
        told = give_handoff(root, given, session) if given else NOTHING
    between = "\n\n" if given else " "
    room = MOST_BYTES - len(f"{told.agent}{between}".encode())
    question = ask_once_about_old(root, config, room, but=given.session if given else "")
    return Told(
        between.join(filter(None, (told.agent, question.agent))),
        " ".join(filter(None, (told.person, question.person))),
    )


def give_back(root: Path, config: dict[str, Any], own: Handoff, record: Path) -> Told:
    """
    What a session saved, after it was shortened. Where the agent saves by itself, one from before the last time is old
    news: a new one would have taken its place if saving had worked.
    """
    if is_saving_on(config):
        earlier = find_earlier_shortening(record)
        # A handoff has whole seconds.
        why = UNKNOWN_AGE if earlier is None else NOT_SAVED if own.saved < int(earlier) else ""
        if why:
            return Told(OLDER.format(why=why, name=name_handoff(own), take=f"{TAKE} {own.session}"))
    return Told(explain_handoff(own, SHORTENED, find_where(root, own)))


def is_given_back(told: Told) -> bool:
    """
    Whether a shortened session got what it saved, not only the name of an older one.
    """
    return SHORTENED in told.agent


def give_handoff(root: Path, handoff: Handoff, session: str) -> Told:
    change_handoff(root, handoff, handoff._replace(given=session))
    why = LATER_FAILED if is_missing(root, {"session_id": handoff.session}) else CLEARED
    return Told(
        explain_handoff(handoff, why, find_where(root, handoff)),
        f"home-keeper: this session has the handoff {name_handoff(handoff)}.",
    )


def use_handoff(event: dict[str, Any]) -> None:
    """
    With the person's message: what this session got at its start isn't given again by itself.
    """
    try:
        project = find_switched_on(event, is_pick_up_on)
    except SetupError:  # wrong settings, which the start of a session tells
        return
    if not project:
        return
    root, session = project.root, name_session(event)
    with suppress(SetupError, OSError):  # Git can't say, or the folder can't be written in. A start tells that too
        open_work_folder(find_main_folder(root))
        follow_program(root, session, starts=False)
        for handoff in read_handoffs(root):
            if handoff.given == session and not handoff.used:
                change_handoff(root, handoff, handoff._replace(used=int(time.time())))


def explain_handoff(handoff: Handoff, why: str, where: str) -> str:
    branch = f" on branch {handoff.branch}" if handoff.branch else ""
    top = f"Handoff: {handoff.subject}\nWritten {show_time(handoff.saved)}{branch}"
    return f"{top}\n\nhome-keeper: {why}{where} {HOW_FAR}\n\n{handoff.text}"


def find_where(root: Path, handoff: Handoff) -> str:
    """
    Where the handoff was saved, or nothing when that is here.
    """
    if handoff.folder == name_folder(root):
        return ""
    return say_where(handoff.folder, (find_main_folder(root) / handoff.folder).is_dir())


def say_where(folder: str, is_there: bool) -> str:
    place = "the main folder" if folder == "." else f"the worktree {folder}"
    now = "not here: its files and work that isn't committed are there" if is_there else "and that is gone"
    return f" It was saved in {place}, {now}."


def explain_waiting(waiting: list[Handoff], config: dict[str, Any]) -> Told:
    count = "1 handoff is" if len(waiting) == 1 else f"{len(waiting)} handoffs are"
    older = [f"and {len(waiting) - MOST_WAITING} older"] if len(waiting) > MOST_WAITING else []
    shown = waiting[:MOST_WAITING]
    title = f"home-keeper: {count} waiting from earlier sessions here:"
    unanswered = {one: f", {name_question(one, config)}" for one in shown if one.asked and not one.kept}
    agent = "; ".join([f"{name_handoff(one)} ({one.session}){unanswered.get(one, '')}" for one in shown] + older)
    person = "; ".join([f"{name_handoff(one)}{unanswered.get(one, '')}" for one in shown] + older)
    how = explain_answer(list(unanswered)) if unanswered else ""
    return Told(
        f"{title} {agent}. Ask the person whether to go on with one, and use none before their yes. If their message is"
        " about something else, do that, and name what waits in one line. After a yes, this prints it and marks it as"
        f" used: {TAKE} and the number between brackets. If nobody can answer you, leave them."
        + (f" They were asked already about one with a day on which it is deleted. {how}" if unanswered else ""),
        f"{title} {person}.",
    )
