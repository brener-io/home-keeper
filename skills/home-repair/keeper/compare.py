"""
What differs between two commits for whoever reads the notes: how much there is to read, and what happened to each note.
"""

from __future__ import annotations

from functools import partial
from pathlib import Path
from typing import Any, NamedTuple

from keeper.commit_files import CommitFiles
from keeper.errors import SetupError
from keeper.note_moves import find_moves
from keeper.notes import Problems, find_problems, without_ignored
from keeper.reading_map import Note, count, read_map
from keeper.settings import CONFIG, DEFAULTS, parse_config

KINDS = ("new", "moved", "shortened", "longer", "changed", "gone")  # "changed" is as long as it was


class Side(NamedTuple):
    """
    One of the two commits. All that is counted is in words, but for the notes themselves.
    """

    loaded: int
    sent: int  # what loads by itself included
    written: int
    notes: int
    problems: Problems
    reached: list[Note]  # what agents are sent to

    @property
    def wrong(self) -> int:
        """
        The notes that break a rule. One can break more than one.
        """
        return len({path for _, path in self.problems})

    @property
    def right(self) -> int:
        return self.notes - self.wrong


class Change(NamedTuple):
    path: str
    kind: str  # one of KINDS
    before: int | None  # words. A new note has none here
    after: int | None
    old_path: str  # another one only when it moved


class Comparison(NamedTuple):
    before: Side
    after: Side
    changes: list[Change]  # the biggest first
    found: list[Note]  # was there before, and agents are only sent to it now
    lost: list[Note]  # is still there, and agents are no longer sent to it


def compare(root: Path, before: str, after: str) -> Comparison:
    """
    Both by the settings of the second one, because the first can be from before there were any. Nothing on disk or in
    the person's own settings counts, so the same two commits always give the same answer.
    """
    old, new = CommitFiles(root, before), CommitFiles(root, after)
    config = read_config(new)
    came_from = {
        path: first
        for path, first in find_moves(root, before, after).items()
        if path in new.ids and path not in old.ids and first in old.ids and first not in new.ids
    }
    went_to = {first: path for path, first in came_from.items()}
    one, other = look_at(old, config), look_at(new, config)
    sent_before, sent_now = ({note.path for note in side.reached} for side in (one, other))
    return Comparison(
        before=one,
        after=other,
        changes=find_changes(old, new, came_from),
        found=[note for note in other.reached if came_from.get(note.path, note.path) in old.ids.keys() - sent_before],
        lost=[note for note in one.reached if went_to.get(note.path, note.path) in new.ids.keys() - sent_now],
    )


def read_config(files: CommitFiles) -> dict[str, Any]:
    if CONFIG not in files.ids:
        return DEFAULTS
    files.read([CONFIG])
    try:
        return parse_config(files.texts[CONFIG])
    except SetupError as wrong:
        raise SetupError(f"{wrong}, in {CONFIG} as it was committed") from None


def look_at(files: CommitFiles, config: dict[str, Any]) -> Side:
    seen: set[str] = set()
    found = read_map(partial(files.open_new, seen=seen))
    notes = without_ignored(files.notes, config)
    return Side(
        loaded=count(found.loaded),
        sent=count(found.together),
        written=sum(map(count_note, notes.values())),
        notes=len(notes),
        problems=find_problems(notes, config),
        reached=found.together,
    )


def find_changes(old: CommitFiles, new: CommitFiles, came_from: dict[str, str]) -> list[Change]:
    """
    Of every note, also those that the settings leave alone, so that none can go without a word.
    """
    before, after = ({path: count_note(text) for path, text in files.notes.items()} for files in (old, new))
    changes = [
        Change(path, "gone", before[path], None, path)
        for path in before.keys() - after.keys() - set(came_from.values())
    ]
    for path, words in after.items():
        first = came_from.get(path, path)
        if first not in before:
            changes.append(Change(path, "new", None, words, path))
        elif first != path:
            changes.append(Change(path, "moved", before[first], words, first))
        elif old.ids[path] != new.ids[path]:
            was = before[path]
            kind = "shortened" if words < was else "longer" if words > was else "changed"
            changes.append(Change(path, kind, was, words, path))
    return sorted(changes, key=lambda one: (-abs((one.after or 0) - (one.before or 0)), one.path))


def count_note(text: str) -> int:
    return len(text.split())
