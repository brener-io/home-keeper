"""
Decides which notes from before a kept try-out can come back, and which ones the person has to choose about.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path
from typing import NamedTuple

from keeper.errors import SetupError
from keeper.git import A_LINK, Notes, git, read_contents
from keeper.note_files.commit_files import CommitFiles
from keeper.note_files.moves import list_runs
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
    was_split: bool = False
    parts: tuple[str, ...] = ()  # then, its new notes that are still there
    over: tuple[NewNote, ...] = ()  # the new notes of a split that it goes over
    needs: tuple[str, ...] = ()  # other old notes that have to be back first, because what it goes over has their text
    is_chosen: bool = False  # the person named it, so it goes also when another note links to it


class NewNote(NamedTuple):
    """
    One that was split off from an old note. It has text of that, so it stays until the person names it.
    """

    path: str
    first: str  # the note that it was split off from
    here: Found
    has_changed: bool  # since the clean-up
    left: str  # Git's id of what it was before that change. Empty when Git doesn't have it here
    only_here: tuple[str, ...]
    during: tuple[Change, ...]
    needs: tuple[str, ...] = ()  # other old notes with text in it that is nowhere else, and that stay away unless named


class OldNotes(NamedTuple):
    commit: str = ""
    back: list[OldNote] = []
    changed: list[OldNote] = []  # the person chooses for each one
    separate: list[NewNote] = []
    stays: list[str] = []
    broken: list[str] = []  # links to a note that goes
    named: list[str] = []  # lines in other files that name such a note
    why_not: str = ""  # none of them can come back
    unknown: str = ""  # why nobody can tell all that changed during the try-out
    closed: frozenset[str] = frozenset()  # the paths of those that stay, whatever the person chooses


def find_old_notes(root: Path, chosen: list[str]) -> OldNotes | None:
    """
    None without a kept try-out. What is chosen are paths of notes that changed since, for which the person wants the
    old one.
    """
    try:
        record = read_record(root)
        if not record:
            return None
        now = without_ignored(notes_on_disk(root), DEFAULTS)  # the examples in a skill are no links
        judge = Judge(root, record)
        judge.judge_all(now)
    except SetupError as problem:
        return OldNotes(why_not=put_in_one_line(str(problem)))
    except OSError as problem:  # in a note that nobody can read there may be a link to one that goes
        name = Path(os.path.relpath(problem.filename or root, root)).as_posix()
        return OldNotes(why_not=f"{name} can't be read: {problem.strerror}")
    back = [*judge.back, *choose(judge, chosen)]
    changed = [one for one in judge.changed if one not in back]
    separate = [one for one in judge.separate if one.path not in name_what_goes(back)]
    back, linked, broken = follow_links(now, judge.start.notes, back)
    named = find_lines_that_name(root, name_what_goes(back), now)
    stays = [*judge.stays.values(), *linked]
    return OldNotes(
        record.commit,
        back,
        changed,
        separate,
        stays,
        broken,
        named,
        unknown=judge.during.unknown,
        closed=frozenset(judge.stays),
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
        self.split = {first: to for first, to in record.split.items() if first in ids}
        self.parts = {path: first for first, to in self.split.items() for path in to}
        self.instead = self.find_instead()
        # One that moved over another note counts as two that changed, because both have to come back.
        taken = {*ids, *self.instead.values()}
        self.moved = {first: now for now, first in record.moved.items() if first in ids and now not in taken}
        self.back: list[OldNote] = []
        self.changed: list[OldNote] = []
        self.separate: list[NewNote] = []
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

    def judge_all(self, now_there: Notes) -> None:
        for path in sorted({*self.left, *self.moved} - {*self.moved.values(), *self.instead.values()}):
            now = self.moved.get(path) or self.instead.get(path) or (path if self.left.get(path) else "")
            if path in self.start.ids:
                self.judge(*self.settle(path, now))
            elif now in self.parts:
                self.judge_part(now)
            elif now:
                self.judge_new(now)
        for path in self.split.keys() - self.left.keys():  # it stayed beside its new notes
            self.judge(self.settle(path, path)[0], self.start.ids[path])
        as_planned = [*self.parts]
        self.separate.sort(key=lambda one: as_planned.index(one.path))
        self.look_at_needs(self.find_text_of_others(now_there))

    def find_text_of_others(self, now: Notes) -> dict[str, list[str]]:
        """
        By each new note of a split, the other old notes with text in it that would be nowhere without it. Not one
        that comes back by itself.
        """
        parts = {path: first for path, first in self.parts.items() if path in now}
        if not parts:
            return {}
        old = self.start.notes
        going = {*parts, *name_what_goes(self.back)}
        stays = [text for path, text in now.items() if path not in going]
        stays += [old.get(one.path, "") for one in self.back if one.path]
        there = {run for text in stays for run in list_runs(text)}
        away = [path for path in (*(one.path for one in self.changed), *self.stays) if path in old]
        found = {}
        for path, first in parts.items():
            only_here = {*list_runs(now[path])} - there - {*list_runs(old.get(first, ""))}
            found[path] = [
                other for other in away if other != first and not only_here.isdisjoint(list_runs(old[other]))
            ]
        return found

    def look_at_needs(self, others: Mapping[str, list[str]]) -> None:
        """
        Only now it is known which old notes are back, or come back without being named. One that can't come back keeps
        those out that would go over its new notes.
        """
        is_back = {*self.done, *(one.path for one in self.back)}
        self.separate = [one._replace(needs=(*others.get(one.path, ()),)) for one in self.separate]
        for place, one in enumerate(self.changed):
            held = [path for new in one.over for path in others.get(new.path, ()) if path != one.path]
            needs = [first for first in dict.fromkeys((*one.needs, *held)) if first not in is_back]
            self.changed[place] = one._replace(needs=tuple(needs))
        while stuck := [one for one in self.changed if not self.stays.keys().isdisjoint(one.needs)]:
            for one in stuck:
                first = next(first for first in one.needs if first in self.stays)
                self.stays[one.path] = (
                    f"{one.path} can't come back, because what has its place has text of {first}. {self.stays[first]}"
                )
            self.changed = [one for one in self.changed if one not in stuck]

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
        if path in self.split:
            there_now = [part for part in self.split[path] if look_at(self.root, part).kind != NOTHING]
            note = note._replace(was_split=True, parts=tuple(there_now))
        # A new note of a split can have this place, and that one only goes when the person says so
        over = [one for one in (path, now, self.instead.get(path, "")) if one in self.parts]
        if is_left and has_room and not during and not over:
            self.back.append(note)
            return
        new = [self.describe_part(one, found) for one in over if (found := look_at(self.root, one)).kind != NOTHING]
        needs = {one.first for one in new} - {path}
        self.changed.append(
            note._replace(only_here=self.find_only_here(note), during=during, over=(*new,), needs=(*sorted(needs),))
        )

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

    def judge_part(self, path: str) -> None:
        here = look_at(self.root, path)
        if here.kind == NOTHING:
            self.done.add(path)
            return
        if here.kind == CLOSED:
            self.stays[path] = f"{path}, which was split off from {self.parts[path]}: {here.why}"
            return
        self.separate.append(self.describe_part(path, here))

    def describe_part(self, path: str, here: Found) -> NewNote:
        left = self.left[path]
        is_known = read_contents(self.root, [left], "").get(left) is not None
        return NewNote(
            path,
            self.parts[path],
            here,
            has_changed=not self.is_as_left(path, here, left),
            left=left if is_known else "",
            only_here=self.find_only_here(OldNote("", path, here=here)),
            during=self.during.find(path),
        )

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
    """
    The old ones first, so that each is back before a new one with its text goes.
    """
    found: list[OldNote] = []
    parts: list[NewNote] = []
    for path in dict.fromkeys(chosen):
        if not path:  # which is also where a note that went is now
            raise SetupError("an empty name is no old note. Nothing was changed.")
        if path in judge.done or any(path in (one.path, one.now) for one in judge.back):
            continue
        note = next((one for one in judge.changed if path in (one.path, one.now)), None)
        part = next((one for one in judge.separate if path == one.path), None)
        named = note or part
        if not named:
            why = judge.stays.get(path, "")
            raise SetupError(f"{path} is no old note that can come back{why and f': {why}'}. Nothing was changed.")
        if named.only_here:
            raise SetupError(
                f"{name_files(named.only_here)} would be lost, because the last commit doesn't have it as it is now."
                " Commit it first, or put it somewhere else. Nothing was changed."
            )
        if note:
            found.append(note)
        elif part:
            parts.append(part)
    is_back = {*judge.done, *(one.path for one in [*judge.back, *found])}
    for note in found:
        for first in note.needs:
            if first not in is_back:
                raise SetupError(
                    f"{note.path} can't come back, because what has its place now has text of an old note: {first}"
                    " doesn't come back unless it is named too. Nothing was changed."
                )
    for part in parts:
        for first in (part.first, *part.needs):
            if first not in is_back:
                why = judge.stays.get(first, f"{first} doesn't come back unless it is named too")
                raise SetupError(
                    f"{part.path} can't go, because it has text of an old note: {why}. Nothing was changed."
                )
    return [*sort_by_needs(found), *(OldNote("", one.path, here=one.here, is_chosen=True) for one in parts)]


def sort_by_needs(notes: list[OldNote]) -> list[OldNote]:
    """
    Each one after those that it needs, also when they need others. Of two that need each other, any can be first.
    """
    by_path = {one.path: one for one in notes}
    ordered: dict[str, OldNote] = {}
    for one in notes:
        ordered.update({path: by_path[path] for path in name_with_needs(one, by_path) if path not in ordered})
    return [*ordered.values()]


def name_with_needs(note: OldNote, known: Mapping[str, OldNote]) -> list[str]:
    """
    All the old notes that have to be named to get this one, itself last.
    """
    found: list[str] = []
    seen = {note.path}

    def add(one: OldNote) -> None:
        for first in one.needs:
            if first in known and first not in seen:
                seen.add(first)
                add(known[first])
        found.append(one.path)

    add(note)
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
        used = [one for one in back if not one.path and not one.is_chosen and links.get(one.now)]
        if not used:
            lines = [
                f"{note} links to {path}, which goes" for path in sorted(going) for note in sorted(links.get(path, ()))
            ]
            return back, linked, lines
        back = [one for one in back if one not in used]
        linked += [f"{one.now}, which the clean-up made: {min(links[one.now])} links to it" for one in used]
