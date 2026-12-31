"""
What happened to each note between two commits.
"""

from __future__ import annotations

from enum import Enum
from typing import NamedTuple

from keeper.note_files.commit_files import CommitFiles
from keeper.wording import count_note


class Kind(Enum):
    NEW = "new"
    MOVED = "moved"
    SHORTENED = "shortened"
    LONGER = "longer"
    CHANGED = "changed"  # and as long as it was
    LINK = "now a link"  # to a note that has the text
    GONE = "gone"


class NoteChange(NamedTuple):
    path: str
    kinds: tuple[Kind, ...]  # two when it moved and was changed as well
    before: int | None  # words. A new note has none here
    after: int | None
    old_path: str  # another one only when it moved


def find_changes(old: CommitFiles, new: CommitFiles, came_from: dict[str, str]) -> list[NoteChange]:
    """
    Of every note, also those that the settings leave alone, so that none can go without a word. A link is only another
    name for one, so it doesn't count itself. The biggest change is first.
    """
    before, after = ({path: count_note(text) for path, text in files.own_notes.items()} for files in (old, new))
    changes = [
        NoteChange(path, (Kind.LINK if path in new.links else Kind.GONE,), before[path], None, path)
        for path in before.keys() - after.keys() - set(came_from.values())
    ]
    for path, words in after.items():
        first = came_from.get(path, path)
        if first not in before:
            changes.append(NoteChange(path, (Kind.NEW,), None, words, path))
            continue
        kinds = [Kind.MOVED] if first != path else []
        if old.ids[first] != new.ids[path]:
            kinds.append(compare_words(before[first], words))
        if kinds:
            changes.append(NoteChange(path, tuple(kinds), before[first], words, first))
    return sorted(changes, key=lambda one: (-abs((one.after or 0) - (one.before or 0)), one.path))


def compare_words(before: int, after: int) -> Kind:
    if after == before:
        return Kind.CHANGED
    return Kind.SHORTENED if after < before else Kind.LONGER
