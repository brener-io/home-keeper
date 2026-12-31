"""
What an agent wrote since the last look.
"""

from __future__ import annotations

import json
import os
import re
import time
from collections import Counter
from collections.abc import Iterable
from contextlib import suppress
from pathlib import Path
from typing import Any, NamedTuple, Optional

from keeper.agent import find_session_file
from keeper.errors import SetupError
from keeper.event import find_swept_project
from keeper.files import (
    GONE,
    MOST_REMEMBERED,
    find_place,
    find_shared_folder,
    insist,
    is_no_text,
    open_work_folder,
    read_as_git_does,
    read_if_there,
    read_stamp,
)
from keeper.git import Notes, git, has_a_commit, read_blobs, split_names
from keeper.kinds import can_be_added_to, is_swept
from keeper.marks import find_added_lines, mark_lines, read_marked
from keeper.note_files.rules import notes_on_disk
from keeper.paths import is_note
from keeper.privacy.findings import Fresh
from keeper.privacy.whose import renew_sign
from keeper.privacy.yes import find_fine_files
from keeper.wording import count_words

LETTERS_A_WORD = 40  # at most. A file with more for each word the sweep may read is too long to open.
IN_A_PATCH = re.compile(r"^\*\*\* (Add File|Update File|Move to): (.+)$")  # Codex writes files with patches

Stamps = dict[str, list[int]]  # path -> size and time of its last change
Ignored = dict[str, Optional[list[str]]]  # path -> fingerprints of the lines the agent put there, None for a new file


class Moment(NamedTuple):
    """
    What a project looked like, to see later what is new.
    """

    commit: str  # "" before the first one
    seconds: int
    files: Stamps  # those that differ from the commit, or aren't in it
    lines: dict[str, list[str]]  # a fingerprint of each of their lines, for the files that aren't too long


class Session(NamedTuple):
    """
    What is known about one conversation between a person and an agent.
    """

    before: Moment
    replying: bool  # the agent hasn't finished what it was asked
    told: list[list[str]]  # file and kind of each finding that the agent has had


def read_session(root: Path, event: dict[str, Any]) -> Session | None:
    try:
        kept = read_marked(root, find_session_file(open_work_folder(root), event, "json"), list)
        return Session(Moment(*kept[0]), *kept[1:])
    except (OSError, ValueError, TypeError, LookupError):  # none yet, damaged, or from an older home-keeper
        return None


def look_at(root: Path, config: dict[str, Any]) -> Moment:
    commit = git(root, "rev-parse", "HEAD").decode().strip() if has_a_commit(root) else ""
    # Without the lock that git status takes to save time, because the agent may be using git right now.
    status = ("--no-optional-locks", "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all")
    paths = [entry[3:] for entry in split_names(git(root, *status))]
    seconds = int(time.time())
    files = {path: stamp for path in paths if (stamp := read_stamp(root / path))}
    lines: dict[str, list[str]] = {}
    left = MOST_REMEMBERED
    # Notes and settings go first, because only of those a later edit is read.
    for path in sorted(files, key=lambda path: (not can_be_added_to(path), files[path][0])):
        size = files[path][0]
        if is_swept(path, config) and size <= min(left, config["sweep"]["words"] * LETTERS_A_WORD):
            text = read_if_there(root / path)
            if text is None:
                del files[path]  # so that it is new when it comes back
                continue
            left -= size
            lines[path] = mark_lines(root, text)
    return Moment(commit, seconds, files, lines)


