"""
What may be private, until the person decides.
"""

from __future__ import annotations

import os
import time
from collections import defaultdict
from collections.abc import Callable, Sequence
from contextlib import suppress
from functools import cache, partial
from pathlib import Path
from typing import NamedTuple

from keeper.errors import SetupError
from keeper.files import (
    DAY,
    KEPT_DAYS,
    find_shared_folder,
    is_no_text,
    read_as_git_does,
    read_stamp,
    remove_old_files,
    take_turn,
    write_whole,
)
from keeper.git import (
    Notes,
    find_changed_files,
    find_main_folder,
    find_worktrees,
    has_a_commit,
    name_folder,
    read_blobs,
)
from keeper.marks import mark_lines, read_marked, read_secret
from keeper.model_use.ask import Finding
from keeper.privacy.clues import (
    ENOUGH,
    Clue,
    find_clues,
    find_line_with,
    find_lines_about,
    find_spots,
    find_stretch,
    mark_word,
)
from keeper.privacy.findings import MOST_FINDINGS, PRIVATE, Fresh, Point, describe_point
from keeper.privacy.names import hide_in_a_hook
from keeper.privacy.whose import QUIET, Whose, is_for
from keeper.privacy.yes import FINDING, explain_yes
from keeper.records import make_record

SENT_TEXTS = "issues, pull requests and comments"


class Private(NamedTuple):
    """
    A finding that only the person can settle. It holds no words of the text, only fingerprints of its lines.
    """

    number: int
    kind: str
    file: str  # where it was, or what was about to be sent
    folder: str  # its worktree, seen from the main folder
    marks: list[str]  # of the lines that it is about. A text with all of them still has it. None in an ignored file
    text: list[str]  # of all that the model read there, which counts as read while the finding stands
    is_sent: bool = False  # it is no file
    told: bool = False
    fine: bool = False  # the person said so
    session: str = ""  # that had it read, or empty when nobody can tell
    woken: str = ""  # the session that was woken with it, and when
    at: float = 0.0
    clues: Sequence[Clue] = []  # to know it by after a small change


ANY_PRIVATE = Private(0, "", "", "", [], [])


def read_privates(root: Path) -> list[Private]:
    found = []
    for file in (find_shared_folder(root) / "private").glob("*.json"):
        try:
            one = make_record(ANY_PRIVATE, read_marked(root, file, dict))
            one = one._replace(clues=[Clue(*clue) for clue in one.clues])
        except (OSError, ValueError, TypeError):  # damaged, so its text counts as unread again
            continue
        if one.kind in PRIVATE:
            found.append(one)
    return sorted(found)


def write_private(shared: Path, one: Private) -> None:
    write_whole(shared / "private" / f"{one.number}.json", one._asdict())


def keep_what_was_read(root: Path, fresh: Fresh, said: list[Finding], kept: list[Finding], is_sent: bool) -> None:
    """
    So that nothing waits for the same text twice. A text with something private counts as read only while that stands:
    when it is taken out, the rest is read again, because a model often names one of several.

    What is in a file that Git ignores may be there, so nobody hears of it before a commit has it too. A few words of
    it are enough for that, and no line is kept.
    """
    shared, texts = find_shared_folder(root), fresh.texts
    doubtful = {finding.file for finding in said if finding.kind in PRIVATE}
    read = {path: mark_lines(root, text) for path, text in texts.items() if path not in doubtful}
    if read:
        write_whole(shared / "read" / f"{time.time_ns()}.json", read)
    quiet = [one for one in said if one.kind == "private" and one.file in fresh.ignored and one.file in texts]
    with take_turn(shared / "private.lock", wait=True):
        for finding in [*(one for one in kept if one.kind in PRIVATE), *quiet]:
            known = read_privates(root)
            text = texts[finding.file]
            marks = [] if finding in quiet else find_marks(root, text, finding.words)
            clues = find_clues(root, text, finding.words)
            same = next((one for one in known if (one.marks == marks if marks else one.clues == clues)), None)
            if same and marks:
                write_private(shared, same._replace(text=[*dict.fromkeys([*same.text, *mark_lines(root, text)])]))
            elif not same and (marks or clues):
                number = max((one.number for one in known), default=0) + 1
                new = Private(number, finding.kind, finding.file, name_folder(root), marks, [], is_sent, clues=clues)
                read_now = mark_lines(root, text) if marks else []
                write_private(shared, new._replace(text=read_now, told=not marks, session=fresh.session))
        with suppress(SetupError, OSError):  # better one that is kept too long than one that is lost
            remove_old_findings(root)
    remove_old_files(shared / "read")


