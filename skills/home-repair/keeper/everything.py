"""
home-keeper: stops a repo's markdown and agent files from bloating, and keeps private names out of commits
and out of what agents send to a Git server.

  home_keeper.py check             everything on disk, old problems included
  home_keeper.py list              every note: size, last change, links to it, rules it breaks
  home_keeper.py check --staged    only what this commit makes worse, and new exceptions (git pre-commit)
  home_keeper.py check --message FILE   private names in a commit message (git commit-msg)
  home_keeper.py fine LINE...      the names on these lines of the person's list are fine here (never for an agent)
  home_keeper.py fine finding NUMBER...  what the sweep found isn't private, or may be here (never for an agent)
  home_keeper.py fine file PATH... the person wants these files as they are, so the sweep leaves them alone until they
                                   change a lot (never for an agent)
  home_keeper.py remove FILE...    delete a file that is cleaned up. Without a copy in git, one is kept for 30 days
  home_keeper.py copy FILE...      keep that copy before a part of the file is cut
  home_keeper.py undo [NUMBER...]  the copies, or put one back
  home_keeper.py hook              what an agent's tool tells: a file it just saved (PostToolUse), a command it is
                                   about to run (PreToolUse, for private names), the person's next message
                                   (UserPromptSubmit, for their "fine 2", "skip skills 1" or "use model 1", the
                                   sweep, the handoff, the reminder to make one and a review that they start), the end
                                   of a reply (Stop, for the sweep and the handoff), and a session that starts
                                   (SessionStart, for the handoff, the offer to make one, what changed about the skills,
                                   and code that nobody reviewed)
  home_keeper.py hook --wake       the same for a Stop hook that can wake the agent, for what may be private
  home_keeper.py read              used by itself: a model reads what a commit waits for, also when it stops waiting
  home_keeper.py handoff save      keep the text on standard input for the next session, its subject on the first line
  home_keeper.py handoff list      every handoff here, newest first
  home_keeper.py handoff take ID   print one. A new session that takes it uses it up; just reading it does not
  home_keeper.py handoff point     where this session gets shortened, and when the reminder comes
  home_keeper.py handoff hooks     whether the pick-up and the reminder have the hooks that they need, and which other
                                   hooks seem to be about a handoff (only where they are, never what they hold)
  home_keeper.py handoff keep NUMBER...    keep one that home-keeper asked about (never for an agent)
  home_keeper.py handoff let-go NUMBER...  delete one that home-keeper asked about (never for an agent)
  home_keeper.py skills            which skill sets are here, and which skill that an installed one needs isn't
  home_keeper.py skills skip NUMBER...     leave alone what it said about these (never for an agent)
  home_keeper.py review            how to review the code that waits, for the agent. With "done" it is marked as
                                   reviewed, and "status" only says what waits and which skill would review it
  home_keeper.py check --push      one line when code goes out that nobody reviewed (git pre-push, never refuses)
  home_keeper.py use-model NUMBER  the other model that home-keeper asked about may be used (never for an agent)
  home_keeper.py cost              the tokens that home-keeper used here in the last 7 days, or in the last --days N
  home_keeper.py hooks [TOOL]      which hooks the switches need in the project's file for claude or codex, and which
                                   are missing. With --write it adds those, and leaves everything else as it is
  home_keeper.py install REPO      copy into REPO, in warn mode; run again to update

Every rule compares with the last commit: a problem that was already there is
listed but never refused, unless it gets worse. Needs Python 3.9 and git.
"""

from __future__ import annotations

import argparse
import glob
import io
import json
import os
import posixpath
import re
import shutil
import sys
import tempfile
import time
from collections import defaultdict
from collections.abc import Generator, Iterable, Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any, NamedTuple

from keeper.agent import (
    SESSION_OF_A_COMMAND,
    TOOLS,
    count_agents,
    find_nearest_agent,
    find_own_session,
    find_own_tool,
    find_session_file,
    find_settings_folders,
    find_skill,
    is_run_by_an_agent,
    is_typed_by_an_agent,
    name_claude_settings,
    name_command,
    name_session,
)
from keeper.answers import hold_unsaid, say_fine, take_yes
from keeper.cleanup import clean_up, remove_old_copies, undo
from keeper.cost import DAYS_OF_COST, read_days, record_held, show_cost
from keeper.errors import SetupError
from keeper.event import (
    MOST_BYTES,
    MOST_WAITING,
    NOTHING,
    Project,
    Told,
    Verdict,
    find_project,
    find_switched_on,
    name_tool,
    print_at_start,
)
from keeper.files import (
    DAY,
    insist,
    open_work_folder,
    remove_old_files,
    write_whole,
)
from keeper.git import (
    find_in_git_folder,
    find_main_folder,
    find_places,
    find_root,
    find_worktrees,
    git,
    name_folder,
    read_blobs,
    read_setting,
    split_names,
)
from keeper.model import (
    IN_A_SWEEP,
    take_model,
    use_model_in_terminal,
)
from keeper.names import (
    PrivateName,
    check_message,
    check_names,
    hide,
    read_private_or_say,
)
from keeper.notes import (
    explain_working_files,
    find_limit,
    find_links,
    find_problems,
    find_refused,
    find_sources,
    last_changes,
    notes_in_last_commit,
    notes_on_disk,
    notes_staged,
    split_new_from_old,
    without_ignored,
)
from keeper.open_work import (
    TRACKER,
)
from keeper.outgoing import hold_private, look_before_sending, read_ahead, read_for_a_commit
from keeper.paths import is_note, straighten
from keeper.person import explain_terminal, explain_typing, refuse_an_agent
from keeper.records import make_record, pick
from keeper.review import (
    look_at_push_by_hand,
    look_before_push,
    run_review,
    say_at_commit,
    say_what_waits,
    see_other_review,
)
from keeper.settings import (
    CONFIG,
    DEFAULTS,
    HOME,
    LOADED_WITHOUT_A_LINK,
    MODES,
    MODULES,
    OWN_COMMAND,
    STARTER,
    WORK,
    is_ignored,
    is_in_use,
    is_on,
    is_pick_up_on,
    is_reminder_on,
    is_review_on,
    is_sweep_on,
    load_config,
    load_config_or_defaults,
    parse_config,
    read_committed_config,
)
from keeper.sweep import pass_findings_on, sweep
from keeper.window import Reply, find_shortening_point, read_claude_reply, read_codex_reply
from keeper.wording import AROUND_A_YES, count_as, shorten_line, show
from keeper.written import keep_what_was_written
from keeper.yes import (
    FILE,
    FINDING,
    find_unsaid,
    read_yes,
    split_files,
    write_yes,
)

# What Git's hooks do first, because Windows often has no python3, or one that only opens a shop. The command follows.
FIND_PYTHON = (
    'for python in python3 python "py -3"; do '
    '$python -c "import sys; sys.exit(sys.version_info < (3, 9))" >/dev/null 2>&1 </dev/null && exec $python'
)
NO_PYTHON = "because home-keeper needs Python 3.9 or newer and found none that works"
# What happens to a commit when there is no Python to check it with: 0 lets it through, because who commits may never
# have chosen home-keeper, and 1 would refuse it. The line that the person reads has to say the same. It asks nothing,
# because often nobody is there to answer a hook.
CODE_WITHOUT_PYTHON = 0
SAY_NOT_CHECKED = (
    f"home-keeper: this commit wasn't checked, {NO_PYTHON}. It goes through. Get Python at https://www.python.org/downloads/."
    " Agents: ask the person whether to install it, and install nothing before a yes."
)
LET_THROUGH = f'echo "{SAY_NOT_CHECKED}" >&2; exit {CODE_WITHOUT_PYTHON}'
# Said once for a commit. The hook for the message comes later, and in a merge it is the only one that Git runs.
LEAVE_IT_TO_THE_NEXT = f'! grep -qs home_keeper.py "${{0%/*}}/commit-msg" || exit {CODE_WITHOUT_PYTHON}'
CHECK_COMMIT = f"{FIND_PYTHON} {HOME}/home_keeper.py check --staged; done"
PRE_COMMIT = f"""#!/bin/sh
# home-keeper
[ -f {HOME}/home_keeper.py ] || exit 0
{CHECK_COMMIT}
{LEAVE_IT_TO_THE_NEXT}
{LET_THROUGH}
"""
# For a hook somebody else wrote. A branch without home-keeper can still commit.
ADD_TO_HOOK = f"[ ! -f {HOME}/home_keeper.py ] || ({CHECK_COMMIT}; {LEAVE_IT_TO_THE_NEXT}; {LET_THROUGH}) || exit 1"
# Git shows the commit message only to this hook. A branch with an older copy of the script, or none, can still commit.
CHECK_MESSAGE = f'{FIND_PYTHON} {HOME}/home_keeper.py check --message "$1"; done'
COMMIT_MSG = f"""#!/bin/sh
# home-keeper
grep -qs -- --message {HOME}/home_keeper.py || exit 0
{CHECK_MESSAGE}
{LET_THROUGH}
"""
ADD_TO_MESSAGE_HOOK = f"! grep -qs -- --message {HOME}/home_keeper.py || ({CHECK_MESSAGE}; {LET_THROUGH}) || exit 1"
# A push never waits for this, and never stops because of it.
SAY_NOT_SEEN = f"home-keeper: this push wasn't looked at, {NO_PYTHON}. It goes on."
LOOK_AT_PUSH = f'({FIND_PYTHON} {HOME}/home_keeper.py check --push; done; echo "{SAY_NOT_SEEN}" >&2)'
PRE_PUSH = f"""#!/bin/sh
# home-keeper
grep -qs "check --push" {HOME}/home_keeper.py || exit 0
{LOOK_AT_PUSH}
exit 0
"""
# Git gives a push hook its input only once, so somebody else's hook keeps it.
ADD_TO_PUSH_HOOK = f'! grep -qs "check --push" {HOME}/home_keeper.py || echo HEAD | {LOOK_AT_PUSH} || :'
# What install wrote before it looked for Python. It puts the new ones in their place, unless somebody changed them.
HOOKS_FROM_BEFORE = (
    f"""#!/bin/sh
# home-keeper
[ -f {HOME}/home_keeper.py ] || exit 0
exec python3 {HOME}/home_keeper.py check --staged
""",
    f"""#!/bin/sh
# home-keeper
grep -qs -- --message {HOME}/home_keeper.py || exit 0
exec python3 {HOME}/home_keeper.py check --message "$1"
""",
)
HALFWAY = "installing-"  # starts the name of the folder where a new copy waits until it is whole
KEEP_OUT = "Only write down what this project needs. Leave out personal details and other projects, and ask if unsure."


