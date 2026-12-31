"""
Reads what an agent wrote, at the end of a reply.
"""

from __future__ import annotations

import json
import posixpath
import sys
import time
from collections.abc import Callable, Iterable
from contextlib import suppress
from functools import partial
from pathlib import Path
from typing import Any

from keeper.agent import find_session_file, name_session
from keeper.errors import SetupError
from keeper.event import find_swept_project, name_tool
from keeper.files import (
    find_shared_folder,
    insist,
    open_work_folder,
    read_stamp,
    remove_old_files,
    take_turn,
    write_whole,
)
from keeper.git import Notes
from keeper.model_use.ask import MODELS, Finding, NoAnswer, ask_model, describe_new_files
from keeper.model_use.cost import record_run
from keeper.model_use.yes import NoYes, check_yes
from keeper.note_files.cleanup import remove_old_copies
from keeper.note_files.open_work import (
    explain_open_work,
    find_agreed_lists,
    find_ideas,
    find_tracker,
    is_from_a_skill_set,
)
from keeper.note_files.rules import find_problems, notes_on_disk
from keeper.privacy.clues import find_line_with
from keeper.privacy.findings import (
    KEEP_A_FILE,
    MOST_FINDINGS,
    PRIVATE,
    Fresh,
    Point,
    Reading,
    Waiting,
    describe_point,
    find_point,
    keep_for_next_message,
    read_waiting,
    say_are_new,
)
from keeper.privacy.names import hide_in_a_hook
from keeper.privacy.outside import OUTSIDE, explain_outside, find_outside
from keeper.privacy.undecided import find_unread, keep_what_was_read, take_untold
from keeper.privacy.whose import find_own, find_whose, keep_sign, renew_sign
from keeper.privacy.written import Session, find_fresh, look_at, read_session, take_ignored
from keeper.privacy.yes import find_fine_files
from keeper.settings import OWN_COMMAND, WORK, is_on, read_choice
from keeper.wording import name_files, shorten_line

WAKE = 2  # how a hook of Claude Code with "asyncRewake" ends, to give the agent what it says at once


def read_cut_off(running: Path) -> list[str]:
    """
    A sweep empties this list when it is done, so what is left was never read.
    """
    text = running.read_text(encoding="utf-8", errors="replace")
    return [f"A sweep was stopped before it finished, so this wasn't read: {text}."] if text else []


def sweep(event: dict[str, Any], can_wake: bool) -> int:
    """
    After a reply: have a model read what is new, and keep what it says for the person's next message. What may be
    private can't wait for that, so where the hook can wake the agent, it is told now.
    """
    try:
        found = find_swept_project(event)
    except SetupError:  # the settings are wrong, and the next message finds that out by itself
        return 0
    if not found:
        return 0
    root, config = found
    renew_sign(root, event)
    if config["sweep"]["after_reply"]:
        sweep_reply(root, config, event)
    if not can_wake:
        return 0
    with take_turn(open_work_folder(root) / "running", wait=True):  # a commit may have left one at work
        private = take_untold(root, find_whose(root, event), waking=True)
    if private:
        record_run(root, "woken agent", name_tool(event), session=name_session(event), caused="turn")
        print(private, file=sys.stderr)
    return WAKE if private else 0


def sweep_reply(root: Path, config: dict[str, Any], event: dict[str, Any]) -> None:
    folder, name = open_work_folder(root), name_session(event)
    try:
        session = read_session(root, event)
        now = look_at(root, config)
        ignored = take_ignored(root, find_session_file(folder, event, "wrote"))
        # Claude Code tells about agents that go on in the background. What they write belongs to the next sweep.
        later = Session(now, bool(event.get("background_tasks")), session.told if session else [])
        write_whole(find_session_file(folder, event, "json"), later)
        if not session:
            return  # nothing to compare with
        fresh = find_fresh(root, session.before, now, ignored, config)._replace(session=name)
        if fresh.texts or fresh.unread:
            reading = read_in_turn(root, config, name_tool(event), "sweep", fresh)
            notes = [f"No model read what is new in {name_files(fresh.texts)}: {reading.failed}."]
            keep_for_next_message(folder, Waiting(reading.points, notes if reading.failed else []), name)
    except (SetupError, OSError) as reason:  # such as a file that is closed. One that is gone was passed over
        said = f"What the last reply wrote wasn't read: {shorten_line(str(reason))}."
        keep_for_next_message(folder, Waiting([], [said]), name)