def remove_old_findings(root: Path) -> None:
    """
    One whose text is still there stays, with or without an answer. It is looked at again after as many days.
    """
    folder = find_shared_folder(root) / "private"
    old = [file for file in folder.iterdir() if file.stat().st_mtime < time.time() - KEPT_DAYS * DAY]
    if not old:
        return
    names = {file.name for file in old}
    # Without their answers, because one that is settled is looked for too
    known = [one._replace(fine=False) for one in read_privates(root) if f"{one.number}.json" in names]
    there = {f"{one.private.number}.json" for one in find_among(root, known, New(find_uncommitted(root, known), {}))}
    for file in old:
        if file.name in there:
            os.utime(file)
        else:
            file.unlink()


def find_uncommitted(root: Path, known: list[Private]) -> Notes:
    """
    The files that these findings were in, and every file with something that a commit can still take in, in all
    worktrees.
    """
    files = {find_main_folder(root) / one.folder / one.file for one in known}
    for folder in filter(Path.is_dir, find_worktrees(root)):
        files.update(folder / path for path in find_changed_files(folder))
    return {str(file): read_as_git_does(file) for file in sorted(files) if read_stamp(file) and not is_no_text(file)}


def find_marks(root: Path, text: str, words: str) -> list[str]:
    """
    Of the line with these words, or of every line when the model didn't copy them well enough to find it.
    """
    lines = text.splitlines()
    line = find_line_with(text, words) or "\n".join(lines[at] for at in find_lines_about(text, words))
    return mark_lines(root, line or "\n".join(line for line in dict.fromkeys(lines) if line.strip()))


def find_unread(root: Path, texts: Notes, everywhere: bool) -> Notes:
    """
    Leave out the lines that a model has read: in the same file, or everywhere, where only the private counts.
    """
    shared = find_shared_folder(root)
    read: dict[str, set[str]] = defaultdict(set)
    for file in (shared / "read").glob("*.json"):
        with suppress(OSError, ValueError, AttributeError, TypeError):  # damaged, so it is read again
            for path, marks in read_marked(root, file, dict).items():
                read["" if everywhere else path].update(marks)
    privates = read_privates(root)
    unread: Notes = {}
    for path, text in texts.items():
        now = set(mark_lines(root, text))
        known = set(read["" if everywhere else path])
        for one in privates:
            if (everywhere or one.file == path) and now.issuperset(one.marks):
                known.update(one.text)
        left = "\n".join(line for line, mark in zip(text.splitlines(), mark_lines(root, text)) if mark not in known)
        if left.strip():
            unread[path] = left if now & known else text
    return unread


class Held(NamedTuple):
    """
    A finding, and where it is now.
    """

    private: Private
    point: Point
    marks: Sequence[str] = ()  # of the lines that it is in now, when they changed


class New(NamedTuple):
    """
    Everything that is about to be committed or sent, and the lines that went to make room for it.
    """

    texts: Notes
    gone: Notes


def find_held(root: Path, find_new: Callable[[], New]) -> list[Held]:
    """
    The findings without an answer that are in these texts, also when their file has another name by now, or their
    words changed a little.
    """
    known = read_privates(root)
    return [] if all(one.fine for one in known) else find_among(root, known, find_new())


def find_among(root: Path, known: list[Private], new: New) -> list[Held]:
    waiting = [one for one in known if not one.fine]
    marked = {path: mark_lines(root, text) for path, text in new.texts.items()}
    held = []
    for one in waiting:
        for path in sorted(marked, key=lambda path: path != one.file):
            if one.marks and set(one.marks) <= set(marked[path]):
                held.append(Held(one, find_private_point(one, path, marked[path])))
                break
    exact = {one.private.number for one in held}
    settled = {mark for one in known if one.fine or one.number in exact for mark in one.marks}
    left = {
        path: "\n".join("" if mark in settled else line for line, mark in zip(text.splitlines(), marked[path]))
        for path, text in new.texts.items()
    }
    return held + find_changed(root, [one for one in waiting if one.number not in exact], New(left, new.gone))


