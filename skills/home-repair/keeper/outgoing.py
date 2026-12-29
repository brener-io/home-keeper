"""
What a commit, a push or a command sends out.
"""

from __future__ import annotations

import json
import os
import posixpath
import re
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Callable
from contextlib import suppress
from fnmatch import fnmatchcase
from functools import cache, partial
from pathlib import Path
from typing import Any

from keeper.agent import find_own_tool, is_run_by_an_agent, name_session
from keeper.cost import record_held, record_run
from keeper.errors import SetupError
from keeper.event import Verdict, find_project, find_swept_project, is_powershell, name_tool
from keeper.files import find_shared_folder, is_no_text, open_work_folder, read_as_git_does, read_stamp
from keeper.findings import (
    KEEP_A_FILE,
    Fresh,
    Reading,
    Waiting,
    describe_point,
    keep_for_next_message,
    read_point,
    say_are_new,
)
from keeper.git import (
    Change,
    Notes,
    find_changed_files,
    find_main_folder,
    find_root,
    git,
    has_a_commit,
    read_blobs,
    read_changes,
)
from keeper.kinds import can_be_added_to, is_swept
from keeper.marks import find_added_lines, mark_lines
from keeper.model import MODELS
from keeper.names import PrivateName, explain_names, find_new_names, hide, list_names, read_private
from keeper.open_work import explain_open_work
from keeper.paths import is_note, straighten
from keeper.private import (
    Held,
    New,
    ask_before_sending,
    explain_held,
    find_held,
    find_unread,
    is_fine_in_a_file,
    leave_out_double,
    mark_as_told,
)
from keeper.settings import DEFAULTS, STARTER, WORK, is_hold_on, is_on, is_sweep_on, load_config
from keeper.shell import LINE_GOES_ON, MAY_SEND, RUNS_POWERSHELL, Shell, flatten_powershell
from keeper.sweep import read_in_turn
from keeper.wording import count_as, count_words, name_files, shorten_line
from keeper.written import read_project
from keeper.yes import find_fine_files

ONLY_FILES = (
    "The person said yes to the same text in a file. That counts for the project's files only, so ask them again."
)


TWO_STEPS = (
    "  Agents: what this command sends can't be known before it runs. What works: save the clean text in a file with"
    " one command, and send that file with the next."
)


def look_before_sending(event: dict[str, Any]) -> Verdict:
    """
    Hold a command that sends a private name, or what a second model finds private. Say so when a part of the text can't
    be checked, and let it run.
    """
    command = event.get("tool_input", {}).get("command") or ""
    root = find_project(event) if MAY_SEND.search(command.replace(LINE_GOES_ON, "")) else None
    if not root:
        return Verdict()
    problem = ""
    config = DEFAULTS
    try:
        config = load_config(root)
        names = read_private(root) if is_on(config, "names") else None
    except SetupError as reason:
        names = []
        problem = f"home-keeper: this text wasn't checked for private names: {reason}. home-setup puts that right."
    has_sweep = is_hold_on(root, config)
    if names is None and not has_sweep:
        return Verdict()
    looked_for = "private things" if names is None else "private names"
    names = names or []
    shell = Shell(command, event.get("cwd") or ".", os.environ, is_powershell(event))
    try:
        shell.read()
    except RecursionError:
        shell.missing.append("a command with this many others inside each other")
    has_powershell = shell.is_powershell or bool(RUNS_POWERSHELL.search(command))
    if has_powershell and shell.may_send_more(command):
        shell.missing.append("a command that PowerShell puts together")
    if not (shell.sent or shell.missing):
        return Verdict()
    unread = hide(", ".join(dict.fromkeys(shell.missing)), names)
    told = problem or (f"home-keeper: this wasn't checked for {looked_for}: {unread}." if unread else "")
    around = {**shell.given, **shell.around} if shell.sends_from_outside else {}
    now = {**around, **shell.sent}
    added = find_new_names(names, now)
    if has_powershell and not added:  # it can be put together in more ways than are followed
        around = {"the whole command": flatten_powershell(command)}
        added = find_new_names(names, around)
    if added:
        found_in = {place.path for places in added.values() for place in places}
        if found_in & shell.sent.keys():
            reason = explain_names("this wasn't sent, because it has private names in it", names, added)
        else:
            reason = list_names(
                "this wasn't sent, because the command also names what has a private name in it", names, added
            )
        return turn_back(root, event, [reason, TWO_STEPS if found_in & around.keys() else "", told])
    if has_sweep and shell.sent:
        held, failed = read_what_is_sent(root, config, event, shell.sent)
        if held:
            title = "this wasn't sent, because a second model found something in it that may be private"
            before = f"  {ONLY_FILES}" if is_fine_in_a_file(root, held) else ""
            why = hide(explain_held(title, held, find_main_folder(root).name), names)
            return turn_back(root, event, [why, before, told])
        if failed:
            unchecked = f"home-keeper: this wasn't checked for private things: {hide(failed, names)}."
            told = " ".join(filter(None, (told, unchecked)))
    return Verdict(said=told)


