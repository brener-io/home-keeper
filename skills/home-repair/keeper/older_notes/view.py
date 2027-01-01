"""
Says which notes from before a try-out can come back, and shows each version of those that changed.
"""

from __future__ import annotations

import shlex

from keeper.older_notes.choose import NewNote, OldNote, OldNotes, name_with_needs
from keeper.older_notes.during import Change
from keeper.older_notes.places import NOTHING
from keeper.wording import MOST_SHOWN, join_words, name_files, print_some


def tell_old_notes(old: OldNotes, how: str) -> None:
    if old.why_not:
        print(f"The old notes, from before the try-out, can't come back: {old.why_not}.")
    if old.back:
        print(f"Old notes, from before the try-out (commit {old.commit[:12]}). Only after a yes of its own:")
        tell_way_back(old.back, how)
        if old.unknown:
            print(f"What changed in them during the try-out can't all be told: {old.unknown}.")
    if old.broken:
        print("These name a note that goes then, and have to be put right afterwards:")
        print_some(old.broken, how)
    if old.named:
        print("These files name a note that goes then, and aren't changed:")
        print_some(old.named, how)
    if old.changed:
        print("Old notes that changed in the project during the try-out or since, or whose place a new note has.")
        print("Each one stays as it is now, unless the person chooses then:")
    for one in old.changed:
        print(f"  - {one.path}")
        print(f"      then: {show(old.commit, one.path)}")
        for change in one.during:
            print(f"      during the try-out: {name_change(change)}")
        print(f"      now:  {name_now(one)}")
        for new in one.over:
            tell_change_since(new)
        if one.only_here:
            print(say_what_to_commit(one.only_here))
        if one.needs:
            print(f"      only together with {join_words(one.needs)}, because what has its place has text of that")
    for first in dict.fromkeys(one.first for one in old.separate):
        print(f"These were split off from {first}. They have its text too, and stay unless the person wants them gone:")
        for part in old.separate:
            if part.first == first:
                tell_new_note(part)
    if old.stays:
        print("Old notes that are left alone:")
        print_some(old.stays, how)


def tell_way_back(back: list[OldNote], how: str) -> None:
    """
    Also of a long list, each note that goes is named before a yes: one can be a part of an old note that was split,
    when nothing remembers that.
    """
    print_some([name_way_back(one) for one in back], how)
    hidden = [one.now for one in back[MOST_SHOWN:] if one.now not in ("", one.path)] if how else []
    if hidden:
        print("Among those that aren't shown, each of these goes:")
        print_some([f"{path} goes" for path in hidden], "")


def tell_new_note(note: NewNote) -> None:
    print(f"  - {note.path}")
    tell_change_since(note)
    for change in note.during:
        print(f"      during the try-out: {name_change(change)}")
    if note.needs:
        print(f"      has text of {join_words(note.needs)} too, so it goes only when that comes back")
    if note.only_here:
        print(say_what_to_commit(note.only_here))


def tell_change_since(note: NewNote) -> None:
    if note.has_changed and note.left:
        place = shlex.quote(f":/{note.path}")  # from the root, whatever folder the command is used in
        print(f"      changed since: git diff {note.left[:12]} -- {place}")
    elif note.has_changed:
        print(f"      changed since. Git doesn't have how it was here. Now: {note.path}")


def say_what_to_commit(paths: tuple[str, ...]) -> str:
    return f"      First commit {name_files(paths)}, or put it somewhere else: nothing else has it"


def name_way_back(note: OldNote) -> str:
    if note.is_chosen and not note.path:
        return f"{note.now} goes too"
    if not note.path:
        return f"{note.now} goes, because the clean-up made it"
    if not note.now and note.was_split:
        into = f"was split into {join_words(note.parts)}" if note.parts else "the clean-up split"
        return f"{note.path}, which {into}"
    if not note.now:
        return f"{note.path}, which the clean-up took away"
    return f"{note.path}, as it was then" if note.now == note.path else f"{note.path}, and {note.now} goes"


def show(commit: str, path: str) -> str:
    return f"git show {shlex.quote(f'{commit[:12]}:{path}')}"


def name_change(change: Change) -> str:
    if not change.place:
        return f"somebody took {change.path} away"
    shown = show(change.commit, change.place)
    return shown if change.place == change.path else f"somebody moved it: {shown}"


def name_now(note: OldNote) -> str:
    places = []
    if note.there.kind != NOTHING:
        places.append(note.path if note.now == note.path else f"{note.path}, which is something else by now")
    if note.here.kind != NOTHING:
        places.append(f"{note.now}, where the clean-up put it. That one goes")
    if separate := [path for path in note.parts if path not in (note.path, note.now)]:
        places.append(f"{join_words(separate)}, split off from it")
    return ". And ".join(places) or "it isn't there any more"


def tell_choices(old: OldNotes, command: str) -> None:
    if old.back:
        print(f"After a yes to that and one to the old notes too: {command} --apply --old-notes")
    if names := name_first_choice(old):
        print(f"With the old one of a note that changed: {command} --apply --old-notes {' '.join(names)}")
    if names := name_what_can_go(old):
        print(f"Without the new notes of a split too: {command} --apply --old-notes {' '.join(names)}")


def name_first_choice(old: OldNotes) -> list[str]:
    """
    The first one that changed, after those that have to come back with it. Not one that is refused because of those.
    """
    asked = {one.path: one for one in old.changed}
    for one in old.changed:
        names = name_with_needs(one, asked)
        if not one.needs or not any(asked[path].only_here for path in names):
            return [shlex.quote(path) for path in names]
    return []


def name_what_can_go(old: OldNotes) -> list[str]:
    """
    The new notes of each split, after the old ones that have to be named as well. Nothing that is refused.
    """
    asked = {one.path: one for one in old.changed}
    needed = {path: name_with_needs(one, asked) for path, one in asked.items()}
    stuck = {path for path, names in needed.items() if any(asked[name].only_here for name in names)} | old.closed
    going = [one for one in old.separate if not one.only_here and stuck.isdisjoint((one.first, *one.needs))]
    firsts = dict.fromkeys(path for one in going for first in (one.first, *one.needs) for path in needed.get(first, ()))
    return [shlex.quote(path) for path in (*firsts, *(one.path for one in going))]


def tell_that_they_can_still_come(old: OldNotes | None, command: str) -> None:
    if old and (old.back or old.changed):
        print(f"The old notes were left alone. Until this is committed, they can still come back: {command}")