# Exceptions


def find_exceptions(before: dict[str, Any], now: dict[str, Any]) -> list[str]:
    """
    What the settings let through, or let an agent do, now that they did not before.
    """
    found = [f"{name} may sit in the root folder" for name in now["root_allow"] if name not in before["root_allow"]]
    found += [f"{pattern} is ignored" for pattern in now["ignore"] if not is_ignored(pattern, before)]
    found += [
        f"finished entries may be taken out of {name}"
        for name in now["working_files"]
        if name not in before["working_files"]
    ]
    for path in {**before["limits"], **now["limits"]}:
        was, limit = find_limit(path, before), find_limit(path, now)
        if was is None:
            continue
        if limit is None:
            found.append(f"{path} has no limit, was {was}")
        elif limit > was:
            found.append(f"{path} may have {count_as(limit, 'word')}, was {was}")
    if MODES.index(now["mode"]) < MODES.index(before["mode"]):
        found.append(f"mode is {now['mode']}, was {before['mode']}")
    found += [f"rules.{name} is off" for name, on in now["rules"].items() if before["rules"][name] and not on]
    was, sweep = before["sweep"], now["sweep"]
    found += [f"sweep.{name} is off" for name in ("after_reply", "at_commit") if was[name] and not sweep[name]]
    if was["at_commit"] and sweep["commit_seconds"] < was["commit_seconds"]:
        waits = count_as(sweep["commit_seconds"], "second")
        found.append(f"a commit waits {waits} for the sweep, was {was['commit_seconds']}")
    if before["setup"]["notice_skills"] and not now["setup"]["notice_skills"]:
        found.append("setup.notice_skills is off")
    if before["review"]["before_push"] and not now["review"]["before_push"]:
        found.append("review.before_push is off")
    if sweep["ask_again_at_percent"] > was["ask_again_at_percent"]:
        percent = "a file that the person called fine may change by {}%, was {}%"
        found.append(percent.format(sweep["ask_again_at_percent"], was["ask_again_at_percent"]))
    return found + find_looser_numbers(before, now)


def find_looser_numbers(before: dict[str, Any], now: dict[str, Any]) -> list[str]:
    """
    The settings with which a part that is on does less, or keeps something for less long.
    """
    less = [("sweep", "keep_cleaned_days", "a copy of a cleaned-up file is kept {}", "day")]
    if is_sweep_on(before):
        less += [
            ("sweep", "words", "the sweep reads {} at a time", "word"),
            ("sweep", "seconds", "the sweep waits {} for the model", "second"),
        ]
    if is_pick_up_on(before):
        less += [
            ("handoff", "old_after_days", "a used handoff is deleted after {}", "day"),
            ("handoff", "delete_after_days", "a handoff that was never used is deleted after {}", "day"),
        ]
    found = [
        f"{text.format(count_as(now[group][name], unit))}, was {before[group][name]}"
        for group, name, text, unit in less
        if now[group][name] < before[group][name]
    ]
    models = [config["sweep"]["model"] or "the usual one" for config in (now, before)]
    if is_sweep_on(before) and models[0] != models[1]:
        found.append(f"sweep.model is {models[0]}, was {models[1]}")
    if not is_review_on(before):
        return found
    for name, unit, when, why in (("after_days", "day", "after", "age"), ("after_lines", "line", "at", "size")):
        was, number = before["review"][name], now["review"][name]
        if was and not number:
            found.append(
                f"code that isn't pushed is never reviewed because of its {why}, was {when} {count_as(was, unit)}"
            )
        elif was and number > was:
            found.append(f"code that isn't pushed is reviewed {when} {count_as(number, unit)}, was {was}")
    return found


def show_new_exceptions(root: Path, on_disk: dict[str, Any], hidden: list[PrivateName]) -> None:
    """
    Name them, so that an agent can't quietly excuse itself. The rules use the settings on disk, so both count.
    """
    before = read_committed_config(root)
    if before is None:
        return  # nothing to compare with
    has_rules = any(is_on(config, rule) for config in (before, on_disk) for rule in config["rules"])
    if not (has_rules or is_sweep_on(before) or is_review_on(before) or is_pick_up_on(before)):
        return
    found = find_exceptions(before, on_disk)
    staged = read_blobs(root, [CONFIG], ":").get(CONFIG)
    if staged is None:
        found.append(f"{CONFIG} is no longer in git")
    else:
        try:
            found += find_exceptions(before, parse_config(staged, root / CONFIG))
        except SetupError:
            found.append(f"{CONFIG} can't be read as it is staged")
    if not is_sweep_on(on_disk):  # or the commit waits for the person's yes
        found += [f"{file} is called fine, and the person didn't say so here" for file in find_unsaid(root)]
    if found:
        named = hide(", ".join(dict.fromkeys(found)), hidden)
        print(f"home-keeper: new exceptions in the settings, tell the person: {named}")


# The handoff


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


def save_handoff(root: Path, given: str, environment: Mapping[str, str]) -> int:
    """
    The first line is the subject. One that this session saved before makes room for it.
    """
    session = find_own_session(environment)
    if not session:
        raise SetupError("Only an agent can save a handoff, and no agent's session was found here. Nothing was saved.")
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
    where = say_where(handoff.folder, is_there=True)
    size = max(len(explain_handoff(handoff, why, where).encode()) for why in (CLEARED, SHORTENED, TAKEN))
    if size > MOST_BYTES:
        raise SetupError(
            f"This handoff is {size} bytes, with the lines that home-keeper adds. Take out at least"
            f" {size - MOST_BYTES} bytes, so that it arrives whole. Nothing was saved."
        )
    try:
        is_home = write_handoff(root, handoff)
    except OSError as reason:
        raise SetupError(f"Nothing was saved: {reason}") from None
    print(f"Saved the handoff {name_handoff(handoff)}: {size} of at most {MOST_BYTES} bytes.")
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


def start(event: dict[str, Any], environment: Mapping[str, str]) -> int:
    """
    When a session starts: what waits for it, and that the agent may offer a handoff of its own.
    """
    try:
        project = find_switched_on(event, is_in_use)
        if not project:
            return 0
        root, config = project
        agent, person = pick_up(root, config, event) if is_pick_up_on(config) else NOTHING
    except (SetupError, OSError) as reason:
        print_at_start("", f"home-keeper: no handoff could be picked up: {shorten_line(str(reason))}")
        return 0
    # A session that goes on from an earlier one has it already, and in one that an agent started nobody can answer.
    skill = find_skill(root, environment) if is_reminder_on(config) and event.get("source") != "resume" else ""
    if skill and not is_typed_by_an_agent(environment):
        with_offer = "\n\n".join(filter(None, (agent, OFFER.format(skill=skill))))
        agent = with_offer if len(with_offer.encode()) <= MOST_BYTES else agent
    if event.get("source") in ("startup", "clear") and not is_typed_by_an_agent(environment):
        room = MOST_BYTES - len(f"{agent}\n\n".encode())
        skills = notice_skills(root, config, environment, room)
        agent, person = (
            "\n\n".join(filter(None, (agent, skills.agent))),
            "\n".join(filter(None, (person, skills.person))),
        )
    if event.get("source") != "compact" and not is_typed_by_an_agent(environment):
        room = MOST_BYTES - len(f"{agent}\n\n".encode())
        agent = "\n\n".join(filter(None, (agent, say_what_waits(root, config, environment, room=room))))
    if agent or person:
        print_at_start(agent, person)
    return 0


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


# The reminder


IN_A_RECORD = re.compile('"(?:assistant|compact_boundary|compacted|token_count)"')  # the lines that count


class Record(NamedTuple):
    """
    How full a session is, since it was last shortened or else since it began.
    """

    shortened: int  # how often
    first: Reply | None
    last: Reply | None