def turn_back(root: Path, event: dict[str, Any], reasons: list[str]) -> Verdict:
    record_held(root, "text", name_tool(event), str(event.get("session_id") or ""))
    return Verdict(held="\n".join(filter(None, reasons)))


COMMITS = re.compile(r"\bgit\b[^\n;&|]*\bcommit\b")
IN_A_SANDBOX = "CODEX_SANDBOX_NETWORK_DISABLED"  # Codex tells its commands so


def find_commit_texts(root: Path, config: dict[str, Any], changes: list[Change]) -> Notes:
    """
    What a model reads of it: what is new for every parent, so that a merge brings nothing in.
    """
    first, *others = (find_added_text(root, change, config) for change in changes)
    for other in others:
        for path in first:
            lines = other.get(path, "").splitlines()
            first[path] = "\n".join(line for line in first[path].splitlines() if line in lines)
    return {path: text for path, text in first.items() if text.strip()}


def find_added_text(root: Path, change: Change, config: dict[str, Any]) -> Notes:
    """
    New files in full, and what was added to notes and settings. An edit to code that exists isn't in it, nor a line
    that only moves.
    """
    moved: Counter[str] = Counter()
    for path, text in change.before.items():
        moved += Counter(mark_lines(root, text)) - Counter(mark_lines(root, change.now.get(path, "")))
    del moved[mark_lines(root, "\n")[0]]
    fine = find_fine_files(root, config, change.now)
    added = {
        path: find_added_lines(root, moved + Counter(mark_lines(root, change.before.get(path, ""))), text)
        for path, text in change.now.items()
        if is_swept(path, config) and (path not in change.before or can_be_added_to(path) or not fine.get(path, True))
    }
    return {path: text for path, text in added.items() if text.strip()}


def find_everything_new(changes: list[Change]) -> New:
    """
    Every line that is new for every parent, in any file: a known finding waits in code and in ignored files too. The
    other lines are left empty, so that each one keeps its number.
    """
    first, *others = map(find_new_lines, changes)
    for number, other in enumerate(others):
        for path, text in first.texts.items():
            lines = zip(text.split("\n"), other.texts.get(path, "").split("\n"))
            first.texts[path] = "\n".join(line if line == same else "" for line, same in lines)
        first.gone.update({f"{number} {path}": text for path, text in other.gone.items()})
    return first


def find_new_lines(change: Change) -> New:
    """
    The same for one parent. A line that went from one file and is in another only moved.
    """
    before = {path: Counter(text.splitlines()) for path, text in change.before.items()}
    gone = {path: lines - Counter(change.now.get(path, "").splitlines()) for path, lines in before.items()}
    moved: Counter[str] = Counter()
    for lines in gone.values():
        moved.update(lines)
    new: Notes = {}
    for path, text in change.now.items():
        old, seen = before.get(path, Counter()), Counter[str]()
        lines = text.splitlines()
        for at, line in enumerate(lines):
            seen[line] += 1
            if seen[line] <= old[line] + moved[line]:
                lines[at] = ""
        new[path] = "\n".join(lines)
    return New(new, {path: "\n".join(lines) for path, lines in gone.items()})


def hold_private(root: Path, config: dict[str, Any], hidden: list[PrivateName]) -> bool:
    """
    Have a model read what is new in the commit, unless it was read already. Returns whether the commit waits for the
    person.
    """
    if not is_hold_on(root, config):
        return False
    began = time.monotonic()
    changes = read_changes(root)
    texts, find_new = find_commit_texts(root, config, changes), cache(partial(find_everything_new, changes))
    own_tool, session = find_own_tool(os.environ)
    tool = own_tool or read_last_tool(root)
    held, reading = find_private(root, config, tool, "commit", texts, find_new, session, can_ask=not hidden)
    if reading.points:
        points = "\n".join(f"  - {describe_point(point)}" for point in reading.points)
        if any(point.kind == "task-list" for point in reading.points):
            points += f"\n  {explain_open_work(root, config)}"
        print(hide(f"home-keeper: a second model points at this. The commit doesn't wait for it:\n{points}", hidden))
        print(f"  {KEEP_A_FILE}")
    if reading.failed:
        print(hide(f"home-keeper: this commit wasn't checked for private things: {reading.failed}.", hidden))
    if held:
        title = "this commit waits, because a second model found something in it that may be private"
        print(hide(explain_held(title, held, find_main_folder(root).name), hidden))
    keep_wait(root, "commit", tool, began, reading, held)
    return bool(held)