def keep_what_was_written(event: dict[str, Any]) -> None:
    """
    Git doesn't tell about a file it ignores, so the sweep has to hear of it here.
    """
    if event.get("tool_name") not in ("Write", "Edit", "apply_patch"):
        return
    with suppress(SetupError):  # the part that reports on a saved note says what is wrong
        found = find_swept_project(event)
        if not found:
            return
        root, config = found
        folder = event.get("cwd") or ""
        places = [find_place(os.path.join(folder, path)) for path in name_written(root, event)]
        with find_session_file(find_shared_folder(root), event, "files").open("a", encoding="utf-8") as file:
            file.writelines(json.dumps(str(place)) + "\n" for place in places)
        renew_sign(root, event)
        # A file outside the project is never opened.
        if config["sweep"]["after_reply"] and any(root.resolve() in place.parents for place in places):
            written = {os.path.join(folder, path): lines for path, lines in find_written(root, event).items()}
            wrote = find_session_file(open_work_folder(root), event, "wrote")
            with wrote.open("a", encoding="utf-8") as file:
                file.writelines(json.dumps(one) + "\n" for one in written.items())


def name_written(root: Path, event: dict[str, Any]) -> list[str]:
    given = event.get("tool_input", {})
    if event.get("tool_name") == "apply_patch":
        return list(read_patch(root, given.get("command") or ""))
    return [given["file_path"]] if given.get("file_path") else []


def find_written(root: Path, event: dict[str, Any]) -> Ignored:
    """
    What the agent's own tool wrote just now. The person's lines around it aren't the agent's.
    """
    given = event.get("tool_input", {})
    if event.get("tool_name") == "apply_patch":
        return read_patch(root, given.get("command") or "")
    path, answer = given.get("file_path"), event.get("tool_response")
    if not path or not Path(path).is_file() or is_no_text(Path(path)):
        return {}
    now = read_as_git_does(Path(path))
    before = answer.get("originalFile") if isinstance(answer, dict) else None
    if event.get("tool_name") == "Edit" and before is None:
        new, old = given.get("new_string") or "", given.get("old_string") or ""
        before = now.replace(new, old, 1) if new else now
    return {path: None if before is None else mark_lines(root, find_added_lines(root, mark_lines(root, before), now))}


def read_patch(root: Path, patch: str) -> Ignored:
    written: Ignored = {}
    path = ""
    added: list[str] = []
    gone: list[str] = []
    for line in [*patch.splitlines(), "*** End of File: "]:
        named = IN_A_PATCH.match(line)
        if named and named[1] == "Move to":
            path = named[2]
        elif line.startswith("*** ") and line != "*** End of File":
            if path and added:
                written[path] = mark_lines(
                    root, find_added_lines(root, mark_lines(root, "\n".join(gone)), "\n".join(added))
                )
            path, added, gone = "", [], []
            if named and named[1] == "Add File":
                written[named[2]] = None
            elif named:
                path = named[2]
        elif line.startswith("+"):
            added.append(line[1:])
        elif line.startswith("-"):
            gone.append(line[1:])
    return written


def take_ignored(root: Path, wrote: Path) -> Ignored:
    """
    The files in this project that Git ignores and the agent wrote with its own tool since the last reply.
    """
    if not wrote.exists():
        return {}
    kept = wrote.read_text(encoding="utf-8", errors="replace").splitlines()
    insist(wrote.unlink)
    written: Ignored = {}
    for name, lines in map(read_written, kept):
        file = find_place(name)
        if root.resolve() not in file.parents:
            continue
        path = file.relative_to(root.resolve()).as_posix()
        earlier = written.get(path, [])
        written[path] = None if earlier is None or lines is None else [*earlier, *lines]
    if not written:
        return {}
    listing = ("ls-files", "-z", "--others", "--ignored", "--exclude-standard", "--")
    return {path: written[path] for path in split_names(git(root, "--literal-pathspecs", *listing, *written))}


def read_written(line: str) -> tuple[str, list[str] | None]:
    try:
        name, lines = json.loads(line)
    except (ValueError, TypeError):
        name, lines = None, None
    if not isinstance(name, str) or not (lines is None or isinstance(lines, list)):
        raise SetupError("the list of files that Git ignores was damaged")
    return name, lines


