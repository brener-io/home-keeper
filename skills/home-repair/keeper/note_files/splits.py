"""
What became of a note that was split into several: each new note, and the text that is in none of them.
"""

from __future__ import annotations

import re
import unicodedata
from itertools import count, groupby
from operator import itemgetter
from typing import NamedTuple

from keeper.note_files.commit_files import CommitFiles
from keeper.note_files.moves import list_runs, read_title
from keeper.wording import count_note

Splits = dict[str, list[str]]  # the paths of the new notes, by the path of the old one
SAYS_SOMETHING = re.compile(r"\w")  # the mark of a heading, a list or a table doesn't


class Part(NamedTuple):
    path: str
    is_there: bool
    is_written: bool  # by the split. A path that was there before has another text then
    words: int | None  # none for a link, and for one that isn't written


class Split(NamedTuple):
    parts: list[Part]
    lost: list[str]  # each piece of the old text that is in no new note
    lost_title: str  # the one of them that was in the old title. Each new note has a title of its own
    is_still_there: bool  # the old note as well, and it isn't one of the new ones
    as_it_was: list[str]  # what the split didn't touch yet: a new note in the place of another one, and the old note

    @property
    def words(self) -> int:
        return sum(part.words or 0 for part in self.parts)

    @property
    def lost_words(self) -> int:
        return sum(map(count_note, self.lost)) - count_note(self.lost_title)

    @property
    def missing(self) -> list[str]:
        return [part.path for part in self.parts if not part.is_there]


def spell_as_there(splits: Splits, old: CommitFiles, new: CommitFiles) -> Splits:
    """
    A plan can write an accent in another way than Git has it. A note that wasn't there can't have been split.
    """
    before, after = (
        {unicodedata.normalize("NFC", path): path for path in files} for files in (old.own_notes, new.notes)
    )
    found = {before.get(unicodedata.normalize("NFC", note), ""): to for note, to in splits.items()}
    return {
        note: [after.get(unicodedata.normalize("NFC", path), path) for path in to] for note, to in found.items() if note
    }


def look_at_split(old: CommitFiles, new: CommitFiles, note: str, to: list[str]) -> Split:
    written = list_written({note: to}, old, new)[note]
    texts = {path: new.own_notes[path] for path in written if path in new.own_notes}
    parts = [
        Part(path, path in new.notes, path in written, count_note(texts[path]) if path in texts else None)
        for path in to
    ]
    as_it_was = [path for path in dict.fromkeys((*to, note)) if path in new.notes and is_same(path, old, new)]
    lost = [] if note in as_it_was else find_lost(old.own_notes[note], [*texts.values()])
    title = " ".join(read_words(read_title(note, old.own_notes[note])))
    return Split(parts, lost, title if title in lost else "", note in new.own_notes and note not in to, as_it_was)


def list_written(splits: Splits, old: CommitFiles, new: CommitFiles) -> Splits:
    """
    Without the new notes that the split still has to write. In the place of one can be another note, which waits to be
    moved.
    """
    return {
        note: [path for path in to if path in new.notes and not is_same(path, old, new)] for note, to in splits.items()
    }


def is_same(path: str, old: CommitFiles, new: CommitFiles) -> bool:
    return old.ids.get(path) == new.ids[path]


def find_lost(before: str, after: list[str]) -> list[str]:
    """
    Text is still there when its whole line is, or when it is part of five words after each other that are. So it may
    stand in another line now, and a link in it that was put right is the only word that counts as gone.
    """
    runs = {run for text in after for run in list_runs(" ".join(read_words(text)))}
    whole = {tuple(read_words(line)) for text in after for line in text.splitlines()}
    lines = [read_words(line) for line in before.splitlines()]
    kept: set[int] = set()
    for start, run in enumerate(list_runs(" ".join(word for line in lines for word in line))):
        if run in runs:
            kept.update(range(start, start + len(run)))
    numbers = count()
    pieces = []
    for line in lines:
        marked = [(next(numbers) in kept or tuple(line) in whole, word) for word in line]
        pieces += [
            " ".join(word for _, word in some) for is_kept, some in groupby(marked, itemgetter(0)) if not is_kept
        ]
    return pieces


def read_words(text: str) -> list[str]:
    """
    An accent can be a letter of its own in one note and a part of its letter in another.
    """
    return [word for word in unicodedata.normalize("NFC", text).split() if SAYS_SOMETHING.search(word)]
