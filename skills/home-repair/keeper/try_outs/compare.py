"""
Shows a person what a try-out made of their notes, in numbers.
"""

from __future__ import annotations

import shlex
from collections import Counter
from pathlib import Path

from keeper.errors import SetupError
from keeper.note_files.changes import Kind, NoteChange
from keeper.note_files.compare import Comparison, Side, compare
from keeper.note_files.reading_map import Note, count
from keeper.try_out_place import TryOut, find_gone_branches, find_try_out
from keeper.try_outs.splits import find_splits
from keeper.try_outs.view import COMMAND, tell_there_is_none
from keeper.wording import count_as, count_note, print_some, say_words, shorten_line, start_sentence

# So that all of it fits on one screen, a long line included
MOST_ROWS = 5
MOST_NAMED = 2
MOST_LETTERS = 36  # of a path


OUTSIDE = "Outside the project or in a submodule, so their words aren't counted:"


def compare_try_out(root: Path, shows_all: bool) -> int:
    one = find_try_out(root)
    if not one:
        tell_there_is_none()
        return 0
    insist_both_are_there(root, one)
    comparison = compare(root, one.starting_ref, one.branch_ref, find_splits(root, one))
    for line in say_first(comparison):
        print(line)
    tell_figures(comparison.before, comparison.after)
    tell_changes(comparison.changes, shows_all)
    if shows_all:
        tell_splits(one, comparison.changes)
        tell_which(comparison)
    else:
        print(f"\nEvery note, and what is wrong with one: {COMMAND} compare --all")
    return 0


def insist_both_are_there(root: Path, one: TryOut) -> None:
    if not one.setup:
        raise SetupError(
            "the try-out was stopped while it was being made, so there is nothing to compare. Remove it, and start "
            f"again: {COMMAND} remove"
        )
    gone = find_gone_branches(root, one)
    if gone:
        raise SetupError(f"the branch {gone[0]} is gone, so there is nothing to compare. What is left: {COMMAND}")


def say_first(comparison: Comparison) -> list[str]:
    """
    What a person would want to know before any number, the bad news first.
    """
    before, after = comparison.before, comparison.after
    said = [say_how_much(before, after, comparison.is_little)]
    if comparison.wrong_gone:
        are = "is" if comparison.wrong_gone == 1 else "are"
        said.append(f"{count_as(comparison.wrong_gone, 'note')} that broke a rule {are} gone.")
    said += say_what_a_split_lacks(comparison)
    if after.wrong > before.wrong:
        is_good = after.sent <= before.sent and not comparison.is_little
        said.insert(0 if is_good else len(said), say_worse(before, after))
    return [*said, *explain(comparison)]


def warn(comparison: Comparison) -> list[str]:
    """
    Only the bad news, for a screen that shows the figures itself.
    """
    before, after = comparison.before, comparison.after
    is_bad = comparison.is_little or after.sent > before.sent
    said = [say_how_much(before, after, comparison.is_little)] if is_bad else []
    said += say_what_a_split_lacks(comparison)
    return [*said, say_worse(before, after)] if after.wrong > before.wrong else said


def say_what_a_split_lacks(comparison: Comparison) -> list[str]:
    """
    A new note that the plan names, and text of the old one.
    """
    splits = [change.split for change in comparison.changes if change.split]
    missing = [path for split in splits for path in split.missing]
    as_it_was = [path for split in splits for path in split.as_it_was]
    lost = sum(count_note(piece) for split in splits for piece in split.lost)
    said = []
    if missing:
        are = "isn't" if len(missing) == 1 else "aren't"
        count = count_as(len(missing), "new note")
        said.append(f"{count} of a split {are} there, so that split isn't done: {name_paths(missing)}.")
    if as_it_was:
        are = "is still as it was" if len(as_it_was) == 1 else "are still as they were"
        said.append(f"{count_as(len(as_it_was), 'note')} of a split {are}, so it isn't done: {name_paths(as_it_was)}.")
    if lost:
        said.append(f"{say_words(lost)} of what was split {'is' if lost == 1 else 'are'} in none of the new notes.")
    return said


def say_worse(before: Side, after: Side) -> str:
    return f"More notes break a rule than before: {after.wrong}, and it was {before.wrong}."


def explain(comparison: Comparison) -> list[str]:
    """
    What the figures don't show by themselves.
    """
    before, after = comparison.before, comparison.after
    said = []
    outside = name_outside(before, after)
    if outside:
        said.append(f"{OUTSIDE} {name_paths(outside)}.")
    if not before.has_rules_for_agents and after.has_rules_for_agents:
        said.append("Before, there were no rules for agents, so they were sent to nothing.")
    if comparison.now_reached:
        are, them, words = describe(comparison.now_reached, "was", "were")
        said.append(f"{are} there already, but agents weren't sent to {them} before: {words}.")
    if comparison.no_longer_reached:
        are, them, words = describe(comparison.no_longer_reached, "is", "are")
        said.append(f"{are} still there, but agents are no longer sent to {them}: {words}.")
    return said


def name_paths(paths: list[str]) -> str:
    """
    The first ones, and how many more there are.
    """
    more = f" and {len(paths) - MOST_NAMED} more" if len(paths) > MOST_NAMED else ""
    return f"{', '.join(map(shorten_path, paths[:MOST_NAMED]))}{more}"