def remind(event: dict[str, Any], environment: Mapping[str, str]) -> str:
    """
    With the person's message: say once that the session gets shortened soon, and once more each time after it was.
    Nothing is said where that can't be known.
    """
    try:
        project = find_switched_on(event, is_reminder_on)
    except SetupError:  # wrong settings, which the start of a session tells
        return ""
    if not project:
        return ""
    root, config = project
    in_codex = name_tool(event) == "codex"
    record = read_record(Path(str(event.get("transcript_path"))))
    if not record.first or not record.last:
        return ""
    point = config["handoff"]["shortened_at"] or find_shortening_point(root, record.last, in_codex, environment)
    if not point:
        return ""
    first, now = (100 * reply.tokens // point for reply in (record.first, record.last))
    # One that is past the point is shortened somewhere else.
    if not first < config["handoff"]["remind_at_percent"] <= now < 100 or is_typed_by_an_agent(environment):
        return ""
    try:
        file = find_session_file(open_work_folder(find_main_folder(root)), event, "reminded")
        if not mark_as_reminded(file, record.shortened):
            return ""
    except (SetupError, OSError):  # without the mark, it would come back with every message
        return ""
    if "home-handoff" in str(event.get("prompt")):
        return ""  # the person does it already
    return (
        f"home-keeper: this session is {now}% of the way to where it gets shortened."
        f" To go on in a new one without losing anything, type"
        f" {name_command(root, in_codex, environment)}"
    )


def show_point(root: Path, environment: Mapping[str, str]) -> int:
    """
    Where the session that runs this command gets shortened. home-setup asks the person whether that is right, before
    anything is installed.
    """
    config = load_config_or_defaults(root)
    given, percent = config["handoff"]["shortened_at"], config["handoff"]["remind_at_percent"]
    tool, session = find_own_tool(environment)
    record = find_record(tool, session, environment)
    last = read_record(record).last if record else None
    point = given or (find_shortening_point(root, last, tool == "codex", environment) if last else 0)
    if not point:
        print(
            "home-keeper: nobody can say where this session gets shortened, or it never is. The reminder stays away"
            f" until handoff.shortened_at in {CONFIG} gives that point, in tokens."
        )
        return 0
    who = f"{CONFIG} says that a session is shortened" if given else f"{TOOLS[tool]} shortens this session"
    print(f"home-keeper: {who} at about {point:,} tokens.")
    figure = f"{point * percent // 100:,} tokens"
    print(f"The reminder comes at {percent}% of that, {figure}. handoff.remind_at_percent sets that.")
    return 0


def find_record(tool: str, session: str, environment: Mapping[str, str]) -> Path | None:
    """
    Where the tool writes down this session. A hook is told, and a command has to look.
    """
    claude, codex = find_settings_folders(environment)
    in_codex = codex.glob(f"sessions/*/*/*/rollout-*-{session}.jsonl")
    return next(in_codex if tool == "codex" else claude.glob(f"projects/*/{session}.jsonl"), None)


def mark_as_reminded(file: Path, shortened: int) -> bool:
    """
    Returns whether it wasn't marked yet since the session was last shortened.
    """
    if file.is_file() and file.read_text(encoding="utf-8") == str(shortened):
        return False
    write_whole(file, shortened)
    remove_old_files(file.parent)
    return True


def read_record(file: Path) -> Record:
    """
    What Claude Code or Codex wrote down of the session, one thing on each line. It holds nothing when the file can't be
    read.
    """
    shortened, first, last = 0, None, None
    with suppress(OSError), file.open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            if not IN_A_RECORD.search(line):
                continue  # a record can be very long, and most of it is something else
            with suppress(ValueError):  # half a line, or one of another shape
                entry = json.loads(line)
                kind = pick(entry, str, "type")
                if kind == "compacted" or (kind == "system" and entry.get("subtype") == "compact_boundary"):
                    shortened, first, last = shortened + 1, None, None
                elif kind == "assistant" and not entry.get("isSidechain"):
                    last = read_claude_reply(entry) or last
                elif kind == "event_msg" and pick(entry, str, "payload", "type") == "token_count":
                    last = read_codex_reply(entry) or last
                first = first or last
    return Record(shortened, first, last)


# The hooks of the handoff


# What each switch is called, and the moments that it needs a hook for.
SWITCHES = {
    "pick_up": ("pick-up", ("SessionStart", "UserPromptSubmit", "Stop")),
    "remind": ("reminder", ("SessionStart", "UserPromptSubmit")),
}
TRUST_IN_CODEX = """Codex runs none of them until the person has done this, and again whenever a hook changes:
  1. trust this project, when Codex asks
  2. type /hooks, and trust each one
  3. close Codex, and start Codex again
Whether that was done can't be seen from here."""
STARTS = ("startup", "clear", "compact")  # when a session begins or goes on without what was said
# When somebody's own hook can keep a summary of a session, or give one.
AROUND_A_SESSION = ("SessionStart", "SessionEnd", "PreCompact", "PostCompact", "Stop", "UserPromptSubmit")
ABOUT_A_HANDOFF = re.compile(
    r"hand[-_ ]?(?:off|over)|resume[-_ ]?prompt|summar[iy]|recap"
    r"|(?:last|previous|earlier|next)[-_ ](?:session|conversation)",
    re.IGNORECASE,
)
IN_A_COMMAND = re.compile(r"""[^\s"'`;|&()<>=]+""")
# How a hook runs this script, by its name or by a variable that holds it: "$keeper" hook. PowerShell can put its path
# together between brackets.
AS_A_HOOK = re.compile(r"""(?:home_keeper\.py|\$\{?\w+\}?)["'\\]*\)?\s+hook(?![\w-])""")
OF_THE_COMPUTER = ("/bin/", "/usr/", "/sbin/", "/dev/")  # programs and devices that say nothing about a hook
MOST_OF_A_SCRIPT = 1_000_000  # bytes to read
TOML_HEADER = re.compile(r"""^\s*\[\[?\s*([\w."'@/ -]+?)\s*\]\]?\s*(?:#.*)?$""", re.MULTILINE)
TOML_NAME = re.compile(r""""[^"]*"|'[^']*'|[\w-]+""")
TOML_EVENT = re.compile(r"^\s*([A-Z]\w+)\s*=", re.MULTILINE)
TOML_MATCHER = re.compile(r"""\bmatcher\s*=\s*["']([^"']*)["']""")


class Hook(NamedTuple):
    file: Path
    event: str
    matcher: str
    text: str  # all that was set for it. It can hold a key, so it is never shown

    def is_ours(self) -> bool:
        return "home_keeper.py" in self.text

    def is_right(self) -> bool:
        return bool(AS_A_HOOK.search(self.text))


class HookFile(NamedTuple):
    hooks: list[Hook]
    plugins: dict[str, bool]  # whether each is switched on


def show_hooks(root: Path, environment: Mapping[str, str]) -> int:
    """
    Whether the switches have the hooks that they need, and which others seem to be about a handoff. home-setup runs it,
    so that no model has to open a settings file. What a company set isn't seen.
    """
    config = load_config_or_defaults(root)
    tool, _ = find_own_tool(environment)
    if not tool:
        raise SetupError("only an agent can run this, because it looks at the hooks of the tool that runs it.")
    hooks, closed = find_hooks(root, tool, environment)
    needs, is_well = explain_needs(hooks, config, tool)
    wrong = [
        f"Runs a command that home-keeper doesn't have for hooks: {name_hook(hook)}. It does nothing, and can stop"
        f" every message of the person. {OWN_COMMAND} hooks {tool} --write puts the right one in"
        f" {HOOK_FILES[tool]}."
        for hook in hooks
        if hook.is_ours() and not hook.is_right()
    ]
    others = [hook for hook in hooks if hook.event in AROUND_A_SESSION and not hook.is_ours()]
    about = {hook: is_about_a_handoff(hook, root, environment) for hook in others}
    lines = [f"Seems to be about a handoff too: {name_hook(hook)}." for hook in others if about[hook]]
    lines += [f"Nobody can tell what this one does: {name_hook(hook)}." for hook in others if about[hook] is None]
    lines += [f"Couldn't look in {file}." for file in closed]
    others_say = list(dict.fromkeys(lines)) or ["No other hook seems to be about a handoff."]
    show(f"the hooks of {TOOLS[tool]} here", [*needs, *wrong, *others_say, explain_clearing_up(config)])
    return 0 if is_well and not wrong else 1


def explain_clearing_up(config: dict[str, Any]) -> str:
    old, last = (count_as(config["handoff"][name], "day") for name in ("old_after_days", "delete_after_days"))
    return (
        f"Whatever the switches say, saving a handoff deletes old ones: a used one after {old}"
        " (handoff.old_after_days), or sooner, when the session that got it saves its own. About one that was never"
        f" used, the person is asked after {old}. Without an answer it is deleted after {last}"
        f" (handoff.delete_after_days), and never less than {DAYS_TO_ANSWER} days after the question."
    )


def explain_needs(hooks: list[Hook], config: dict[str, Any], tool: str) -> tuple[list[str], bool]:
    """
    A line for each switch, and whether all that is switched on works.
    """
    switched_on = [switch for switch in SWITCHES if config["handoff"][switch]]
    if not switched_on:
        return ["The pick-up and the reminder are both switched off, so neither does anything."], True
    if not is_in_use(config):
        return [f'home-keeper itself is switched off, with "mode" in {CONFIG}, so nothing of the handoff works.'], False
    there = {
        hook.event
        for hook in hooks
        if hook.is_ours() and hook.is_right() and (hook.event != "SessionStart" or is_for_each_start(hook))
    }
    lines, is_well = [], True
    for switch, (name, events) in SWITCHES.items():
        missing = [event for event in events if event not in there]
        if switch not in switched_on:
            lines.append(f"The {name} is switched off.")
        elif missing:
            is_well = False
            lines.append(f"The {name} is switched on, but doesn't work yet. Missing here: {', '.join(missing)}.")
        else:
            lines.append(f"The {name} is switched on, and its hooks are there.")
    if is_well and tool == "codex":
        lines.append(TRUST_IN_CODEX)
    return lines, is_well


def is_for_each_start(hook: Hook) -> bool:
    return fits_each(hook.matcher, STARTS)


def fits_each(matcher: str, names: Iterable[str]) -> bool:
    if matcher in ("", "*"):
        return True
    try:
        return all(re.fullmatch(matcher, name) for name in names)
    except re.error:
        return False


def name_hook(hook: Hook) -> str:
    return f"{hook.file}, on {hook.event}"


def find_hooks(root: Path, tool: str, environment: Mapping[str, str]) -> tuple[list[Hook], list[Path]]:
    """
    Every hook that this tool runs here, and the files that can't be read.
    """
    claude, codex = find_settings_folders(environment)
    if tool == "claude":
        own, files = claude, list(name_claude_settings(root, environment))
    else:
        own, files = (
            codex,
            [place / name for place in (root / ".codex", codex) for name in ("hooks.json", "config.toml")],
        )
    hooks: list[Hook] = []
    closed: list[Path] = []
    plugins: dict[str, bool] = {}

    def look_in(file: Path) -> None:
        try:
            found = read_hook_file(file)
        except (FileNotFoundError, NotADirectoryError):
            return
        except (OSError, ValueError):
            closed.append(file)
            return
        hooks.extend(found.hooks)
        plugins.update({name: is_on for name, is_on in found.plugins.items() if name not in plugins})

    for file in files:  # the first one that has a plugin decides about it
        look_in(file)
    for name in [name for name, on in plugins.items() if on]:
        plugin, _, market = map(glob.escape, name.partition("@"))
        versions = list(own.glob(f"plugins/cache/{market}/{plugin}/*"))
        if versions:  # an older one can still be there
            look_in(max(versions, key=lambda folder: folder.stat().st_mtime) / "hooks/hooks.json")
    return hooks, closed


def read_hook_file(file: Path) -> HookFile:
    text = file.read_text(encoding="utf-8")
    if file.suffix == ".toml":
        return read_toml_hooks(file, text)
    settings = pick(json.loads(text), dict)
    hooks = [
        Hook(file, event, str(pick(group, dict).get("matcher") or ""), "\n".join(find_texts(hook)))
        for event, groups in pick(settings.get("hooks") or {}, dict).items()
        for group in pick(groups, list)
        for hook in pick(group, list, "hooks")
    ]
    return HookFile(hooks, pick(settings.get("enabledPlugins") or {}, dict))


def find_texts(data: object) -> Generator[str]:
    if isinstance(data, str):
        yield data
    elif isinstance(data, (dict, list)):
        for part in data.values() if isinstance(data, dict) else data:
            yield from find_texts(part)


def read_toml_hooks(file: Path, text: str) -> HookFile:
    """
    From Codex's config.toml. Python 3.9 can't read TOML by itself, so this knows only the ways in which hooks and
    plugins are written there.
    """
    top, *parts = TOML_HEADER.split(re.sub(r"^\s*#.*$", "", text, flags=re.MULTILINE))
    if re.search(r"^\s*hooks\s*[.=]", top, re.MULTILINE):
        raise ValueError("hooks in a form that isn't known here")
    hooks, plugins, matcher = [], {}, ""
    for header, body in zip(parts[::2], parts[1::2]):
        names = [name.strip("\"'") for name in TOML_NAME.findall(header)]
        if names[0] == "plugins" and len(names) == 2:
            plugins[names[1]] = not re.search(r"^\s*enabled\s*=\s*false", body, re.MULTILINE)
        elif names == ["hooks"]:
            _, *events = TOML_EVENT.split(body)
            hooks += [Hook(file, event, find_matcher(own), own) for event, own in zip(events[::2], events[1::2])]
        elif names[0] == "hooks" and len(names) == 2:
            matcher = find_matcher(body)
            hooks += [Hook(file, names[1], matcher, body)] if "command" in body else []
        elif names[0] == "hooks" and names[2:] == ["hooks"]:
            hooks.append(Hook(file, names[1], matcher, body))
    return HookFile(hooks, plugins)


def find_matcher(text: str) -> str:
    found = TOML_MATCHER.search(text)
    return found[1] if found else ""


def is_about_a_handoff(hook: Hook, root: Path, environment: Mapping[str, str]) -> bool | None:
    """
    By its own words, or by those in the script that it runs. None when neither can be seen.
    """
    if ABOUT_A_HANDOFF.search(hook.text):
        return True
    folders = {
        "CLAUDE_PLUGIN_ROOT": hook.file.parent.parent,
        "PLUGIN_ROOT": hook.file.parent.parent,
        "CLAUDE_PROJECT_DIR": root,
        "HOME": Path.home(),
    }
    is_read, is_unseen = False, False
    for word in IN_A_COMMAND.findall(hook.text):
        path = re.sub(
            r"\$\{?(?:env:)?(\w+)\}?", lambda name: str(folders.get(name[1], environment.get(name[1], ""))), word
        )
        path = os.path.expanduser(straighten(path.rstrip("\\")))
        if path.startswith(OF_THE_COMPUTER):
            continue
        script = read_script(root / path)
        if script and ABOUT_A_HANDOFF.search(script):
            return True
        is_read = is_read or bool(script)
        is_unseen = is_unseen or (script is None and "/" in path)
    return None if is_unseen and not is_read else False


def read_script(file: Path) -> str | None:
    """
    Nothing when it isn't there, or when it isn't a text.
    """
    try:
        with file.open("rb") as script:
            content = script.read(MOST_OF_A_SCRIPT)
    except (OSError, ValueError):
        return None
    return None if b"\0" in content else content.decode(errors="replace")


# The hooks of every switch

HOOK_FILES = {"claude": ".claude/settings.json", "codex": ".codex/hooks.json"}  # that everybody on the project shares
SAVES, COMMANDS = "Write|Edit", "Bash|PowerShell"
# The events that each switch needs a hook for, and for which of the agent's tools. One hook for an event does for all.
NEEDS = {
    "rules.on_save": {"PostToolUse": SAVES},
    "rules.names": {"PreToolUse": COMMANDS, "UserPromptSubmit": ""},
    "setup.notice_skills": {"SessionStart": "", "UserPromptSubmit": ""},
    "sweep.after_reply": {"Stop": "", "UserPromptSubmit": "", "PostToolUse": SAVES},
    "sweep.at_commit": {"Stop": "", "UserPromptSubmit": "", "PostToolUse": SAVES, "PreToolUse": COMMANDS},
    **{f"handoff.{switch}": dict.fromkeys(events, "") for switch, (_, events) in SWITCHES.items()},
    "review.before_push": {"PreToolUse": f"{COMMANDS}|Skill", "UserPromptSubmit": "", "SessionStart": ""},
}
RUN_IN_CLAUDE = (
    f'keeper="$CLAUDE_PROJECT_DIR/{HOME}/home_keeper.py"; [ -f "$keeper" ] || exit 0; {FIND_PYTHON} "$keeper" hook; '
    f'done; echo "home-keeper: this wasn\'t checked, {NO_PYTHON}." >&2; exit 1'
)
RUN_IN_CODEX = (
    f'keeper="$(git rev-parse --show-toplevel)/{HOME}/home_keeper.py"; [ ! -f "$keeper" ] || python3 "$keeper" hook'
)
RUN_IN_CODEX_ON_WINDOWS = (
    f"$ErrorActionPreference = 'Stop'; $keeper = \"$(git rev-parse --show-toplevel)/{HOME}/home_keeper.py\"; "
    "if (Test-Path $keeper) { py -3 $keeper hook; exit $LASTEXITCODE }"
)
WAKE_CLAUDE = RUN_IN_CLAUDE.replace(" hook;", " hook --wake;")
SET_BY_US = ("type", "command", "commandWindows", "async", "asyncRewake")
# The commands that home-keeper had for its hooks before, and one that somebody copied with a slip: "hooks". With
# anything more in it, somebody else wrote a part.
KEEPER = r'"(?:\$CLAUDE_PROJECT_DIR|\$\(git rev-parse --show-toplevel\))/\.home-keeper/home_keeper\.py"'
FROM_BEFORE = re.compile(
    rf'(?:keeper={KEEPER}; )?(?:\[ ! -f (?:{KEEPER}|"\$keeper") \] \|\| )?'
    rf'(?:python3?|py -3) (?:{KEEPER}|"\$keeper") hooks?(?: --wake)?'
)


class Need(NamedTuple):
    switches: list[str]
    tools: list[str]  # of the agent, such as Bash. None for an event that isn't about one


def find_events(config: dict[str, Any], tool: str) -> dict[str, Need]:
    """
    For each event, the switches that are on and need a hook for it.
    """
    needs: dict[str, Need] = {}
    without = explain_no_hook(config, tool)
    for switch, events in NEEDS.items():
        if not is_switched_on(config, switch) or switch in without:
            continue
        for event, tools in events.items():
            need = needs.setdefault(event, Need([], []))
            need.switches.append(switch)
            need.tools.extend(one for one in tools.split("|") if one and one not in need.tools)
    return needs


def is_switched_on(config: dict[str, Any], switch: str) -> bool:
    group, _, name = switch.partition(".")
    return is_in_use(config) and bool(config[group][name])


def explain_off(root: Path, config: dict[str, Any]) -> list[str]:
    """
    The switches that are off, and apart from those the ones that the settings don't have: nobody was asked about them.
    """
    if not is_in_use(config):
        return []
    off = [switch for switch in NEEDS if not is_switched_on(config, switch)]
    written = json.loads((root / CONFIG).read_text(encoding="utf-8"))
    new = [switch for switch in off if switch.partition(".")[2] not in written.get(switch.partition(".")[0], {})]
    lines = {
        "switched off": [switch for switch in off if switch not in new],
        "off, and new since this project was set up, so nobody was asked yet": new,
    }
    return [f"{what}: {name_all(switches)}" for what, switches in lines.items() if switches]


def explain_no_hook(config: dict[str, Any], tool: str) -> dict[str, str]:
    """
    The switches that are on and get no hook here, each with the reason.
    """
    reasons = {}
    if tool == "codex":
        reasons["rules.on_save"] = "rules.on_save does nothing in Codex, which never says that a note was saved"
    if not config["setup"]["done"]:
        reasons["setup.notice_skills"] = (
            f"setup.notice_skills waits: setup.done isn't true in {HOME}/config.json yet. Setup sets it, and then this"
            " has to run again"
        )
    return {switch: reason for switch, reason in reasons.items() if is_switched_on(config, switch)}


def explain_no_push_file(root: Path, config: dict[str, Any]) -> list[str]:
    """
    The review has a file in Git's own folder too, for a push by hand. Only install writes that one.
    """
    path = find_in_git_folder(root, "hooks/pre-push")
    there = path.exists() and "home_keeper.py check --push" in path.read_text(encoding="utf-8", errors="replace")
    if there or not is_review_on(config):
        return []
    run = f"{OWN_COMMAND} install ."
    return [
        f"review.before_push: no reminder for a push by hand in {path}. Run {run} too, unless a hook manager has it"
    ]


def write_command(event: str, need: Need, tool: str) -> dict[str, Any]:
    """
    What home-keeper sets in its hook. A reply never waits at its end, and with the sweep that can wake the agent.
    """
    if tool == "codex":
        beside = {"async": True} if event == "Stop" else {}
        return {"type": "command", "command": RUN_IN_CODEX, "commandWindows": RUN_IN_CODEX_ON_WINDOWS, **beside}
    if event != "Stop":
        return {"type": "command", "command": RUN_IN_CLAUDE}
    if any(switch.startswith("sweep.") for switch in need.switches):
        return {"type": "command", "command": WAKE_CLAUDE, "asyncRewake": True}
    return {"type": "command", "command": RUN_IN_CLAUDE, "async": True}


class HookChange(NamedTuple):
    what: str  # "add" or "renew"
    hook: str


def fit_hooks(settings: dict[str, Any], needs: dict[str, Need], tool: str) -> tuple[list[HookChange], list[str]]:
    """
    Give the settings of the tool the hooks that it needs, and leave all that somebody else wrote in them. Returns what
    that changed, and what it left for the person to look at.
    """
    changes, left = [], []
    hooks = settings.setdefault("hooks", {}) if needs else settings.get("hooks", {})
    for event, need in needs.items():
        groups = hooks.setdefault(event, [])
        command = write_command(event, need, tool)
        ours = [(group, entry) for group in groups for entry in group["hooks"] if runs_home_keeper(entry)]
        if not ours:
            groups.append({**set_matcher("|".join(need.tools)), "hooks": [command]})
            changes.append(HookChange("add", name_event(event, "|".join(need.tools))))
        for group, entry in ours:
            if not is_only_ours(entry):
                left.append(f"left {event} as it is, because its command does more than home-keeper's")
                continue
            before = str(group.get("matcher") or "")
            matcher = widen(before, event, need.tools)
            now = {**command, **{name: value for name, value in entry.items() if name not in SET_BY_US}}
            if (matcher, now) == (before, entry):
                continue
            changes.append(HookChange("renew", name_event(event, matcher)))
            if matcher != before and len(group["hooks"]) > 1:  # the others in it keep theirs
                group["hooks"].remove(entry)
                groups.append({**set_matcher(matcher), "hooks": [now]})
                continue
            group["hooks"][group["hooks"].index(entry)] = now
            if matcher != before:
                group.pop("matcher", None)
                group.update(set_matcher(matcher))
    left += [
        f"{event} is there, and nothing that is switched on needs it. It does nothing, so I left it"
        for event, groups in hooks.items()
        if event not in needs and any(runs_home_keeper(entry) for group in groups for entry in group["hooks"])
    ]
    return changes, left


def set_matcher(matcher: str) -> dict[str, str]:
    return {"matcher": matcher} if matcher else {}


def name_event(event: str, matcher: str) -> str:
    return f"{event}, for {matcher}" if matcher else event


def widen(matcher: str, event: str, tools: list[str]) -> str:
    """
    A matcher that lets the hook run for each of these, and for all that it ran for before.
    """
    if event == "SessionStart":
        return matcher if fits_each(matcher, STARTS) else ""
    return "|".join([matcher, *(tool for tool in tools if not fits_each(matcher, [tool]))])


def runs_home_keeper(entry: dict[str, Any]) -> bool:
    command = str(entry.get("command"))
    return "home_keeper.py" in command and bool(AS_A_HOOK.search(command) or FROM_BEFORE.fullmatch(command))


def is_only_ours(entry: dict[str, Any]) -> bool:
    command = entry["command"]
    is_known = command in (RUN_IN_CLAUDE, WAKE_CLAUDE, RUN_IN_CODEX) or FROM_BEFORE.fullmatch(command)
    return bool(is_known) and entry.get("commandWindows", RUN_IN_CODEX_ON_WINDOWS) == RUN_IN_CODEX_ON_WINDOWS


def find_hook_file(root: Path, tool: str, environment: Mapping[str, str]) -> Path:
    """
    The one that the project shares. What belongs to the person is never opened, also not through a link.
    """
    file = (root / HOOK_FILES[tool]).resolve()
    own = [folder.resolve() for folder in find_settings_folders(environment)]
    if root.resolve() not in file.parents:
        raise SetupError(f"{HOOK_FILES[tool]} is a link to a file outside this project, so I left it alone.")
    if file.parent in own:
        raise SetupError(f"{HOOK_FILES[tool]} here is in the folder with your own settings, so I left it alone.")
    return file


def read_settings(text: str) -> dict[str, Any]:
    """
    A ValueError when it isn't as the tool wants it. Of a name that is there twice, one would get lost.
    """

    def take_once(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        if len(dict(pairs)) != len(pairs):
            raise ValueError("a name is there twice")
        return dict(pairs)

    settings = pick(json.loads(text, object_pairs_hook=take_once), dict)
    for groups in pick(settings.get("hooks", {}), dict).values():
        for group in pick(groups, list):
            for entry in pick(group, list, "hooks"):
                pick(entry, dict)
    return settings


def open_settings(root: Path, tool: str, environment: Mapping[str, str]) -> tuple[Path, str, dict[str, Any]]:
    """
    The file, its text and what that holds. The last two are empty when there is none yet.
    """
    file = find_hook_file(root, tool, environment)
    if not file.exists():
        return file, "", {}
    try:
        text = file.read_bytes().decode()
        return file, text, read_settings(text)
    except (OSError, ValueError) as error:
        why = shorten_line(str(error))
        raise SetupError(f"{HOOK_FILES[tool]} can't be read as settings, so I left it alone: {why}") from None


def write_settings(file: Path, settings: dict[str, Any], before: str) -> None:
    """
    In the shape that the file had, so that the person sees only what is new.
    """
    space = re.search(r'\n([ \t]+)"', before)
    text = json.dumps(settings, indent=space[1] if space else 2, ensure_ascii=False)
    text += "\n" if before.endswith("\n") or not before else ""
    text = text.replace("\n", "\r\n") if "\r\n" in before else text
    file.parent.mkdir(exist_ok=True)
    part = file.with_name(f"{file.name}.{os.getpid()}.part")
    part.write_bytes(text.encode())
    if before:
        shutil.copymode(file, part)
    part.replace(file)


def run_hooks(root: Path, tool: str | None, writes: bool, environment: Mapping[str, str]) -> int:
    """
    Show which hooks the switches need, or write them. home-setup runs it, so that no model has to copy one.
    """
    command = f"{OWN_COMMAND} hooks"
    tool = tool or find_own_tool(environment)[0]
    if not tool:
        raise SetupError(
            f"nobody can tell which agent runs this. Say whose hooks: {command} claude, or {command} codex"
        )
    name = HOOK_FILES[tool]
    config = load_config(root)
    needs = find_events(config, tool)
    file, before, settings = open_settings(root, tool, environment)
    changes, left = fit_hooks(settings, needs, tool)
    if changes and writes:
        try:
            write_settings(file, settings, before)
        except OSError as error:
            raise SetupError(f"{name} can't be written, so nothing was changed: {error.strerror}") from None
    lines = [f"{f'{what}ed' if writes else f'would {what}'} {hook}" for what, hook in changes]
    if not changes or writes:
        switches = dict.fromkeys(switch for need in needs.values() for switch in need.switches)
        lines.append(f"all there, for {name_all(switches)}" if needs else "nothing that is switched on needs a hook")
    lines += [*explain_no_hook(config, tool).values(), *explain_no_push_file(root, config), *left]
    lines += explain_off(root, config)
    show(f"the hooks of {TOOLS[tool]} here, in {name}", lines)
    if changes and not writes:
        print(f"Nothing is written yet. This writes it: {command} {tool} --write")
    elif needs and tool == "codex":
        print(TRUST_IN_CODEX)
    return 0


def explain_missing_hooks(root: Path, config: dict[str, Any], environment: Mapping[str, str]) -> list[str]:
    """
    A line for each tool with a switch that is on and has no hook in the project's file. It can have one elsewhere, so
    this says only what was seen.
    """
    own = find_own_tool(environment)[0]
    used = [tool for tool, file in HOOK_FILES.items() if (root / file).exists()]
    lines = []
    for tool in [own] if own else used or HOOK_FILES:
        needs = find_events(config, tool)
        try:
            hooks = open_settings(root, tool, environment)[2].get("hooks", {}) if needs else {}
        except SetupError as problem:
            lines.append(str(problem))
            continue
        missing = [event for event, need in needs.items() if not is_heard(event, need, hooks.get(event, []))]
        switches = dict.fromkeys(switch for event in missing for switch in needs[event].switches)
        if missing:
            lines.append(
                f"no hook on {name_all(missing)} in {HOOK_FILES[tool]}, for {name_all(switches)}. It can be in a file"
                f" that I don't look in. If it isn't, this adds it: {OWN_COMMAND} hooks {tool} --write"
            )
    return lines


def is_heard(event: str, need: Need, groups: list[dict[str, Any]]) -> bool:
    """
    Whether one of these runs home-keeper, in whatever form, for at least one of the agent's tools that it is about.
    """
    names = [[tool] for tool in need.tools] or [STARTS if event == "SessionStart" else ()]
    return any(
        runs_home_keeper(entry)
        and AS_A_HOOK.search(entry["command"])
        and any(fits_each(str(group.get("matcher") or ""), some) for some in names)
        for group in groups
        for entry in group["hooks"]
    )


def name_all(names: Iterable[str]) -> str:
    *others, last = names
    return f"{', '.join(others)} and {last}" if others else last


# The skill sets

SKILL_LOCK = "skills-lock.json"  # where npx skills writes down what it installed
SAID_ABOUT_SKILLS = "skills.json"  # in the work folder
SKIPPED = "home-keeper.skip-skills"  # in Git's own settings: what the person said no to. Others on the project may not
SKIP = re.compile(  # the person's whole message, such as "skip skills 1 and 2"
    rf"[{AROUND_A_YES}]*(?:please )?skip ((?:the |all |both )*)skills?((?:(?:[ ,]|and)+\d+)*)"
    rf"(?:,? please)?[{AROUND_A_YES}]*",
    re.IGNORECASE,
)
KINDS_OF_NOTICE = {"new": "the skill set", "gone": "the skill set", "missing": "the skill"}
MATT_POCOCK = "mattpocock/skills"
HOME_KEEPER = "home-keeper"  # the last part of its own source, and its plugin. It is left out
LEFT_BEHIND = {".specify": "spec-kit", TRACKER: MATT_POCOCK}  # by a skill set, in the project
AS_A_PLUGIN = {"mattpocock-skills": MATT_POCOCK}  # the ones with another name when npx skills installs them
# An agent reads it. A path is private, and so can an address be that has a password in it.
SAFE_NAME = re.compile(r"(?![./]|.*//[^/]*@)[\w.@/:+-]{1,100}")
# How a skill says that it needs another one, by a name without a plugin before it. No other wording is sure.
CALLS_A_SKILL = re.compile(
    r"\b(?:call|use|invoke|calling|using|invoking)s? the Skill tool(?: once| twice)?,? (?:with|for)"
    r"((?:(?:,| and|, and)? (?:\"[\w-]+\"|`[\w-]+`|\*\*[\w-]+\*\*)(?![\w:]))+)",
    re.IGNORECASE,
)
# With one of these in the sentence, the skill can do without the other one, or the words are about something else.
NOT_SURE = re.compile(
    r"\b(?:if|unless|optional(?:ly)?|never|not|without|instead|or|may|might|can|could|example)\b|n't", re.I
)
SENTENCE_END = re.compile(r"(?<=[.!?:;])\s+|\n\s*\n|\n\s*(?:[-*]|\d+\.)\s")
IN_A_FENCE = re.compile(r"^\s*(```|~~~).*?^\s*\1", re.MULTILINE | re.DOTALL)
IN_BACKTICKS = re.compile(r"`[^`\n]*`")
FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
NAME_OF_A_SKILL = re.compile(r"""^name:\s*["']?([\w-]+)""", re.MULTILINE)
# These come with Claude Code itself, and no folder shows them.
BUILT_IN = (
    *("batch", "claude-api", "code-review", "debug", "init", "loop", "review", "run", "schedule", "security-review"),
    *("simplify", "update-config", "verify"),
)


class SkillSets(NamedTuple):
    now: list[str]  # what the settings have to say
    new: list[str]
    gone: list[str]


def find_signs(root: Path, environment: Mapping[str, str]) -> dict[str, bool]:
    """
    Each skill set that left a sign in the project, and whether it surely has skills. A plugin can have none, and that
    shows only on a computer where it is installed.
    """
    signs = {name: True for sign, name in LEFT_BEHIND.items() if (root / sign).exists()}
    signs.update({source: True for source in read_sources(root).values() if posixpath.basename(source) != HOME_KEEPER})
    for plugin in find_shared_plugins(root):
        name = AS_A_PLUGIN.get(plugin.partition("@")[0], plugin)
        if SAFE_NAME.fullmatch(plugin) and plugin.partition("@")[0] != HOME_KEEPER:
            signs[name] = signs.get(name, False) or has_skills(plugin, environment)
    return signs


def read_sources(root: Path) -> dict[str, str]:
    """
    Where each skill came from that npx skills installed in the project, as far as that can be shown.
    """
    file = root / SKILL_LOCK
    try:
        skills = pick(json.loads(file.read_text(encoding="utf-8")), dict, "skills") if file.is_file() else {}
        sources = {name: str(pick(skill, dict).get("source")) for name, skill in skills.items()}
    except (OSError, ValueError):
        raise SetupError(f"{SKILL_LOCK} can't be read") from None
    return {name: source for name, source in sources.items() if SAFE_NAME.fullmatch(source)}


def find_shared_plugins(root: Path) -> list[str]:
    """
    The ones that the project switches on for everybody.
    """
    plugins: dict[str, bool] = {}
    for file in (root / ".claude/settings.json", root / ".codex/config.toml"):
        with suppress(OSError, ValueError):  # not there, or for its own tool to complain about
            plugins.update(read_hook_file(file).plugins)
    return [name for name, is_switched_on in plugins.items() if is_switched_on]


def has_skills(plugin: str, environment: Mapping[str, str]) -> bool:
    name, _, market = map(glob.escape, plugin.partition("@"))
    folders = [own / "plugins/cache" for own in find_settings_folders(environment)]
    return any(any(folder.glob(f"{market}/{name}/*/skills/**/SKILL.md")) for folder in folders)


def find_changes(root: Path, config: dict[str, Any], environment: Mapping[str, str]) -> SkillSets:
    """
    What is installed beside what the settings say. A name that no sign can stand for is never called gone. What the
    person said no to stays as it is in the settings.
    """
    skipped = read_skipped(root)
    known = [str(name) for name in config["setup"]["skill_sets"]]
    signs = find_signs(root, environment)
    here = [name for name, is_sure in signs.items() if is_sure and f"new {name}" not in skipped]
    around = {**signs, **find_signs(find_main_folder(root), environment)}
    lost = [name for name in known if name not in around and f"gone {name}" not in skipped]
    gone = [name for name in lost if name in LEFT_BEHIND.values() or re.search("[/@]", name)]
    return SkillSets(
        now=sorted({*here, *known} - set(gone)),
        new=sorted(set(here) - set(known)),
        gone=[name for name in gone if SAFE_NAME.fullmatch(name)],
    )


def find_missing(root: Path, environment: Mapping[str, str]) -> dict[str, list[str]]:
    """
    Each skill that isn't here, and the project's own skills that need it. Those of a plugin are left to its tool, which
    knows what a plugin needs.
    """
    folders = (root / ".agents/skills", root / ".claude/skills", root / ".codex/skills")
    needed: dict[str, set[str]] = defaultdict(set)
    for file in [file for folder in folders for file in folder.glob("*/SKILL.md")]:
        for name in find_needs(file.read_text(encoding="utf-8", errors="replace")):
            needed[name].add(re.sub(r"[^\w.-]", "-", file.parent.name))  # an agent reads it, so it is no sentence
    missing = needed.keys() - set(BUILT_IN)
    missing -= find_names(root, environment) if missing else set()
    caches = [own / "plugins/cache" for own in find_settings_folders(environment)]
    return {
        name: sorted(needed[name])
        for name in sorted(missing)
        if not any(any(cache.glob(f"**/{name}/SKILL.md")) for cache in caches)
    }


def find_needs(text: str) -> set[str]:
    """
    The skills that this one can't do without.
    """
    text = IN_A_FENCE.sub("", FRONT_MATTER.sub("", text))
    text = IN_BACKTICKS.sub(lambda code: "" if " " in code[0] else code[0], text)
    sentences = [" ".join(sentence.split()) for sentence in SENTENCE_END.split(text) if "Skill tool" in sentence]
    return {
        name
        for sentence in sentences
        if not NOT_SURE.search(sentence)
        for names in CALLS_A_SKILL.findall(sentence)
        for name in re.findall(r"[\"`*]([\w-]{1,64})[\"`*]", names)
    }


def find_names(root: Path, environment: Mapping[str, str]) -> set[str]:
    """
    Every skill that an agent can load here, except from a plugin.
    """
    places = {root, find_main_folder(root)}
    claude, codex = find_settings_folders(environment)
    folders = [place / own / "skills" for place in places for own in (".agents", ".claude", ".codex")]
    folders += [Path.home() / ".agents/skills", claude / "skills", codex / "skills", codex / "skills/.system"]
    files = [file for folder in folders for file in folder.glob("*/SKILL.md")]
    listed = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", ":(glob)**/SKILL.md")
    files += [file for name in split_names(listed) if (file := root / name).is_file()]
    names = {file.parent.name for file in files}
    for file in files:
        top = FRONT_MATTER.match(file.read_text(encoding="utf-8", errors="replace"))
        names.update(NAME_OF_A_SKILL.findall(top[1]) if top else [])
    commands = [claude / "commands", *(place / ".claude/commands" for place in places)]
    return names.union(file.stem for folder in commands for file in folder.glob("**/*.md"))


def find_notices(root: Path, config: dict[str, Any], environment: Mapping[str, str]) -> dict[str, str]:
    """
    What the person may want to know about the skills here. The first part of each stays the same when its words change.
    """
    sets = find_changes(root, config, environment) if config["setup"]["done"] else SkillSets([], [], [])
    found = {f"new {name}": f"the skill set {name} is here, and the settings don't have it" for name in sets.new}
    found.update(
        {f"gone {name}": f"the skill set {name} is in the settings, and isn't here any more" for name in sets.gone}
    )
    for name, needed_by in find_missing(root, environment).items():
        found[f"missing {name}"] = explain_missing(root, name, needed_by)
    skipped = read_skipped(root)
    return {about: line for about, line in found.items() if about not in skipped}


def explain_missing(root: Path, name: str, needed_by: list[str]) -> str:
    first, *others = needed_by
    if len(others) > 1:
        others = [f"{others[0]} and {len(others) - 1} more"]
    needing = ", ".join(needed_by[:1] + others) if len(needed_by) > 2 else " and ".join(needed_by)
    source = read_sources(root).get(first)
    came = f". {first} came from {source}" if source else ""
    return f"the skill {name} isn't here, and {needing} need{'' if others else 's'} it{came}"


def show_skills(root: Path, environment: Mapping[str, str]) -> int:
    """
    home-setup runs it, so that setup and the hooks give the same answer.
    """
    is_installed = (root / CONFIG).exists()
    config = load_config_or_defaults(root)
    here = find_changes(root, config, environment).now
    is_right = here == sorted(config["setup"]["skill_sets"])
    found = find_notices(root, config, environment)
    numbers: dict[str, int] = {}
    with suppress(OSError):  # without a number, where nothing can be written, nobody can say no to it
        numbers = keep_said(root, found) if is_installed else {}
    show(
        "the skill sets here",
        [f"setup.skill_sets {'is right already:' if is_right else 'has to be'} {json.dumps(here)}."],
    )
    show("to put right", [f"{numbers[about]}: {line}" if numbers else line for about, line in found.items()])
    show("to leave alone", [f"the person said no to: {name_notices(read_skipped(root))}"] if read_skipped(root) else [])
    return 0


def notice_skills(root: Path, config: dict[str, Any], environment: Mapping[str, str], room: int = MOST_BYTES) -> Told:
    """
    What nobody said yet about the skills here. It is marked before it is said, so that it comes only once, at a start
    or at a commit. Where an agent started this one, nobody can answer, so it waits. Whatever goes wrong here stops
    neither, and home-setup tells it.
    """
    if not (is_in_use(config) and config["setup"]["done"] and config["setup"]["notice_skills"]):
        return NOTHING
    try:
        found = find_notices(root, config, environment)
        said = read_said(root)
        new = [about for about in found if about not in said][:MOST_WAITING]
        if not new or count_agents() > 1:
            return NOTHING
        told = explain_notices(root, dict(enumerate(map(found.__getitem__, new), len(said) + 1)), environment)
        if len(told.agent.encode()) > room:
            return NOTHING
        keep_said(root, new)
    except (SetupError, OSError):
        return NOTHING
    return told


def read_said(root: Path) -> dict[str, int]:
    """
    What was said about the skills here, in any worktree, and the number that it had.
    """
    try:
        said = pick(json.loads((find_main_folder(root) / WORK / SAID_ABOUT_SKILLS).read_text(encoding="utf-8")), dict)
    except (OSError, ValueError):  # none yet, or damaged
        return {}
    return said if all(type(number) is int for number in said.values()) else {}


def keep_said(root: Path, found: Iterable[str]) -> dict[str, int]:
    said = read_said(root)
    new = [about for about in found if about not in said]
    said.update({about: number for number, about in enumerate(new, len(said) + 1)})
    write_whole(open_work_folder(find_main_folder(root)) / SAID_ABOUT_SKILLS, said)
    return said


def read_skipped(root: Path) -> list[str]:
    return read_setting(root, "--get-all", SKIPPED).splitlines()


def name_notices(notices: Iterable[str]) -> str:
    """
    From "missing tdd" to "the skill tdd".
    """
    return ", ".join(
        f"{KINDS_OF_NOTICE.get(kind, '')} {name}" for kind, _, name in (one.partition(" ") for one in notices)
    )


def take_skip(event: dict[str, Any], environment: Mapping[str, str]) -> str:
    """
    Leave alone from now on what the person's message names. Returns what to tell them.
    """
    said = SKIP.fullmatch(str(event.get("prompt")))
    if not said:
        return ""
    try:
        project = find_switched_on(event, is_in_use)
        waiting = find_waiting(project, environment) if project else {}
        if not project or not waiting:
            return ""  # a message like any other
        if is_typed_by_an_agent(environment):
            raise refuse_an_agent(explain_terminal(f"skills skip {min(waiting)}"))
        numbers = [int(number) for number in re.findall(r"\d+", said[2])]
        if not numbers and (len(waiting) == 1 or re.search("all|both", said[1], re.IGNORECASE)):
            numbers = list(waiting)
        return f"home-keeper: {skip(project.root, numbers, waiting)}"
    except (SetupError, OSError) as problem:
        return f"home-keeper: nothing was changed: {problem}"


def find_waiting(project: Project, environment: Mapping[str, str]) -> dict[int, str]:
    """
    What was said and is still so, by its number.
    """
    found = find_notices(project.root, project.config, environment)
    return {number: about for about, number in read_said(project.root).items() if about in found}


def skip(root: Path, numbers: list[int], waiting: dict[int, str]) -> str:
    """
    Kept in Git's settings on this computer: what is missing here can be there on another one.
    """
    if not numbers or set(numbers) - set(waiting):
        raise SetupError(f"say it with the numbers: {', '.join(map(str, sorted(waiting))) or 'none is waiting'}")
    chosen = [waiting[number] for number in dict.fromkeys(numbers)]
    for about in chosen:
        git(root, "config", "--local", "--add", SKIPPED, about)
    return f"left alone from now on, as the person said: {name_notices(chosen)}."


def skip_in_terminal(root: Path, numbers: list[int], environment: Mapping[str, str]) -> int:
    if is_run_by_an_agent(environment):
        raise refuse_an_agent(explain_typing(f"skip skills {numbers[0]}", f"skills skip {numbers[0]}"))
    print(skip(root, numbers, find_waiting(Project(root, load_config(root)), environment)))
    return 0


def explain_notices(root: Path, lines: dict[int, str], environment: Mapping[str, str]) -> Told:
    listed = "".join(f"\n- {number}: {line}." for number, line in lines.items())
    nearest = find_nearest_agent()
    in_codex = nearest.name == "codex" if nearest else SESSION_OF_A_COMMAND["codex"] in environment
    setup = name_command(root, in_codex, environment, "home-setup")
    no = f'"skip skills {" and ".join(map(str, lines))}"'
    return Told(
        f"home-keeper: about the skills in this project:{listed}\nAt the end of your next reply, whatever it is about,"
        f" tell the person this once, with both answers, and leave it to them. To put it right they type {setup}, which"
        f" changes nothing before their yes. For a no they type {no} as their whole message to you.",
        f"home-keeper: about the skills in this project:{listed}\nType {setup} to put it right, or {no} to leave it.",
    )


# An agent is about to push


def answer_before_command(event: dict[str, Any], environment: Mapping[str, str]) -> int:
    """
    Turn back a push once, when it has code that nobody reviewed. Then look at the text that the command sends. A tool
    reads only one answer, so what both say goes in one.
    """
    push = look_before_push(event, environment)
    text = Verdict() if push.held else look_before_sending(event)
    held = push.held or text.held
    said = [one for one in (push.said, text.said) if one]
    if held:  # what isn't run needs no line
        output = {"permissionDecision": "deny", "permissionDecisionReason": held}
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", **output}}))
    elif said:
        output = {"additionalContext": "\n".join(f"{one} Tell the person." for one in said)}
        answer = {"systemMessage": "\n".join(said), "hookSpecificOutput": {"hookEventName": "PreToolUse", **output}}
        print(json.dumps(answer))
    return 0


# Commands


def check(root: Path, staged: bool) -> int:
    config = load_config(root)
    hidden = check_names(root) if staged and is_on(config, "names") else []
    if staged:
        remove_old_copies(root)
        show_new_exceptions(root, config, hidden)
    is_held = bool(hidden)
    if staged:
        try:
            is_held = hold_unsaid(root, config, hidden) or is_held
            is_held = hold_private(root, config, hidden) or is_held
        except (SetupError, OSError) as problem:
            print(f"home-keeper: this commit wasn't checked for private things: {shorten_line(str(problem))}.")
    if staged and not is_held:  # one that waits has enough to say, and this comes only once
        # In the words for the person, who may read it in their own terminal
        told = notice_skills(root, config, os.environ).person
        once = "Tell the person this at the end of your reply, because it comes only once."
        print(f"{told}\n{once}\n" if told else "", end="")
    if config["mode"] == "off" or (staged and not is_on(config, "on_commit")):
        return 1 if is_held else 0
    notes = notes_staged(root) if staged else notes_on_disk(root)
    now = explain_working_files(root, find_problems(notes, config), config)
    new, old = split_new_from_old(now, find_problems(notes_in_last_commit(root), config))
    refused = find_refused(now, new, config)
    show("refused", [hide(message, hidden) for message in refused])
    show("warning only", [hide(message, hidden) for message in new if message not in refused])
    if not staged:
        show("already there (these may only get better)", old)
        if not now:
            print(f"home-keeper: all clear, {len(notes)} files read")
        if is_on(config, "names"):
            read_private_or_say(root)
        show("the hooks of what is switched on", explain_missing_hooks(root, config, os.environ))
    return 1 if refused or is_held else 0


def list_notes(root: Path) -> int:
    config = load_config_or_defaults(root)
    notes = without_ignored(notes_on_disk(root), config)
    links = find_links(notes)
    problems = find_problems(notes, config)
    days = last_changes(root)
    print("| Note | Words | Last changed | Links to it | Breaks |")
    print("| --- | --- | --- | --- | --- |")
    for path, text in sorted(notes.items()):
        broken = ", ".join(rule for rule, where in problems if where == path)
        day = days.get(path, "not committed")
        print(f"| {path} | {len(text.split())} | {day} | {len(find_sources(path, links))} | {broken} |")
    words = sum(len(text.split()) for text in notes.values())
    print(f"\n{len(notes)} note{'' if len(notes) == 1 else 's'}, {words} words")
    return 0


def hook(can_wake: bool) -> int:
    if os.environ.get(IN_A_SWEEP):
        return 0
    try:
        event = json.load(sys.stdin)
        if not isinstance(event, dict):
            raise ValueError("no object")
    except ValueError:
        return tell_what_failed("it couldn't read what the tool told it")
    try:
        return answer_event(event, can_wake)
    except OSError as reason:  # such as its own folder, when that can't be written in
        return tell_what_failed(shorten_line(str(reason)))


def tell_what_failed(why: str) -> int:
    """
    Codex shows this line to the person with every event. Claude Code leaves it out for a hook that runs in the
    background, and shows it for the others. Both call a hook that ends with an error broken.
    """
    print(json.dumps({"systemMessage": f"home-keeper: this step wasn't checked: {why}. Work goes on."}))
    return 0


def answer_event(event: dict[str, Any], can_wake: bool) -> int:
    name = event.get("hook_event_name")
    if name in ("SessionStart", "UserPromptSubmit", "Stop"):
        bring_home(event)
    if name in ("PreToolUse", "UserPromptSubmit"):
        see_other_review(event)
    if name == "PreToolUse":
        read_ahead(event)
        return answer_before_command(event, os.environ)
    if name == "SessionStart":
        return start(event, os.environ)
    if name == "UserPromptSubmit":
        use_handoff(event)
        said = (
            take_yes(event, os.environ)
            or take_answer(event, os.environ)
            or take_model(event, os.environ)
            or take_skip(event, os.environ)
        )
        return pass_findings_on(event, said, remind(event, os.environ))
    if name == "Stop":
        return sweep(event, can_wake)
    keep_what_was_written(event)
    saved = Path(event.get("tool_input", {}).get("file_path") or "")
    if not is_note(saved.name) or not saved.is_file():
        return 0
    try:
        root = find_root(saved.parent)
    except SetupError:
        return 0  # not in a git repo
    if not (root / CONFIG).is_file():
        return 0
    config = load_config(root)
    if not is_on(config, "on_save"):
        return 0
    path = (saved.parent.resolve() / saved.name).relative_to(root.resolve()).as_posix()
    now = {key: problem for key, problem in find_problems(notes_on_disk(root), config).items() if key[1] == path}
    now = explain_working_files(root, now, config)
    new, _ = split_new_from_old(now, find_problems(notes_in_last_commit(root), config))
    if new:
        output = {
            "hookEventName": "PostToolUse",
            "additionalContext": "home-keeper: " + " ".join(new),
        }
        print(json.dumps({"hookSpecificOutput": output}))
    return 0


def run_handoff(root: Path, args: argparse.Namespace) -> int:
    if args.do == "save":
        return save_handoff(root, sys.stdin.read(), os.environ)
    if args.do == "point":
        return show_point(root, os.environ)
    if args.do == "hooks":
        return show_hooks(root, os.environ)
    if args.do in ("keep", "let-go"):
        return answer_in_terminal(root, args.number, args.do == "keep", os.environ)
    return take_handoff(root, args.session, os.environ) if args.do == "take" else list_handoffs(root)


def ask_agents_to_keep_private_things_out(root: Path) -> None:
    rules = next((root / name for name in LOADED_WITHOUT_A_LINK if (root / name).is_file()), root / "AGENTS.md")
    if add_keep_out(rules, root):
        print(f"Added a line to {rules}, asking agents to leave out private details. Read it before you commit.")
    else:
        print(f"I didn't change {rules.name}. Make sure it has this line:")
        print(f"  {KEEP_OUT}")


def add_keep_out(rules: Path, root: Path) -> bool:
    """
    Add the line, unless it is there already, it doesn't fit the limit or the file isn't this repo's to change.
    """
    if not rules.is_file() or root.resolve() not in rules.resolve().parents:
        return False
    text = rules.read_text(encoding="utf-8", errors="replace")
    end = "\r\n" if b"\r\n" in rules.read_bytes() else "\n"  # as the rest of the file, on every system
    if KEEP_OUT in text or len(f"{text} {KEEP_OUT}".split()) > DEFAULTS["limits"][rules.name]:
        return False
    try:
        with rules.open("a", encoding="utf-8", newline=end) as file:
            file.write(f"\n{KEEP_OUT}\n" if text.endswith("\n") else f"\n\n{KEEP_OUT}\n")
    except OSError:
        return False
    return True


def add_git_hook(root: Path, name: str, command: str, script: str, line: str) -> None:
    path = find_in_git_folder(root, f"hooks/{name}")
    now = path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""
    is_older = now in HOOKS_FROM_BEFORE  # with "\r\n" too, because reading turns that into "\n"
    if now and not is_older:
        if f"$python {HOME}/home_keeper.py {command}" in now:
            print(f"The {name} check is already in {path}")
            return
        if f"home_keeper.py {command}" in now:
            print(f"The {name} check is already in {path}, in an older form that needs python3.")
            print("To let it find another Python, put this line in place of the one that has home_keeper.py in it:")
        else:
            print(f"This repo already has a {name} hook, so I left it alone.")
            print(f"Add this line near the top of {path}, above any line that starts with exec:")
        print(f"  {line}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(script.encode())  # as it is: sh stops at a "\r"
    path.chmod(0o755)
    print(f"{'Renewed' if is_older else 'Added'} the {name} check: {path}")


def copy_into(home: Path) -> None:
    """
    All of it is there under another name before it takes its place, the modules first and what starts them last. So a
    copy that stops halfway leaves the one that was there, and no module stays that a newer version doesn't have.
    """
    for left in home.glob(f"{HALFWAY}*"):  # by one that was stopped. A newer one may be at work now
        if time.time() - left.stat().st_mtime > DAY:
            shutil.rmtree(left, ignore_errors=True)
    place = Path(tempfile.mkdtemp(prefix=HALFWAY, dir=home))
    starter, modules = home / STARTER.name, home / MODULES.name
    new_starter, new, old = place / STARTER.name, place / "new", place / "old"
    try:
        (place / ".gitignore").write_text("*\n", encoding="utf-8")
        for module in MODULES.rglob("*.py"):
            copy = new / module.relative_to(MODULES)
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(module, copy)
        shutil.copyfile(STARTER, new_starter)
        if starter.exists():
            shutil.copymode(starter, new_starter)
        try:
            if modules.exists():
                insist(lambda: modules.rename(old))
            insist(lambda: new.rename(modules))
            insist(lambda: new_starter.replace(starter))
        except BaseException:  # also when the person stops it
            if not new.exists():
                modules.rename(new)
            if old.exists():
                old.rename(modules)
            raise
    finally:
        shutil.rmtree(place, ignore_errors=True)


def is_left_out_by_git(root: Path, path: str) -> bool:
    try:
        git(root, "check-ignore", "--quiet", "--", path)
    except SetupError:
        return False
    return True


def put_copy(root: Path) -> None:
    home = root / HOME
    home.mkdir(exist_ok=True)
    starter, modules = f"{HOME}/{STARTER.name}", f"{HOME}/{MODULES.name}"
    link = next((root / path for path in (starter, modules) if (root / path).is_symlink()), None)
    if link:
        print(f"Left {link} as it is: a link to {os.readlink(link)}. Nothing was copied. Settings: {root / CONFIG}")
        return
    is_itself = (root / starter).resolve() == STARTER
    if not is_itself:
        copy_into(home)
    print(f"Copied into {home}. Settings: {root / CONFIG}")
    if is_itself:
        return
    print(f"Commit both, because one doesn't work without the other: {starter} and the folder {modules}")
    if is_left_out_by_git(root, f"{modules}/__init__.py") and not is_left_out_by_git(root, starter):
        print(f"Git ignores that folder here. Add it with: git add --force {modules}")


def install(folder: str) -> int:
    root = find_root(folder)
    put_copy(root)
    if not (root / CONFIG).exists():
        (root / CONFIG).write_bytes(f"{json.dumps(DEFAULTS, indent=2)}\n".encode())
        ask_agents_to_keep_private_things_out(root)

    add_git_hook(root, "pre-commit", "check --staged", PRE_COMMIT, ADD_TO_HOOK)
    add_git_hook(root, "commit-msg", "check --message", COMMIT_MSG, ADD_TO_MESSAGE_HOOK)
    if is_review_on(load_config(root)):
        add_git_hook(root, "pre-push", "check --push", PRE_PUSH, ADD_TO_PUSH_HOOK)
    print("For what else can run by itself, see 'Switch a part on yourself' in home-keeper's README.")
    hooks = f"{OWN_COMMAND} hooks"
    print(f"Once its switch is on, {hooks} claude --write adds its hooks. For Codex: {hooks} codex --write")
    if not load_config(root)["setup"]["done"]:
        print(f"Agents: this was the first part of home-setup. Fill in {CONFIG} and add the hooks before you reply.")
    return 0


def talk_in_utf_8() -> None:
    """
    The tools send UTF-8, some with a byte order mark, and read it too. Python on Windows would take another encoding.
    """
    if isinstance(sys.stdin, io.TextIOWrapper):
        sys.stdin.reconfigure(encoding="utf-8-sig", errors="replace")
    for output in (sys.stdout, sys.stderr):
        if isinstance(output, io.TextIOWrapper):
            output.reconfigure(
                encoding="utf-8", errors="backslashreplace"
            )  # a file name can hold bytes that are not text


def run_check(root: Path, args: argparse.Namespace, environment: Mapping[str, str]) -> int:
    if args.push:
        return look_at_push_by_hand(root, environment)
    edited = environment.get("GIT_EDITOR") != ":"  # git says so when it opened no editor
    held = check_message(root, args.message, edited) if args.message else check(root, args.staged)
    if held and (args.message or args.staged):
        record_held(root, "commit", *find_own_tool(environment))
    elif args.staged:
        say_at_commit(root, environment)
    return held


def run_fine(root: Path, words: list[str], environment: Mapping[str, str]) -> int:
    yes = read_yes(write_yes(words, ""))
    yes = yes and split_files(root, yes)
    if not yes or yes.project:
        raise SetupError(f"fine needs numbers, or {FINDING} and numbers, or {FILE} and a path")
    return say_fine(root, yes, environment)


def run_undo(root: Path, args: argparse.Namespace) -> int:
    if args.to and len(args.number) != 1:
        raise SetupError("--to goes with one number")
    return undo(root, args.number, args.to)


def main(argv: list[str] | None = None) -> int:
    talk_in_utf_8()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    moment = commands.add_parser("check").add_mutually_exclusive_group()
    moment.add_argument("--staged", action="store_true")
    moment.add_argument("--message", type=Path)
    moment.add_argument("--push", action="store_true")
    commands.add_parser("list")
    skills = commands.add_parser("skills").add_subparsers(dest="do")
    skipped = skills.add_parser("skip", help="leave alone what home-keeper said about a skill (never for an agent)")
    skipped.add_argument("number", type=int, nargs="+")
    commands.add_parser("hook").add_argument("--wake", action="store_true")
    fitted = commands.add_parser("hooks")
    fitted.add_argument("tool", nargs="?", choices=TOOLS, help="whose hooks. Without it, those of the agent at work")
    fitted.add_argument("--write", action="store_true", help="write them. Without this, it only shows them")
    commands.add_parser("read")
    fine = commands.add_parser("fine")
    fine.add_argument(
        "number",
        nargs="+",
        help=f"a line of the list of names, or after the word {FINDING} a finding, or after the word {FILE} its path",
    )
    for name in ("remove", "copy"):
        commands.add_parser(name).add_argument("file", nargs="+")
    back = commands.add_parser("undo")
    back.add_argument("number", nargs="*", type=int, help="which to bring back. Without one, they are listed")
    back.add_argument("--to", metavar="PATH", help="where to put it, when something else is in its place now")
    commands.add_parser("use-model").add_argument("number", type=int)
    commands.add_parser("cost").add_argument("--days", type=read_days, default=DAYS_OF_COST)
    commands.add_parser("review").add_argument("do", nargs="?", choices=("done", "status"))
    commands.add_parser("install").add_argument("repo")
    handoffs = commands.add_parser("handoff").add_subparsers(dest="do", required=True)
    handoffs.add_parser("save", help="keep the text on standard input for the next session")
    handoffs.add_parser("list", help="every handoff here, newest first")
    handoffs.add_parser("take", help="print one, which a new session then uses up").add_argument("session")
    handoffs.add_parser("point", help="where this session gets shortened, and when the reminder comes")
    handoffs.add_parser("hooks", help="whether its hooks are there, and which others seem to be about a handoff")
    for name, does in (("keep", "keep"), ("let-go", "delete")):
        asked = handoffs.add_parser(name, help=f"{does} one that home-keeper asked about (never for an agent)")
        asked.add_argument("number", type=int, nargs="+")
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            return run_check(find_root("."), args, os.environ)
        if args.command == "list":
            return list_notes(find_root("."))
        if args.command == "skills":
            root = find_root(".")
            return skip_in_terminal(root, args.number, os.environ) if args.do else show_skills(root, os.environ)
        if args.command == "fine":
            return run_fine(find_root("."), args.number, os.environ)
        if args.command == "use-model":
            return use_model_in_terminal(find_root("."), args.number, os.environ)
        if args.command in ("remove", "copy"):
            return clean_up(find_root("."), args.file, removes=args.command == "remove")
        if args.command == "undo":
            return run_undo(find_root("."), args)
        if args.command == "hook":
            return hook(args.wake)
        if args.command == "hooks":
            return run_hooks(find_root("."), args.tool, args.write, os.environ)
        if args.command == "read":
            return read_for_a_commit()
        if args.command == "cost":
            return show_cost(find_root("."), args.days, os.environ)
        if args.command == "review":
            return run_review(find_root("."), args.do, os.environ)
        if args.command == "handoff":
            return run_handoff(find_root("."), args)
        return install(args.repo)
    except SetupError as problem:
        print(f"home-keeper: {problem}", file=sys.stderr)
        return 2
