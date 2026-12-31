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
from keeper.try_out_kept import find_own_branch, is_their_own
from keeper.try_out_numbers import read_numbers
from keeper.try_out_place import TryOut, find_try_out, is_same_folder
from keeper.try_out_stage import FoundStage, Stage, find_stage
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
    # From the folder of the try-out itself, the person's own one counts
    mine = find_own_branch(find_worktrees(root)[0] if is_same_folder(root, one.folder) else root)
    found = find_stage(root, one, mine)
    has_numbers = bool(read_numbers(root, one).kept)
    refused = say_why_not_kept(one, mine, found)
    choices = ["Decide later"] if reason else list_choices(found, has_numbers, bool(refused))
    if len(shown) < len(ranked):
        changes = sum(bool(change.kinds) for change in ranked[len(shown) :])
        parts.append(Section("", [Line(text=say_not_shown(changes, len(ranked) - len(shown) - changes))]))
        choices.append(SHOW_ALL)
    more = explain(comparison)
    if has_uncommitted(one):
        more.append("There is work in the try-out that isn't committed. It isn't counted here.")
    parts.append(Section("WHAT THE AI HAS TO READ", [*draw_bars(comparison), *map(add_space, more)]))
    parts.append(Section("YOUR WAY BACK", draw_way_back(reason, found)))
    limit = refused or say_why_all_or_nothing(found, has_numbers)
    if limit and not reason:
        parts.append(Section("", [Line(text=limit)]))
    print(draw_panel("2 of 2 · THE RESULT", parts, choices, columns))
    return 0


def list_choices(found: FoundStage, has_numbers: bool, is_refused: bool) -> list[str]:
    """
    Only what the other commands then do.
    """
    last = "Remove the separate folder" if found.place else "Keep nothing"
    if found.stage is Stage.IN_PROJECT:
        return [last]
    if is_refused:
        return ["Decide later", last]
    if found.place:
        return ["Finish it", last]
    some = ["Keep all except..."] if has_numbers and found.can_leave_out else []
    return ["Keep all", *some, last]


def say_why_not_kept(one: TryOut, mine: str, found: FoundStage) -> str:
    """
    Nothing, when it can be kept or finished now, or is in the project already.
    """
    if found.stage is Stage.IN_PROJECT:
        return ""
    if found.stage is Stage.CANNOT_TELL:
        return f"It can't be kept like this: {found.why}"
    return "" if is_their_own(one, mine) else "You are not on a branch of your own. Go to one first, to keep this."


def say_why_all_or_nothing(found: FoundStage, has_numbers: bool) -> str:
    """
    Nothing, when numbers can still be left out, or when there are none.
    """
    if found.stage is Stage.WAITS_FOR_CHOICE:
        then = " So no number can be left out any more." if has_numbers else ""
        return f"Your newest work is only half in, and waits for your choice.{then}"
    if has_numbers and not found.place and not found.can_leave_out:
        return "Your newest work is in the try-out already, so no number can be left out any more."
    return ""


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


def draw_way_back(reason: str, found: FoundStage) -> list[Line]:
    now = "remove the try-out, and nothing has changed"
    if found.place:
        then = "but going back isn't ready yet" if found.lacks_way_back else "so the separate folder can go"
        now = f"all of it is in {found.place}, {then}"
    start = f"{INDENT}later    "
    return [
        Line(f"{INDENT}now      ", reason or now, under=" " * len(start)),
        Line(start, "go back to [S], your notes as they were", under=" " * len(start)),
    ]
