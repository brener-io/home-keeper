"""
Says which notes from before a try-out can come back, and shows both versions of those that changed since.
"""

from __future__ import annotations

import shlex

from keeper.older_notes.choose import OldNote, OldNotes
from keeper.older_notes.places import NOTHING
from keeper.wording import name_files, print_some


def tell_old_notes(old: OldNotes, how: str) -> None:
    if old.why_not:
        print(f"The old notes, from before the try-out, can't come back: {old.why_not}.")
    if old.back:
        print(f"Old notes, from before the try-out (commit {old.commit[:12]}). Only after a yes of its own:")
        print_some([name_way_back(one) for one in old.back], how)
    if old.broken:
        print("These name a note that goes then, and have to be put right afterwards:")
        print_some(old.broken, how)
    if old.named:
        print("These files name a note that goes then, and aren't changed:")
        print_some(old.named, how)
    if old.changed:
        print("Old notes that changed since the clean-up. Each one stays as it is now, unless the person chooses then:")
    for one in old.changed:
        print(f"  - {one.path}")
        print(f"      then: git show {shlex.quote(f'{old.commit[:12]}:{one.path}')}")
        print(f"      now:  {name_now(one)}")
        if one.only_here:
            print(f"      First commit {name_files(one.only_here)}, or put it somewhere else: nothing else has it")
    if old.stays:
        print("Old notes that are left alone:")
        print_some(old.stays, how)


def name_way_back(note: OldNote) -> str:
    if not note.path:
        return f"{note.now} goes, because the clean-up made it"
    if not note.now:
        return f"{note.path}, which the clean-up took away"
    return f"{note.path}, as it was then" if note.now == note.path else f"{note.path}, and {note.now} goes"


def name_now(note: OldNote) -> str:
    places = []
    if note.there.kind != NOTHING:
        places.append(note.path if note.now == note.path else f"{note.path}, which is something else by now")
    if note.here.kind != NOTHING:
        places.append(f"{note.now}, where the clean-up put it. That one goes")
    return ". And ".join(places) or "it isn't there any more"


def tell_choices(old: OldNotes, command: str) -> None:
    if old.back:
        print(f"After a yes to that and one to the old notes too: {command} --apply --old-notes")
    if old.changed:
        print(
            f"With the old one of a note that changed: {command} --apply --old-notes {shlex.quote(old.changed[0].path)}"
        )


def tell_that_they_can_still_come(old: OldNotes | None, command: str) -> None:
    if old and (old.back or old.changed):
        print(f"The old notes were left alone. Until this is committed, they can still come back: {command}")