def find_private(
    root: Path,
    config: dict[str, Any],
    tool: str,
    step: str,
    texts: Notes,
    find_new: Callable[[], New],
    session: str,
    can_ask: bool = True,
) -> tuple[list[Held], Reading]:
    """
    What is known to be in everything that is new. Only when that is nothing, a model reads what is new to it of the
    texts.
    """
    held, reading = find_held(root, find_new), Reading([], "")
    is_asked = can_ask and is_sweep_on(config) and config["sweep"]["at_commit"]
    unread = {} if held or not is_asked else find_unread(root, texts, everywhere=True)
    if unread:
        reading = read_in_time(root, config, tool, step, unread, session)
        held = find_held(root, find_new)
    held = leave_out_double(root, held, is_sent=step == "send")
    mark_as_told(root, held)
    return held, reading


def read_what_is_sent(root: Path, config: dict[str, Any], event: dict[str, Any], sent: Notes) -> tuple[list[Held], str]:
    """
    What may be private in it, and why it wasn't read.
    """
    began, tool = time.monotonic(), name_tool(event)
    try:
        ask_before_sending(root, sent, name_session(event))
        held, reading = find_private(root, config, tool, "send", sent, partial(New, sent, {}), name_session(event))
        keep_wait(root, "send", tool, began, reading, held)
    except (SetupError, OSError) as problem:
        return [], shorten_line(str(problem))
    return held, reading.failed


def read_ahead(event: dict[str, Any]) -> None:
    """
    Codex's sandbox keeps its commands, and so the Git hook of its commits, away from the network. This hook is outside
    of it, and has the model read what a command is about to commit.
    """
    command = str(event.get("tool_input", {}).get("command") or "")
    if name_tool(event) != "codex" or not COMMITS.search(command.replace(LINE_GOES_ON, "")):
        return
    with suppress(SetupError, OSError):  # the Git hook then says that nobody read it
        found = find_swept_project(event)
        if not found or not found[1]["sweep"]["at_commit"]:
            return
        root, config = found
        began = time.monotonic()
        note = open_work_folder(root) / "ahead"
        note.unlink(missing_ok=True)
        texts = {
            **find_commit_texts(root, config, read_changes(root)),
            **find_texts_named_in(root, config, command, event.get("cwd") or ".", is_powershell(event)),
        }
        unread = find_unread(root, texts, everywhere=True)
        reading = (
            read_in_time(root, config, "codex", "commit", unread, name_session(event)) if unread else Reading([], "")
        )
        note.write_text(reading.failed, encoding="utf-8")
        keep_wait(root, "before a commit", "codex", began, reading, [])


def find_written_texts(root: Path, command: str, folder: str, is_powershell: bool) -> Notes:
    """
    What the files of the project will hold that a command writes with the shell itself. What a script of its own
    writes can't be known.
    """
    shell = Shell(command, os.path.realpath(folder), os.environ, is_powershell)
    with suppress(RecursionError):
        shell.read()
    inside = f"{straighten(os.path.realpath(root))}/"
    return {
        place[len(inside) :]: "\n".join([*(text for _, text in saved.files), saved.written])
        for place, saved in shell.saved.items()
        if place.startswith(inside)
    }


def find_texts_named_in(root: Path, config: dict[str, Any], command: str, folder: str, is_powershell: bool) -> Notes:
    """
    What is new in the changed files that a command names, or in all of them when it adds everything. Agents often
    write a file in the command that commits it, so what it is about to write counts too.
    """
    written = find_written_texts(root, command, folder, is_powershell)
    without_folders = re.sub(r"\bcd\s+[^\s;&|]+", "", command)  # it goes there, and adds nothing yet
    without_folders = without_folders.replace("\\", "/") if is_powershell else without_folders
    words = {posixpath.normpath(word) for word in re.split(r"[\s;&|()'\"]+", without_folders) if word}
    changed = find_changed_files(root)
    old = read_blobs(root, [*{**changed, **written}], "HEAD:") if has_a_commit(root) else {}
    changed.update({path: " M" if path in old else "??" for path in written})
    all_known = any(re.fullmatch(r"-[a-zA-Z]*[au][a-zA-Z]*|--update", word) for word in words)
    named = [
        path
        for path, state in changed.items()
        if words & {".", "-A", "--all", ":"}
        or (all_known and state != "??")
        or any(is_named_by(word, path) for word in words)
    ]
    now = {
        path: read_as_git_does(root / path)
        for path in changed
        if read_stamp(root / path) and is_swept(path, config) and not is_no_text(root / path)
    }
    change = Change(before=old, now={**now, **written}, hunks={}, came=set(), origins={})
    added = find_added_text(root, change, config)
    return {path: added[path] for path in named if path in added}


