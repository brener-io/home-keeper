"""
What differs between two commits: how much there is to read, what agents are sent to, and which notes break a rule.
"""

from __future__ import annotations

from functools import partial
from pathlib import Path
from typing import Any, NamedTuple

from keeper.errors import SetupError
from keeper.note_files.changes import Kind, NoteChange, find_changes
from keeper.note_files.commit_files import CommitFiles
from keeper.note_files.moves import find_moves
from keeper.note_files.reading_map import Note, count, make_reading_map
from keeper.note_files.rules import Problems, find_problems, without_ignored
from keeper.note_files.splits import Splits, list_written, spell_as_there
from keeper.settings import CONFIG, DEFAULTS, parse_config
from keeper.wording import count_note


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
    words: dict[str, int | None]  # of each note, and none for a link
    outside: list[str]  # where they are sent too, but the words are in no commit of this project, so they don't count

    @property
    def has_rules_for_agents(self) -> bool:
        return bool(self.reached or self.outside)

    @property
    def wrong(self) -> int:
        """
        The notes that break a rule. One can break more than one.
        """
        return len({path for _, path in self.problems})

    @property
    def right(self) -> int:
        return self.notes - self.wrong


class Comparison(NamedTuple):
    before: Side
    after: Side
    changes: list[NoteChange]  # the biggest first
    # Both by the path that a note has now
    now_reached: list[Note]  # was there before, and agents are only sent to it now
    no_longer_reached: list[Note]  # is still there. Its text is the old one, so what they no longer read
    # Note by note, because in a total a note that is gone would hide a new one
    now_right: list[str]  # is still there, and no longer breaks a rule that it broke
    now_wrong: list[str]  # breaks a rule that it didn't break before, or is new and breaks one

    @property
    def is_little(self) -> bool:
        """
        Less than 10% less to read, and no more notes that follow the rules. Far more to read isn't little either.
        """
        before, after = self.before, self.after
        is_close = after.sent == before.sent or abs(after.sent - before.sent) * 10 < before.sent
        return is_close and after.right <= before.right

    @property
    def wrong_gone(self) -> int:
        """
        How many notes broke a rule and are gone now. A note that only moved isn't gone.
        """
        broke = {path for _, path in self.before.problems}
        return sum(Kind.GONE in change.kinds and change.path in broke for change in self.changes)


def compare(root: Path, before: str, after: str, splits: Splits) -> Comparison:
    """
    Both by the settings of the second one, because the first can be from before there were any. Nothing on disk or in
    the person's own settings counts, so the same two commits always give the same answer. Git can't know what was
    split, so that comes along.
    """
    old, new = CommitFiles(root, before), CommitFiles(root, after)
    config = read_config(new)
    splits = spell_as_there(splits, old, new)
    came_from = find_moves(old, new, list_written(splits, old, new))
    went_to = {first: path for path, first in came_from.items()}
    old_side, new_side = look_at(old, config), look_at(new, config)
    changes = find_changes(old, new, came_from, splits)
    gone = {change.path for change in changes if Kind.GONE in change.kinds}
    no_longer_reached = {path: note for note, path in find_unread(old_side.reached, went_to, new, new_side.reached)}
    return Comparison(
        before=old_side,
        after=new_side,
        changes=changes,
        now_reached=[note for note, _ in find_unread(new_side.reached, came_from, old, old_side.reached)],
        no_longer_reached=[note._replace(path=path) for path, note in no_longer_reached.items()],
        now_right=[path for path in find_only_here(old_side.problems, went_to, new_side.problems) if path not in gone],
        now_wrong=find_only_here(new_side.problems, came_from, old_side.problems),
    )


def find_only_here(problems: Problems, moved: dict[str, str], there: Problems) -> list[str]:
    """
    The notes that break a rule on this side, and not that same rule on the other side, where their path can be another.
    """
    return sorted({path for rule, path in problems if (rule, moved.get(path, path)) not in there})


def find_unread(
    reached: list[Note], moved: dict[str, str], there: CommitFiles, reached_there: list[Note]
) -> list[tuple[Note, str]]:
    """
    What agents are sent to on one side only, with its path on the other side, where it is there too. When a link took
    its place, that is the note that the link leads to.
    """
    paths = {note.path for note in reached_there}
    places = ((note, there.find_file(moved.get(note.path, note.path))) for note in reached)
    return [(note, place) for note, place in places if place and place not in paths]


def read_config(files: CommitFiles) -> dict[str, Any]:
    if CONFIG not in files.ids:
        return DEFAULTS
    try:
        return parse_config(files.read_text(CONFIG))
    except SetupError as wrong:
        raise SetupError(f"{wrong}, in {CONFIG} as it was committed") from None


def look_at(files: CommitFiles, config: dict[str, Any]) -> Side:
    seen: set[str] = set()
    found = make_reading_map(partial(files.open_new, seen=seen))
    notes = without_ignored(files.notes, config)
    return Side(
        loaded=count(found.loaded),
        sent=count(found.together),
        written=sum(map(count_note, notes.values())),
        notes=len(notes),
        problems=find_problems(notes, config),
        reached=[note for note in found.together if not files.leads_out(note.path)],
        words=files.count_notes(config),
        outside=sorted(note.path for note in found.together if files.leads_out(note.path)),
    )