def say_how_much(before: Side, after: Side, is_little: bool) -> str:
    sizes = f"{say_words(after.sent)}, and it was {before.sent:,}."
    if not before.has_rules_for_agents and not after.has_rules_for_agents:
        said = "before and after, there are no rules for agents, so they are sent to nothing."
    elif after.sent > before.sent:
        return f"{'Little changed, and agents' if is_little else 'Agents'} are sent to read more than before: {sizes}"
    else:
        said = f"agents are sent to read {sizes}"
        if is_little:
            said += " No more notes follow the rules than before."
    return f"Little changed: {said}" if is_little else start_sentence(said)


def describe(notes: list[Note], one: str, more: str) -> tuple[str, str, str]:
    """
    How many there are with their verb, the word for them, and their words.
    """
    is_one = len(notes) == 1
    words = count(notes)
    return (
        f"{count_as(len(notes), 'note')} {one if is_one else more}",
        "it" if is_one else "them",
        say_words(words),
    )


def name_outside(before: Side, after: Side) -> list[str]:
    names = sorted({*before.outside, *after.outside})
    return [
        f"{name}{' (only before)' * (name not in after.outside)}{' (only now)' * (name not in before.outside)}"
        for name in names
    ]


def tell_figures(before: Side, after: Side) -> None:
    print("\n| | Before | After |\n| --- | --- | --- |")
    print(f"| Words that load by themselves | {before.loaded:,} | {after.loaded:,} |")
    print(f"| Words that agents are sent to read | {before.sent:,} | {after.sent:,} |")
    print(f"| Words in the notes that the rules look at | {before.written:,} | {after.written:,} |")
    print(f"| Notes that follow the rules | {before.right} of {before.notes} | {after.right} of {after.notes} |")


def tell_changes(changes: list[NoteChange], shows_all: bool) -> None:
    if not changes:
        print("\nNo note changed.")
        return
    number = Counter(kind for change in changes for kind in change.kinds)
    kinds = ", ".join(f"{number[kind]} {kind.value}" for kind in Kind if number[kind])
    rows = [row for change in changes for row in make_rows(change, shows_all)]
    is_cut = len(rows) > MOST_ROWS and not shows_all
    print(f"\n{count_as(len(changes), 'note')} changed: {kinds}.{' The biggest changes:' if is_cut else ''}\n")
    print("| Note | What happened | Before | After |\n| --- | --- | --- | --- |")
    for row in rows[:MOST_ROWS] if is_cut else rows:
        print(row)


def make_rows(change: NoteChange, shows_all: bool) -> list[str]:
    """
    One, and below a note that was split another one for each of its new notes.
    """
    what = ", ".join(kind.value for kind in change.kinds)
    if shows_all and Kind.MOVED in change.kinds:
        what = what.replace(Kind.MOVED.value, f"moved from {put_in_a_cell(change.old_path)}", 1)
    if not change.split:
        return [make_row(change.path, what, change.before, change.after, shows_all)]
    parts = change.split.parts
    written = sum(part.is_written for part in parts)
    number = f"{written} of {len(parts)}" if written < len(parts) else f"{len(parts)}"
    still_there = ", and still there itself" * change.split.is_still_there
    rows = [make_row(change.path, f"split into {number} notes{still_there}", change.before, change.after, shows_all)]
    origin = f"split off{f' from {put_in_a_cell(change.path)}' * shows_all}"
    for part in parts:
        what = "keeps a part of its text" if part.path == change.path else origin
        if not part.is_written:
            what = "still as it was" if part.is_there else "isn't there"
        rows.append(make_row(part.path, what, None, part.words, shows_all))
    return rows


def make_row(path: str, what: str, before: int | None, after: int | None, shows_all: bool) -> str:
    name = put_in_a_cell(path if shows_all else shorten_path(path))
    sizes = " | ".join("" if words is None else f"{words:,}" for words in (before, after))
    return f"| {name} | {what} | {sizes} |"


def shorten_path(path: str) -> str:
    """
    Without its middle, because its start and its end say the most.
    """
    if len(path) <= MOST_LETTERS:
        return path
    start = MOST_LETTERS // 3
    return f"{path[:start]}...{path[start + 3 - MOST_LETTERS :]}"


def put_in_a_cell(path: str) -> str:
    """
    A name can hold what would end its cell or its row.
    """
    return " ".join(path.splitlines()).replace("|", "\\|")


def tell_splits(one: TryOut, changes: list[NoteChange]) -> None:
    """
    What the sizes of a split don't show: which text is gone, and how to read all of it.
    """
    for change in changes:
        if not change.split:
            continue
        if change.split.lost:
            print(f"\nIn none of the new notes of {change.path}:")
            print_some([shorten_line(piece) for piece in change.split.lost], "")
        print(f"\nTo see {change.path} as it was, and each of its new notes:")
        print(f"  git show {shlex.quote(f'{one.starting_point}:{change.path}')}")
        for part in change.split.parts:
            if part.is_written:
                print(f"  git show {shlex.quote(f'{one.branch}:{part.path}')}")


def tell_which(comparison: Comparison) -> None:
    """
    The notes behind the numbers.
    """
    before, after = comparison.before, comparison.after
    for title, names in (
        (OUTSIDE, name_outside(before, after)),
        ("There already, but agents weren't sent to it before:", sorted(note.path for note in comparison.now_reached)),
        (
            "Still there, but agents are no longer sent to it:",
            sorted(note.path for note in comparison.no_longer_reached),
        ),
        ("Breaks a rule now:", [message for _, (_, message) in sorted(after.problems.items())]),
    ):
        if names:
            print(f"\n{title}")
            print_some(names, "")