def find_changed(root: Path, waiting: list[Private], new: New) -> list[Held]:
    """
    The findings whose words are there after a small change. What an old line said already is not new.
    """
    wanted = {word for one in waiting for clue in one.clues for word in (*clue.named, *clue.around)}
    if not wanted:
        return []
    mark = cache(partial(mark_word, read_secret(root)))  # most words come back
    spots = {path: find_spots(text, mark, wanted) for path, text in new.texts.items()}
    find_gone = cache(lambda: [find_spots(text, mark, wanted) for text in new.gone.values()])  # hardly ever needed
    held = []
    for one in waiting:
        for path in sorted(spots, key=lambda path: path != one.file):
            # A file that Git ignores often has an example without the password beside it, which is nearly the same
            share = ENOUGH if one.marks else 1
            lines = next(filter(None, (find_stretch(clue, spots[path], share) for clue in one.clues)), [])
            if lines and not any(find_stretch(clue, old) for clue in one.clues for old in find_gone()):
                there = new.texts[path].splitlines()
                marks = mark_lines(root, "\n".join(there[at] for at in lines))
                held.append(Held(one, Point(path, one.kind, lines[0] + 1, ""), marks))
                break
    return held


def find_private_point(one: Private, path: str, marks: list[str]) -> Point:
    return Point(path, one.kind, marks.index(one.marks[0]) + 1 if len(one.marks) == 1 else 0, "")


def mark_as_told(root: Path, held: list[Held]) -> None:
    """
    From then on, the finding is about the lines as they are now. So a yes is for what the person was shown.
    """
    shared = find_shared_folder(root)
    with suppress(OSError), take_turn(shared / "private.lock", wait=True):  # Codex's sandbox can refuse it
        now = {one.number: one for one in read_privates(root)}
        for one in held:
            if one.private.number in now:
                known = now[one.private.number]._replace(told=True, woken="")
                if one.marks:
                    known = known._replace(marks=[*one.marks], text=[*dict.fromkeys([*known.text, *one.marks])])
                write_private(shared, known)


def was_missed(shared: Path, whose: Whose, one: Private) -> bool:
    """
    A session that was closed just then was woken with it, but never went on.
    """
    if not one.woken or one.woken in whose.open:
        return False
    try:
        return (shared / "sessions" / f"{one.woken}.seen").stat().st_mtime < one.at
    except OSError:
        return True


def take_untold(root: Path, whose: Whose, waking: bool = False) -> str:
    """
    What this session has to hear about something private that was written in this worktree, or in one that is gone.
    Another session's own comes here too when that one doesn't go on soon. Each is told once, because the commit waits
    for it anyway.
    """
    shared, here = find_shared_folder(root), name_folder(root)
    told: list[Held] = []
    lines: list[str] = []
    with take_turn(shared / "private.lock", wait=True):
        for one in read_privates(root):
            is_here = one.folder == here or not (find_main_folder(root) / one.folder).is_dir()
            is_told = one.told and not was_missed(shared, whose, one)
            if is_told or not is_here or len(told) == MOST_FINDINGS:
                continue
            waited = time.time() - (shared / "private" / f"{one.number}.json").stat().st_mtime
            if waited < QUIET and not is_for(whose, root / one.file, one.session):
                continue
            if one.is_sent:
                told.append(Held(one, Point(one.file, one.kind, 0, "")))
                lines.append(f"{list_held(told[-1:])}. It was sent already.")
            else:
                on_disk = mark_lines(root, read_as_git_does(root / one.file) if read_stamp(root / one.file) else "")
                last = read_blobs(root, [one.file], "HEAD:") if has_a_commit(root) else {}
                committed = mark_lines(root, last.get(one.file, ""))
                is_in = set(one.marks) <= set(committed)
                if not is_in and not set(one.marks) <= set(on_disk):
                    continue  # it is gone, and it is told when it comes back
                told.append(Held(one, find_private_point(one, one.file, committed if is_in else on_disk)))
                lines.append(f"{list_held(told[-1:])}." + (" It is in a commit already." if is_in else ""))
            woken = whose.session if waking else ""
            write_private(shared, one._replace(told=True, woken=woken, at=time.time()))
    if not told:
        return ""
    numbers = [one.private.number for one in told]
    return (
        "home-keeper: a second model found something that may be private. This can't wait:\n"
        + hide_in_a_hook(root, "\n".join(lines))
        + "\n  The person can't see this. Look at it, and ask them now which of the two they want, without the private"
        " words: you take it out, or it is fine. The model can be wrong, and you may say so. Only the person can settle"
        f" it, so change nothing before their answer. {explain_yes(numbers, find_main_folder(root).name, FINDING)}\n"
        "  A commit with it waits until then. What is in a commit already isn't stopped, so push nothing with it before"
        " the person has answered."
    )


