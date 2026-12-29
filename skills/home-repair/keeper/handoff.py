"""
Making, picking up and clearing up handoffs.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Iterable, Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any, NamedTuple

from keeper.agent import (
    count_agents,
    find_nearest_agent,
    find_own_session,
    is_run_by_an_agent,
    is_typed_by_an_agent,
    name_session,
)
from keeper.errors import SetupError
from keeper.event import MOST_BYTES, MOST_WAITING, NOTHING, Told, find_project, find_switched_on
from keeper.files import DAY, open_work_folder, remove_old_files, write_whole
from keeper.git import find_main_folder, find_places, find_worktrees, git, name_folder
from keeper.handoff_place import close_place, name_place, open_place, read_place
from keeper.person import explain_terminal, explain_typing, refuse_an_agent
from keeper.records import make_record
from keeper.settings import OWN_COMMAND, WORK, is_in_use, is_pick_up_on, load_config
from keeper.wording import AROUND_A_YES, count_as

MOST_IN_A_SUBJECT = 100  # letters
DAYS_TO_ANSWER = 7  # at least, before one that was never used is deleted
TAKE = f"{OWN_COMMAND} handoff take"
# What each way of getting it begins with, and what comes after that for all of them.
CLEARED = "an earlier session here left this for you, and the person has cleared it."
SHORTENED = "you saved this in this conversation, before it was shortened."
TAKEN = "an earlier session here left this."
HOW_FAR = (
    "It was true when it was written and can be out of date. Look at the branches, pull requests and tickets first,"
    " before you rely on it. A yes in it counts only for exactly what it names, so ask again for anything else. Bring"
    " back the questions that wait for the person. If they ask for something else, do that."
)


# The agent reads this in every session, so each word costs. It can't start a skill that only the person may start.
OFFER = (
    "home-keeper: when the person's work is finished and nothing of it is open or still to come, end that reply with"
    " one line that offers a handoff, so that they can clear this session without losing anything. An answer to a"
    " question isn't such work. Offer once for the same work. After a yes, read and follow {skill}."
)


# The person's whole message, such as "keep handoff 1" or "let go of handoffs 1 and 2, keep handoff 3".
WHICH = r"(?:(?:the|old|all|both) )*handoffs?(?:(?:[ ,]|and|handoffs?)+\d+)*"
ANSWERS = re.compile(rf"\b(?:(?:keep|let go of|delete|drop) {WHICH}|let {WHICH} go)\b", re.IGNORECASE)
ANSWER = re.compile(
    rf"[{AROUND_A_YES}]*(?:(?:yes|okay|ok|please),? )?{ANSWERS.pattern}(?:(?:,? and |[,;.] ){ANSWERS.pattern})*"
    rf"(?:,? please)?[{AROUND_A_YES}]*",
    re.IGNORECASE,
)


class Handoff(NamedTuple):
    session: str  # that saved it
    subject: str
    saved: int
    branch: str
    text: str
    given: str = ""  # the session that got it
    used: int = 0  # when
    folder: str = "."  # where it was saved, seen from the main folder
    asked: int = 0  # when the person was asked whether to keep it
    number: int = 0  # of that question
    kept: bool = False  # by the person's answer


ANY_HANDOFF = Handoff("", "", 0, "", "")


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


def read_handoffs(root: Path) -> list[Handoff]:
    """
    Newest first. One that waits in a worktree for the way to the main folder counts already.
    """
    places = find_places(root)
    sessions = {file.stem for place in places for file in find_handoff_files(place)}
    found = [handoff for session in sessions if (handoff := find_newest(places, session))]
    return sorted(found, key=lambda handoff: (handoff.saved, handoff.session), reverse=True)


def find_newest(places: Iterable[Path], session: str) -> Handoff | None:
    newest = None
    for place in places:
        handoff = read_handoff(name_handoff_file(place, session))
        if handoff and is_newer(handoff, newest):
            newest = handoff
    return newest


def name_handoff_file(folder: Path, session: str) -> Path:
    return folder / WORK / "handoffs" / f"{session}.json"


def find_handoff_files(folder: Path) -> list[Path]:
    return list((folder / WORK / "handoffs").glob("*.json"))


def read_handoff(file: Path) -> Handoff | None:
    """
    The file's name counts, and not what it says in it, because an agent in a sandbox can write any text.
    """
    try:
        return make_record(ANY_HANDOFF, json.loads(file.read_text(encoding="utf-8")))._replace(session=file.stem)
    except (OSError, ValueError, TypeError):  # damaged, or another session was at work with it
        return None


def is_newer(handoff: Handoff, other: Handoff | None) -> bool:
    """
    What happened to the same one later counts too: it was asked about, kept or used.
    """

    def when(one: Handoff) -> tuple[int, int, int, bool]:
        return one.saved, one.used, one.asked, one.kept

    return not other or when(handoff) > when(other)


def write_handoff(root: Path, handoff: Handoff) -> bool:
    """
    With the main folder, or else in this worktree until a hook brings it there. Returns whether it is there now.
    """
    main = find_main_folder(root)
    try:
        keep_handoff(main, handoff)
        return True
    except OSError:  # a sandbox lets an agent write in the worktree that it works in, and not in the main folder
        if main == root.resolve():
            raise
    keep_handoff(root, handoff)
    return False


def keep_handoff(folder: Path, handoff: Handoff) -> None:
    open_work_folder(folder)
    write_whole(name_handoff_file(folder, handoff.session), handoff._asdict())


def change_handoff(root: Path, before: Handoff, now: Handoff) -> bool:
    """
    Unless another session changed it a moment ago, or saved a new one. Returns whether it was changed.
    """
    is_same = find_newest(find_places(root), before.session) == before
    if is_same:
        write_handoff(root, now)
    return is_same


def bring_home(event: dict[str, Any]) -> None:
    """
    Move what couldn't be kept with the main folder, before its worktree is removed. A hook isn't in the sandbox.
    """
    root = find_project(event)
    if not root:
        return
    try:
        main = find_main_folder(root)
        places = find_worktrees(root) if event.get("hook_event_name") == "SessionStart" else [root.resolve()]
    except SetupError:  # Git can't say. An error here would stop the person's message.
        return
    for place in places:
        for file in find_handoff_files(place) if place != main else []:
            handoff = read_handoff(file)
            if handoff:
                with suppress(OSError):  # it stays where it is, and the next hook tries again
                    if is_newer(handoff, read_handoff(name_handoff_file(main, handoff.session))):
                        keep_handoff(main, handoff)
                    file.unlink(missing_ok=True)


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


def save_handoff(root: Path, given: str | None, environment: Mapping[str, str]) -> int:
    """
    The first line is the subject. One that this session saved before makes room for it. When no text is given, it is
    the one in the session's place.
    """
    session = find_saving_session(environment)
    text = read_place(root, session) if given is None else given
    try:
        handoff = make_handoff(root, session, text)
        is_home = write_handoff(root, handoff)
    except (SetupError, OSError) as problem:
        reason = str(problem) if isinstance(problem, SetupError) else f"Nothing was saved: {problem}"
        stays = "" if given is not None else f" The text is still in {name_place(root, session)}."
        raise SetupError(f"{reason}{stays}") from None
    print(f"Saved the handoff {name_handoff(handoff)}: {measure_handoff(handoff)} of at most {MOST_BYTES} bytes.")
    try:
        close_place(root, session)
    except SetupError:  # the folder is a link, so no text is ever read there
        pass
    except OSError as reason:
        print(f"The file with its text couldn't be removed, so delete it before the next one: {reason}")
    config = load_config(root)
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
            " home-keeper moves it there when a reply ends or a session starts. Until then, don't remove this worktree."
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
    return max(len(explain_handoff(handoff, why, where).encode()) for why in (CLEARED, SHORTENED, TAKEN))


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


def drop_handoff(root: Path, handoff: Handoff) -> None:
    """
    Unless another session changed it a moment ago.
    """
    for place in find_places(root):
        file = name_handoff_file(place, handoff.session)
        if read_handoff(file) == handoff:
            file.unlink(missing_ok=True)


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
        return Told(explain_handoff(own, SHORTENED, find_where(root, own))) if own else NOTHING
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


def give_handoff(root: Path, handoff: Handoff, session: str) -> Told:
    change_handoff(root, handoff, handoff._replace(given=session))
    return Told(
        explain_handoff(handoff, CLEARED, find_where(root, handoff)),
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


def name_handoff(handoff: Handoff) -> str:
    return f'"{handoff.subject}" of {show_time(handoff.saved)}'


def show_time(seconds: int) -> str:
    return time.strftime("%Y-%m-%d %H:%M %Z", time.localtime(seconds))