def read_in_turn(root: Path, config: dict[str, Any], tool: str, step: str, fresh: Fresh) -> Reading:
    folder = open_work_folder(root)
    with take_turn(folder / "running", wait=True) as running:
        assert running
        keep_for_next_message(folder, Waiting([], read_cut_off(running)))
        # Another sweep may have read it while this one waited.
        fresh = fresh._replace(texts=find_unread(root, fresh.texts, everywhere=step != "sweep"))
        running.write_text(name_files(fresh.texts), encoding="utf-8")
        reading = read_fresh(root, config, tool, step, fresh)
        running.write_text("", encoding="utf-8")
    return reading


def read_fresh(root: Path, config: dict[str, Any], tool: str, step: str, fresh: Fresh) -> Reading:
    points: list[Point] = []
    failed, tokens = "", None
    if fresh.texts:
        began = time.monotonic()
        agreed = list(dict.fromkeys([*config["root_allow"], *config["working_files"]]))
        findings: list[Finding] = []
        is_asked = True
        chosen = read_choice(config["sweep"]["model"])
        tool, model = chosen or (tool, MODELS[tool])
        try:
            if chosen:
                check_yes(root, chosen)
            asked = describe_new_files(fresh.texts, fresh.project, agreed)
            findings, tokens = ask_model(tool, asked, config["sweep"]["seconds"], chosen.model if chosen else "")
            named = [name_the_file(finding, fresh.texts) for finding in findings]
            findings = drop_known(root, config, fresh, named, is_on_disk=step == "sweep")
            if step == "send":  # what is sent is no file here, so only what may be private counts
                findings = [one for one in findings if one.kind in PRIVATE]
            keep_what_was_read(root, fresh, named, findings, is_sent=step == "send")
            points = [
                find_point(root, one, [*fresh.project, *fresh.texts]) for one in findings if one.kind not in PRIVATE
            ]
        except NoYes as reason:
            is_asked = False
            if reason.is_news:
                failed = str(reason)
            elif step != "sweep":  # each one that goes through unread says so
                failed = f"{chosen} hasn't had a yes from the person on this computer"
        except NoAnswer as reason:
            failed, tokens = shorten_line(str(reason)), reason.tokens
        if is_asked:  # or it cost nothing
            record_run(
                root,
                step if step == "sweep" else f"read for a {step}",
                tool,
                model=model,
                seconds=round(time.monotonic() - began, 1),
                files=len(fresh.texts),
                findings=len(findings),
                tokens=tokens._asdict() if tokens else None,
                failed=failed,
            )
    if fresh.unread:
        limit = config["sweep"]["words"]
        note = f"More than {say_are_new(limit)}, so this wasn't read: {name_files(fresh.unread)}."
        keep_for_next_message(root / WORK, Waiting([], [note]), fresh.session)
    return Reading(points, failed)


def name_the_file(finding: Finding, texts: Notes) -> Finding:
    """
    A model that gives a text another name means the one with its words in it, or the only one that it read.
    """
    path = finding.file if finding.file in texts else posixpath.normpath(finding.file)
    if path not in texts:
        path = next((one for one in texts if len(texts) == 1 or find_line_with(texts[one], finding.words)), path)
    return finding._replace(file=path)


def drop_known(
    root: Path, config: dict[str, Any], fresh: Fresh, findings: list[Finding], is_on_disk: bool
) -> list[Finding]:
    """
    Leave out what needs no model to settle: what the project agreed on, and what the rules have said already.
    """
    for_open_work = find_agreed_lists(config) + ([] if find_tracker(root) else [find_ideas(root, config)])
    ruled = is_on(config, "on_save") or is_on(config, "on_commit")
    problems = find_problems(notes_on_disk(root), config) if ruled else {}
    fine = find_fine_files(root, config, {finding.file for finding in findings})
    kept: list[Finding] = []
    for finding in findings:
        path = finding.file
        settled = (
            path not in fresh.texts
            # It went while the model was reading. A commit can hold it all the same, and only the private counts there.
            or (not read_stamp(root / path) and (is_on_disk or finding.kind not in PRIVATE))
            or (finding.kind == "task-list" and path in for_open_work)
            or (finding.kind not in PRIVATE and is_from_a_skill_set(root, path))
            or (finding.kind == "wrong-place" and ("root", path) in problems)
            or (finding.kind == "private" and path in fresh.ignored)  # where a password belongs, while it stays there
            or (finding.kind not in PRIVATE and fine.get(path))
        )
        if not settled:
            kept.append(finding)
    return kept


