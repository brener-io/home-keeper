"""
Shows a person what a try-out made of their notes, on one screen.
"""

from __future__ import annotations

from itertools import zip_longest
from pathlib import Path

from keeper.compare import Comparison, Side, compare
from keeper.errors import SetupError
from keeper.git import find_changed_files, find_project_folder, find_worktrees
from keeper.note_changes import Kind, NoteChange
from keeper.note_tree import grow_tree
from keeper.panel import Bar, Halves, Line, Row, Section, draw_panel
from keeper.try_out import insist_it_can_go
from keeper.try_out_compare import explain, insist_both_are_there, warn
from keeper.try_out_kept import find_where_it_is
from keeper.try_out_numbers import read_numbers
from keeper.try_out_place import TryOut, find_try_out
from keeper.try_out_view import MOST_ON_A_SCREEN, SHOW_ALL, say_not_shown, tell_there_is_none
from keeper.wording import say_words

LABEL = 9  # letters for what happened
INDENT = "  "


def show_result(root: Path, shows_all: bool, columns: int) -> int:
    one = find_try_out(root)
    if not one:
        tell_there_is_none()
        return 0
    insist_both_are_there(root, one)
    comparison = compare(root, one.starting_ref, one.branch_ref)
    ranked = rank_changes(comparison)
    shown = ranked if shows_all else ranked[:MOST_ON_A_SCREEN]
    parts: list[Halves | Section] = []
    warnings = warn(comparison)
    if warnings:
        parts.append(Section("", [Line(text=text) for text in warnings]))
    project = find_project_folder(find_worktrees(root)[0]).name
    parts.append(Halves("BEFORE", "AFTER", make_rows(project, comparison, shown)))
    reason = say_why_it_stays(root, one)
    place = find_where_it_is(root, one)
    choices = ["Decide later"] if reason else list_choices(root, one, place)
    if len(shown) < len(ranked):
        changes = sum(bool(change.kinds) for change in ranked[len(shown) :])
        parts.append(Section("", [Line(text=say_not_shown(changes, len(ranked) - len(shown) - changes))]))
        choices.append(SHOW_ALL)
    more = explain(comparison)
    if has_uncommitted(one):
        more.append("There is work in the try-out that isn't committed. It isn't counted here.")
    parts.append(Section("WHAT THE AI HAS TO READ", [*draw_bars(comparison), *map(add_space, more)]))
    parts.append(Section("YOUR WAY BACK", draw_way_back(reason, place)))
    print(draw_panel("2 of 2 · THE RESULT", parts, choices, columns))
    return 0


def list_choices(root: Path, one: TryOut, place: str) -> list[str]:
    """
    With all of it in a branch of the person's, nothing can be left out or taken back this way any more.
    """
    if place:
        return ["Remove the separate folder"]
    some = ["Keep all except..."] if read_numbers(root, one).kept else []
    return ["Keep all", *some, "Keep nothing"]


def rank_changes(comparison: Comparison) -> list[NoteChange]:
    """
    Of every note that the settings don't leave alone, the biggest change first. One that didn't change has no kinds.
    """
    before, after = comparison.before.words, comparison.after.words
    changed = [change for change in comparison.changes if change.path in after or change.old_path in before]
    known = {change.path for change in changed}
    same = [NoteChange(path, (), words, words, path) for path, words in after.items() if path not in known]
    return [*changed, *sorted(same, key=lambda one: (-(one.after or 0), one.path))]


def make_rows(project: str, comparison: Comparison, shown: list[NoteChange]) -> list[Row]:
    before = {change.old_path: "" for change in shown}
    after = {change.path: name_kind(change) for change in shown}
    left, right = grow(project, comparison.before, before), grow(project, comparison.after, after)
    return [Row(*pair) for pair in zip_longest(left, right)]


def grow(project: str, side: Side, labels: dict[str, str]) -> list[Line]:
    """
    One half. When nothing at all happened to a note, its label is empty.
    """
    room = max(map(len, labels.values()), default=0) and LABEL + 2
    lines = []
    for branch in grow_tree(project, labels.keys() & side.words.keys()):
        end = ""
        if branch.path in side.words:
            words = side.words[branch.path]
            size = "a link" if words is None else f"{words:,}"
            end = f"{size}{f'  {labels[branch.path]}'.ljust(room) if room else ''}"
        lines.append(Line(branch.start, branch.name, end, branch.under, is_name=True))
    return lines


def name_kind(change: NoteChange) -> str:
    """
    Only the first one, for there is room for one word. The figures beside it say whether it got shorter as well.
    """
    if not change.kinds:
        return ""
    return "a link" if change.kinds[0] is Kind.LINK else change.kinds[0].value


def draw_bars(comparison: Comparison) -> list[Line | Bar]:
    sizes = {"before ": comparison.before.sent, "after  ": comparison.after.sent}
    most = max(*sizes.values(), 1)
    return [Bar(f"{INDENT}{name}", words / most, say_words(words)) for name, words in sizes.items()]


def add_space(text: str) -> Line:
    return Line(INDENT, text, under=INDENT)


def say_why_it_stays(root: Path, one: TryOut) -> str:
    """
    Nothing, when it can be removed from the person's own folder.
    """
    try:
        insist_it_can_go(find_worktrees(root)[0], one)
    except SetupError as reason:
        return f"{reason}"
    return ""


def has_uncommitted(one: TryOut) -> bool:
    try:
        return bool(find_changed_files(one.folder))
    except (OSError, SetupError):
        return False  # its folder is gone, or no longer one of Git


def draw_way_back(reason: str, place: str) -> list[Line]:
    is_in = f"all of it is in {place}, so the separate folder can go"
    now = reason or (is_in if place else "remove the try-out, and nothing has changed")
    start = f"{INDENT}later    "
    return [
        Line(f"{INDENT}now      ", now, under=" " * len(start)),
        Line(start, "go back to [S], your notes as they were", under=" " * len(start)),
    ]
