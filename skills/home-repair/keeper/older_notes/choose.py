"""
Decides which notes from before a kept try-out can come back, and which ones the person has to choose about.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import NamedTuple

from keeper.errors import SetupError
from keeper.git import A_LINK, Notes, git
from keeper.note_files.commit_files import CommitFiles
from keeper.note_files.rules import find_links, notes_on_disk, without_ignored
from keeper.older_notes.during import Change, find_changes_during
from keeper.older_notes.names import find_lines_that_name
from keeper.older_notes.places import (
    CLOSED,
    NOTHING,
    Found,
    has_this_name,
    holds_only,
    is_file_in_the_way,
    is_other_spelling,
    is_same,
    is_same_but_for_own_line,
    look_at,
    stands_in_its_place,
)
from keeper.older_notes.record import Record, read_record
from keeper.settings import DEFAULTS
from keeper.wording import name_files, put_in_one_line

ABSENT = Found(NOTHING)


class OldNote(NamedTuple):
    path: str  # where it was at the starting point. Empty for one that the clean-up made
    now: str  # where the clean-up left it. Empty for one that it took away
    content: bytes = b""  # what it was, as it belongs on this disk
    mode: str = ""  # Git's word for the kind of file
    there: Found = ABSENT  # what is in its old place, unless that is what the clean-up left
    here: Found = ABSENT  # what is in its new place, when that is another one
    is_in_its_own_way: bool = False  # the new place has to be empty before the old one can be filled
    only_here: tuple[str, ...] = ()  # what would be lost for good, because the last commit doesn't have it
    during: tuple[Change, ...] = ()  # what the project itself did with it while the try-out went on


class OldNotes(NamedTuple):
    commit: str = ""
    back: list[OldNote] = []
    changed: list[OldNote] = []  # the person chooses for each one
    stays: list[str] = []
    broken: list[str] = []  # links to a note that goes
    named: list[str] = []  # lines in other files that name such a note
    why_not: str = ""  # none of them can come back
    unknown: str = ""  # why nobody can tell all that changed during the try-out


def find_old_notes(root: Path, chosen: list[str]) -> OldNotes | None:
    """
    None without a kept try-out. What is chosen are paths of notes that changed since, for which the person wants the
    old one.
    """
    try:
        record = read_record(root)
        if not record:
            return None
        judge = Judge(root, record)
        judge.judge_all()
        now = without_ignored(notes_on_disk(root), DEFAULTS)  # the examples in a skill are no links
    except SetupError as problem:
        return OldNotes(why_not=put_in_one_line(str(problem)))
    except OSError as problem:  # in a note that nobody can read there may be a link to one that goes
        name = Path(os.path.relpath(problem.filename or root, root)).as_posix()
        return OldNotes(why_not=f"{name} can't be read: {problem.strerror}")
    back = [*judge.back, *choose(judge, chosen)]
    changed = [one for one in judge.changed if one not in back]
    back, linked, broken = follow_links(now, judge.start.notes, back)
    named = find_lines_that_name(root, name_what_goes(back), now)
    return OldNotes(
        record.commit, back, changed, [*judge.stays.values(), *linked], broken, named, unknown=judge.during.unknown
    )


class Judge:
    """
    Compares each note with the starting point, with how the clean-up left it, and with what the project did meanwhile.
    """

    def __init__(self, root: Path, record: Record) -> None:
        self.root = root
        self.left = record.left
        self.start = CommitFiles(root, record.commit)
        self.last = CommitFiles(root, "HEAD").ids
        self.during = find_changes_during(root, self.start)
        ids = self.start.ids
        self.gone = [path for path, blob in self.left.items() if not blob and path in ids]
        self.instead = self.find_instead()
        # One that moved over another note counts as two that changed, because both have to come back.
        taken = {*ids, *self.instead.values()}
        self.moved = {first: now for now, first in record.moved.items() if first in ids and now not in taken}
        self.back: list[OldNote] = []
        self.changed: list[OldNote] = []
        self.stays: dict[str, str] = {}  # what is said about each one, by its path
        self.done: set[str] = set()  # what is back already

    def find_instead(self) -> dict[str, str]:
        """
        What the clean-up left in the place of a note that it took away, where the disk can't have both. The two are
        judged as one, so that neither goes without the other.
        """
        new = [path for path, blob in self.left.items() if blob and path not in self.start.ids]
        found: dict[str, str] = {}
        for path in self.gone:
            free = (other for other in new if other not in found.values())
            other = next((other for other in free if stands_in_its_place(self.root, path, other)), "")
            if other:
                found[path] = other
        return found

    def judge_all(self) -> None:
        for path in sorted({*self.left, *self.moved} - {*self.moved.values(), *self.instead.values()}):
            now = self.moved.get(path) or self.instead.get(path) or (path if self.left.get(path) else "")
            if path in self.start.ids:
                self.judge(*self.settle(path, now))
            elif now:
                self.judge_new(now)

    def settle(self, path: str, now: str) -> tuple[OldNote, str]:
        """
        The note with what is in its places, and Git's id of it as the clean-up left it.
        """
        left, is_in_its_own_way = self.left.get(now, ""), False
        if now and is_other_spelling(self.root, path, now):
            is_in_its_own_way = Path(path).name != Path(now).name and not has_this_name(self.root, path)
            now = now if is_in_its_own_way else path
        elif now != path:
            is_in_its_own_way = is_file_in_the_way(self.root, path, now) or holds_only(self.root, path, now)
        there = ABSENT if is_in_its_own_way else look_at(self.root, path)
        here = look_at(self.root, now) if now not in ("", path) else ABSENT
        return OldNote(path, now, there=there, here=here, is_in_its_own_way=is_in_its_own_way), left

    def judge(self, note: OldNote, left: str) -> None:
        path, now, there, here = note.path, note.now, note.there, note.here
        closed = next((found.why for found in (there, here) if found.kind == CLOSED), "")
        if closed:
            self.stays[path] = f"{path} can't come back: {closed}"
            return
        is_back = is_same(self.root, path, there, self.start.ids[path])
        is_apart = now not in ("", path)
        is_left = self.is_as_left(now, here, left) if is_apart else self.is_as_left(path, there, left)
        if is_back and not (is_apart and is_left):
            self.done |= {path, now}
            return
        has_room = not is_apart or is_back or note.is_in_its_own_way or self.is_free(path, there)
        try:
            note = note._replace(content=self.read_old(path), mode=self.start.modes[path])
        except SetupError as problem:
            self.stays[path] = f"{path} can't come back: {put_in_one_line(str(problem))}"
            return
        during = self.during.find(path, now)
        if is_left and has_room and not during:
            self.back.append(note)
        else:
            self.changed.append(note._replace(only_here=self.find_only_here(note), during=during))

    def judge_new(self, now: str) -> None:
        """
        One that the clean-up made, so it wasn't there at the starting point.
        """
        here = look_at(self.root, now)
        if self.is_as_left(now, here, self.left[now]) and self.during.find(now):
            self.stays[now] = f"{now}, which the clean-up made: the project got one there too during the try-out"
        elif self.is_as_left(now, here, self.left[now]):
            kept_out = self.find_kept_out(now)
            if kept_out:
                self.stays[now] = f"{now}, which the clean-up made: it is in the place of {kept_out}"
            else:
                self.back.append(OldNote("", now, here=here))
        elif here.kind != NOTHING:
            self.stays[now] = f"{now}, which the clean-up made: {here.why or 'it changed since'}"

    def find_kept_out(self, now: str) -> str:
        """
        An old note that can't come back while this one is there, and that isn't judged together with it: a file and a
        folder of one name.
        """
        return next((path for path in self.gone if now.startswith(f"{path}/") or path.startswith(f"{now}/")), "")

    def is_as_left(self, path: str, found: Found, left: str) -> bool:
        return is_same_but_for_own_line(self.root, path, found, left) if left else found.kind == NOTHING

    def is_free(self, path: str, there: Found) -> bool:
        """
        Nothing is in the old place of a note that moved, or only what the clean-up left there, such as a link.
        """
        return self.is_as_left(path, there, self.left.get(self.instead.get(path, path), ""))

    def read_old(self, path: str) -> bytes:
        if self.start.modes[path] == A_LINK:
            return self.start.read_content(path)
        return git(self.root, "cat-file", "--filters", f"{self.start.commit}:{path}")

    def find_only_here(self, note: OldNote) -> tuple[str, ...]:
        places = ((note.path, note.there), (note.now, note.here))
        return tuple(path for path, found in places if found.kind != NOTHING and not self.is_committed(path, found))

    def is_committed(self, path: str, found: Found) -> bool:
        """
        Also under another name that this disk takes for the same. Git and the disk don't always agree on that name.
        """
        names = [path, *(name for name in self.last if is_other_spelling(self.root, path, name))]
        return any(is_same_but_for_own_line(self.root, path, found, self.last.get(name, "")) for name in names)


def choose(judge: Judge, chosen: list[str]) -> list[OldNote]:
    found = []
    for path in dict.fromkeys(chosen):
        if not path:  # which is also where a note that went is now
            raise SetupError("an empty name is no old note. Nothing was changed.")
        if path in judge.done or any(path in (one.path, one.now) for one in judge.back):
            continue
        note = next((one for one in judge.changed if path in (one.path, one.now)), None)
        if not note:
            why = judge.stays.get(path, "")
            raise SetupError(f"{path} is no old note that can come back{why and f': {why}'}. Nothing was changed.")
        if note.only_here:
            raise SetupError(
                f"{name_files(note.only_here)} would be lost, because the last commit doesn't have it as it is now."
                " Commit it first, or put it somewhere else. Nothing was changed."
            )
        found.append(note)
    return found


def name_what_goes(back: list[OldNote]) -> set[str]:
    return {one.now for one in back if one.now not in ("", one.path)}


def follow_links(now: Notes, old: Notes, back: list[OldNote]) -> tuple[list[OldNote], list[str], list[str]]:
    """
    A note that the clean-up made stays while another one that stays links to it, because then it is still in use.
    """
    linked: list[str] = []
    while True:
        going = name_what_goes(back)
        left = {path: text for path, text in now.items() if path not in going}
        links = find_links({**left, **{one.path: old.get(one.path, "") for one in back if one.path}})
        used = [one for one in back if not one.path and links.get(one.now)]
        if not used:
            lines = [
                f"{note} links to {path}, which goes" for path in sorted(going) for note in sorted(links.get(path, ()))
            ]
            return back, linked, lines
        back = [one for one in back if one not in used]
        linked += [f"{one.now}, which the clean-up made: {min(links[one.now])} links to it" for one in used]
