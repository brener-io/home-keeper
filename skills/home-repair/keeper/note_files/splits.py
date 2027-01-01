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
from keeper.note_files.moves import list_runs
from keeper.wording import count_note

Splits = dict[str, list[str]]  # the paths of the new notes, by the path of the old one
SAYS_SOMETHING = re.compile(r"\w")  # the mark of a heading, a list or a table doesn't


class Part(NamedTuple):
    path: str
    is_there: bool
    words: int | None  # none for a link, and for one that isn't there


class Split(NamedTuple):
    parts: list[Part]
    lost: list[str]  # each piece of the old text that is in no new note
    is_still_there: bool  # the old note as well, and it isn't one of the new ones

    @property
    def words(self) -> int:
        return sum(part.words or 0 for part in self.parts)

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
    texts = {path: new.own_notes[path] for path in to if path in new.own_notes}
    parts = [Part(path, path in new.notes, count_note(texts[path]) if path in texts else None) for path in to]
    is_still_there = note in new.own_notes and note not in to
    return Split(parts, find_lost(old.own_notes[note], [*texts.values()]), is_still_there)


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
    return [word for word in text.split() if SAYS_SOMETHING.search(word)]