def is_named_by(word: str, path: str) -> bool:
    """
    Seen from the root folder or from one below it. A word that isn't about files hardly ever fits one.
    """
    return path.startswith(f"{word}/") or fnmatchcase(path, word) or path.endswith(f"/{word}")


def find_reason_in_sandbox(root: Path) -> str:
    note = root / WORK / "ahead"
    try:
        reason = note.read_text(encoding="utf-8")
        note.unlink()
    except (OSError, ValueError):
        return "no hook read it before the command, and Codex's sandbox lets the commit reach no model"
    return reason or "some of it wasn't there yet when the hook read it, right before the command"


def keep_wait(root: Path, step: str, tool: str, began: float, reading: Reading, held: list[Held]) -> None:
    waited = round(time.monotonic() - began, 1)
    record_run(root, step, tool, waited=waited, held=len(held), unread=reading.failed)


def read_in_time(root: Path, config: dict[str, Any], tool: str, step: str, texts: Notes, session: str) -> Reading:
    """
    A program of its own asks the model, and goes on when nobody waits for it any more. The person at a commit by hand
    gets what it found. For an agent it is kept for the next message.
    """
    limits = config["sweep"]
    if IN_A_SANDBOX in os.environ:
        return Reading([], find_reason_in_sandbox(root))
    if tool not in MODELS and not limits["model"]:
        return Reading([], "no agent worked here before, so it isn't known which model to ask")
    left = limits["words"]
    asked: Notes = {}
    for path in sorted(texts, key=lambda path: (not is_note(path), count_words(texts[path]))):
        if count_words(texts[path]) <= left:
            left -= count_words(texts[path])
            asked[path] = texts[path]
    over = f"more than {say_are_new(limits['words'])}, so nobody read {name_files(texts.keys() - asked.keys())}"
    if not asked:
        return Reading([], over)
    # Without what Git tells its hooks. Some of it is about this commit only, which may be over before the reader is.
    about_this_commit = git(root, "rev-parse", "--local-env-vars").decode().split()
    reader = subprocess.Popen(
        [sys.executable, str(STARTER), "read"],
        cwd=root,
        env={name: value for name, value in os.environ.items() if name not in about_this_commit},
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    by_hand = not is_run_by_an_agent(os.environ)
    given = {"texts": asked, "tool": tool, "step": step, "session": session, "by_hand": by_hand}
    try:
        said, _ = reader.communicate(json.dumps(given).encode(), timeout=limits["commit_seconds"])
        points, failed = json.loads(said)
    except subprocess.TimeoutExpired:
        if reader.stdout:
            reader.stdout.close()  # so that the reader knows that nobody waits
        late = (
            f"the model needs more than {count_as(limits['commit_seconds'], 'second')}, and goes on in the background"
        )
        return Reading([], late)
    except ValueError:
        return Reading([], "the reading broke off")
    return Reading([read_point(point) for point in points], failed or (over if len(asked) < len(texts) else ""))


def read_last_tool(root: Path) -> str:
    try:
        return (find_shared_folder(root) / "tool").read_text(encoding="utf-8")
    except (OSError, ValueError):
        return ""


def read_for_a_commit() -> int:
    """
    The program that asks the model. Who started it may have stopped waiting by the time it is done.
    """
    given = json.load(sys.stdin)
    texts, by_hand, session = given["texts"], given["by_hand"], given["session"]
    root = find_root(".")
    config = load_config(root)
    old = read_blobs(root, list(texts), "HEAD:") if has_a_commit(root) else {}
    fresh = Fresh(texts, [], read_project(root, config, texts, old), {}, session)
    points, failed = read_in_turn(root, config, given["tool"], given["step"], fresh)
    if not by_hand:
        keep_for_next_message(root / WORK, Waiting(points, []), session)
    try:
        print(json.dumps([points if by_hand else [], failed]), flush=True)
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())  # or Python tries again when it ends
        notes = [f"No model read what is new in {name_files(texts)}: {failed}."] if failed else []
        keep_for_next_message(root / WORK, Waiting(points if by_hand else [], notes), session)
    return 0