def pass_findings_on(event: dict[str, Any], said: str, reminder: str) -> int:
    """
    With the person's message: give the agent what waited for it, and see what the project looks like before the reply.
    What the person said about a private name goes with it, and so does a reminder for them.
    """
    try:
        found = find_swept_project(event)
        if not found:
            print_message([], [], said, reminder)
            return 0
        root, config = found
        folder = open_work_folder(root)
        (find_shared_folder(root) / "tool").write_text(name_tool(event), encoding="utf-8")  # for a commit by hand
        keep_sign(root, event)
        whose = find_whose(root, event)
        private = take_untold(root, whose)
        with take_turn(folder / "handing-over", wait=True), take_turn(folder / "running", wait=False) as running:
            files = find_own(root, whose)
            waiting = read_waiting(files)
            notes = waiting.notes + (read_cut_off(running) if running else [])
            session = read_session(root, event)
            told = session.told if session else []
            told_here = {file for file, kind in told if kind != OUTSIDE}  # what is outside is never opened
            fine = find_fine_files(root, config, {*(point.file for point in waiting.points), *told_here})
            told = [one for one in told if not fine.get(one[0])]  # so that a file that changes a lot is told again
            points = [
                point
                for point in waiting.points
                if (root / point.file).is_file()
                and point.kind not in PRIVATE
                and not fine.get(point.file)
                and [point.file, point.kind] not in told
            ]
            now, later = points[:MOST_FINDINGS], points[MOST_FINDINGS:]
            # A message can come while the agent is at work, or after a reply was broken off. What it wrote is still
            # unread.
            before = session.before if session and session.replying else look_at(root, config)
            open_work = any(point.kind == "task-list" for point in now)
            outside = [place for place in find_outside(root, whose) if [place, OUTSIDE] not in told][:MOST_FINDINGS]
            print_message(
                now,
                [hide_in_a_hook(root, note) for note in notes],
                said,
                reminder,
                private,
                explain_open_work(root, config) if open_work else "",
                explain_outside(root, outside) if outside else "",
                [file for file, still in fine.items() if not still],
                partial(hide_in_a_hook, root),
            )
            # Nothing that waited goes before it is said, so a step that fails loses nothing.
            told = [*told, *([point.file, point.kind] for point in now), *([place, OUTSIDE] for place in outside)]
            with suppress(OSError):  # the answer is given, and a tool reads only one
                write_whole(find_session_file(folder, event, "json"), Session(before, True, told))
                keep_for_next_message(folder, Waiting(later, []), whose.session)
                for file in files:
                    insist(file.unlink)
                if running:
                    running.write_text("", encoding="utf-8")
                for kept in {folder, find_shared_folder(root)}:
                    remove_old_files(kept / "sessions")
                remove_old_copies(root)
    except (SetupError, OSError) as reason:
        print_message([], [f"The sweep can't run: {shorten_line(str(reason))}."], said, reminder)
    return 0


def print_message(
    findings: list[Point],
    notes: list[str],
    said: str,
    reminder: str,
    private: str = "",
    open_work: str = "",
    outside: str = "",
    changed: Iterable[str] = (),
    clean: Callable[[str], str] = str,
) -> None:
    """
    The changed files are those that the person called fine before. What is told about a file is cleaned first.
    """
    parts = list(filter(None, (said, private)))
    if findings:
        over = " The person called this file fine, and a lot of it has changed since, so ask them again."
        points = [f"- {clean(describe_point(one))}.{over if one.file in changed else ''}" for one in findings]
        parts.append(
            "home-keeper: a second model read what was written before this message and points at the following:\n"
            + "\n".join(points)
            + "\nThe person can't see this. End your reply with one line for each point, with the file and what may be"
            " wrong with it. Do that whatever they asked for, also when that is a short answer. The model can be wrong,"
            " so look at the file first. If you don't agree, or the person wanted it that way, say so in that line."
            "\nWhat is clearly right about a file you made in this conversation is yours to put right, unless the"
            " person wanted it there. The line then says what you did, after a look that it really worked."
            " Any other file is for the person to decide: ask them, and change nothing before their answer."
            f"\n{KEEP_A_FILE} What you clean up has to be able to come back: {OWN_COMMAND} remove FILE"
            " keeps a copy and deletes the file in one go. Only before you cut a part of a file, use copy FILE."
            + (f"\n{open_work}" if open_work else "")
        )
    if outside:
        parts.append(outside)
    if notes:
        parts.append(f"home-keeper: {' '.join(notes)} Work goes on. Tell the person in one line.")
    answer: dict[str, Any] = {}
    if parts:
        output = {"hookEventName": "UserPromptSubmit", "additionalContext": "\n\n".join(parts)}
        answer["hookSpecificOutput"] = output
    shown = [said, f"home-keeper: {' '.join(notes)}" if notes else "", reminder]
    if any(shown):
        answer["systemMessage"] = "\n".join(filter(None, shown))
    if answer:
        print(json.dumps(answer), flush=True)