def find_committed(root: Path, before: Moment) -> set[str]:
    """
    What was committed since then. Older commits that came in from elsewhere were written by somebody else.
    """
    if not has_a_commit(root):
        return set()
    span = f"{before.commit}..HEAD" if before.commit else "HEAD"
    log = git(root, "log", "-z", "--format=", "--name-only", f"--since={before.seconds}", span)
    return {path.strip("\n") for path in split_names(log)} - {""}


def find_moved_lines(root: Path, before: Moment, config: dict[str, Any]) -> Counter[str]:
    """
    Lines that were there at the person's message and are gone from their file. Elsewhere, they were only moved.
    """
    moved: Counter[str] = Counter()
    for path, lines in before.lines.items():
        now = (read_if_there(root / path) or "") if read_stamp(root / path) else ""
        moved += Counter(lines) - Counter(mark_lines(root, now))
    if before.commit:
        command = ("--no-optional-locks", "diff", "-z", "--name-only", "--no-renames", "--diff-filter=D", before.commit)
        gone = [
            path for path in split_names(git(root, *command)) if path not in before.lines and is_swept(path, config)
        ]
        for text in read_blobs(root, gone, f"{before.commit}:").values():
            moved.update(mark_lines(root, text))
    del moved[mark_lines(root, "\n")[0]]
    return moved


def holds_text(path: Path) -> bool:
    """
    Not a picture, for example, and not gone either.
    """
    with suppress(*GONE):
        return not is_no_text(path)
    return False


def find_fresh(root: Path, before: Moment, now: Moment, ignored: Ignored, config: dict[str, Any]) -> Fresh:
    """
    New files in full, and what was added to notes and settings since the person's message.
    """
    changed = {
        path: stamp
        for path in {*now.files, *find_committed(root, before), *ignored}
        if (stamp := read_stamp(root / path)) and stamp != before.files.get(path) and is_swept(path, config)
    }
    old = read_blobs(root, list(changed), f"{before.commit}:") if before.commit else {}
    was_there = {*old, *before.files, *(path for path, lines in ignored.items() if lines is not None)}
    moved = find_moved_lines(root, before, config)
    fine = find_fine_files(root, config, changed)
    most = config["sweep"]["words"]
    texts: Notes = {}
    unread: list[str] = []
    for path in sorted(changed, key=lambda path: (not is_note(path), changed[path], path)):
        size, changed_at = changed[path]
        if not holds_text(root / path) or (path in was_there and not can_be_added_to(path) and fine.get(path, True)):
            continue
        if path not in was_there and changed_at < before.seconds * 10**9:
            continue  # it came from elsewhere, older than the message
        if path not in was_there and size > most * LETTERS_A_WORD:
            unread.append(path)
            continue
        text = read_if_there(root / path)
        if text is None:
            continue
        if path in before.files:
            # What the person wrote before their message looks like any other text. Without a record nothing is read.
            text = find_added_lines(root, moved + Counter(before.lines[path]), text) if path in before.lines else ""
        elif ignored.get(path) is not None:
            others = Counter(mark_lines(root, text)) - Counter(ignored[path])
            text = find_added_lines(root, moved + others, text)
        elif moved or path in old:
            text = find_added_lines(root, moved + Counter(mark_lines(root, old.get(path, ""))), text)
        if not text.strip():
            continue
        words = count_words(text)
        if words > most:
            unread.append(path)
            continue
        most -= words
        texts[path] = text
    return Fresh(texts, unread, read_project(root, config, texts, old, was_there), ignored)


def read_project(
    root: Path, config: dict[str, Any], texts: Notes, old: Notes, was_there: Iterable[str] | None = None
) -> Notes:
    """
    What the project held before the new text, or that text would look like a copy of itself.
    """
    listed = split_names(git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard"))
    notes = notes_on_disk(root)
    project = {
        path: old.get(path, notes.get(path, "")) for path in listed if path not in texts and is_swept(path, config)
    }
    project.update({path: old.get(path, "") for path in texts if path in (old if was_there is None else was_there)})
    return project