def make_findings_fine(root: Path, numbers: list[int]) -> str:
    """
    Returns what to tell the person.
    """
    shared = find_shared_folder(root)
    with take_turn(shared / "private.lock", wait=True):
        known = {one.number: one for one in read_privates(root)}
        unknown = [str(number) for number in numbers if number not in known]
        if unknown:
            raise SetupError(f"there is no finding {', '.join(unknown)} here")
        for number in numbers:
            one = known[number]
            # What may be sent may be in a file too, so the same text there is settled with it
            for other in known.values():
                if other.number == number or (one.is_sent and one.marks and other.marks == one.marks):
                    write_private(shared, other._replace(told=True, fine=True))
    return "\n".join(
        f"Fine in {find_main_folder(root).name} from now on: {hide_in_a_hook(root, which)}. It counts for {what}."
        for is_sent, what in (
            (False, f"the project's files. The person is asked again before that text goes into {SENT_TEXTS}"),
            (True, f"the project's files, and for {SENT_TEXTS} with that text"),
        )
        if (
            which := ", ".join(
                name_finding(known[one]) for one in dict.fromkeys(numbers) if known[one].is_sent == is_sent
            )
        )
    )


def name_finding(one: Private) -> str:
    return f"{FINDING} {one.number}, in {one.file}"


def list_held(held: list[Held]) -> str:
    return "\n".join(f"  - {FINDING} {one.private.number}: {describe_point(one.point)}" for one in held)


def explain_held(title: str, held: list[Held], project: str) -> str:
    """
    Where each one is, and what to do about it.
    """
    numbers = [one.private.number for one in held]
    return (
        f"home-keeper: {title}\n{list_held(held)}\n"
        f"  Take it out, or let the person say that it is fine. {explain_yes(numbers, project, FINDING)}\n"
        "  Agents: look at it, ask the person which of the two they want, without the private words, tell them what to"
        " type, and end your reply there. The model can be wrong, and you may say so. Only the person can settle it."
    )


def leave_out_double(root: Path, held: list[Held], is_sent: bool) -> list[Held]:
    """
    The same text can be a finding in a file and one in what was sent, each with its own answer. Only one of them is
    about what waits now.
    """
    own = [one.marks for one in read_privates(root) if one.is_sent == is_sent and one.marks]
    return [one for one in held if one.private.is_sent == is_sent or one.private.marks not in own]


def ask_before_sending(root: Path, sent: Notes, session: str) -> None:
    """
    A yes about a file isn't one for what others can read on a Git server. So the same text gets a finding of its own
    there, and so does a line without an answer that changed a little on its way.
    """
    shared = find_shared_folder(root)
    with take_turn(shared / "private.lock", wait=True):
        known = read_privates(root)
        asked = [one.marks for one in known if one.is_sent]
        number = max((one.number for one in known), default=0)
        in_files = [one._replace(fine=False, clues=[]) if one.fine else one for one in known if not one.is_sent]
        for one, point, now in find_among(root, in_files, New(sent, {})):
            marks = [*now] or one.marks
            if one.marks and marks not in asked:
                number += 1
                text = [*dict.fromkeys([*one.text, *marks])]
                new = Private(number, one.kind, point.file, name_folder(root), marks, text, True, told=True)
                write_private(shared, new._replace(session=session))
                asked.append(marks)


def is_fine_in_a_file(root: Path, held: list[Held]) -> bool:
    marks = [one.private.marks for one in held]
    return any(one.fine and one.marks in marks for one in read_privates(root))
