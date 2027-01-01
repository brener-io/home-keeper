"""
Shows a person what a try-out would do, before anything is made.
"""

from __future__ import annotations

from pathlib import Path

from keeper.copies.install import has_room_for_keep_out
from keeper.git import find_project_folder
from keeper.letters import clean, measure, pad, shorten_name
from keeper.note_files.clean_up_plan import Do, Plan, Step, read_plan
from keeper.note_files.commit_files import CommitFiles
from keeper.note_files.tree import grow_tree, name_folder
from keeper.own_project import refuse_in_own_worktree
from keeper.panel import Halves, Line, Row, Section, draw_panel
from keeper.settings import LOADED_WITHOUT_A_LINK
from keeper.try_out_place import find_try_out
from keeper.try_outs.make import insist_it_can_start
from keeper.try_outs.view import MOST_ON_A_SCREEN, SHOW_ALL, say_not_shown, tell_about
from keeper.wording import join_words, say_words

NOT_NUMBERED = "   "
AS_IT_IS = "stays as it is"
# What a note that is left alone breaks, by the name of the rule
ALTHOUGH = {
    "size": "stays, though it's too long",
    "root": "stays, though it's out of place",
    "unlinked": "stays, though nothing links to it",
}
A_NEW_RULE = "stays, though it breaks a rule"  # one that isn't on the list above yet
MOST_LETTERS = 24  # of a path in what will happen
MOST_OF_A_BRANCH = 10


def plan_try_out(root: Path, file: Path, shows_all: bool, columns: int) -> int:
    refuse_in_own_worktree(root)
    one = find_try_out(root)
    if one:
        print("There is a try-out here already, so there is no plan to show.")
        tell_about(root, one)
        return 0
    branch = insist_it_can_start(root)
    files = CommitFiles(root, "HEAD")
    plan = read_plan(file, files)
    gets_line = find_rules_that_get_a_line(files)
    ranked = rank_notes(plan, gets_line)
    shown = ranked if shows_all else ranked[:MOST_ON_A_SCREEN]
    rows = make_rows(find_project_folder(root).name, plan, {*shown}, gets_line)
    parts: list[Halves | Section] = [Halves("YOUR NOTES NOW", "WHAT WILL HAPPEN", rows)]
    choices = ["Try it", "Change the plan", "Stop"]
    if len(shown) < len(ranked):
        changes = sum(step.number > 0 and step.note not in shown for step in plan.steps)
        parts.append(Section("", [Line(text=say_not_shown(changes, len(ranked) - len(shown) - changes))]))
        choices.append(SHOW_ALL)
    parts.append(Section("WHERE IT HAPPENS", draw_where(branch)))
    print(draw_panel("1 of 2 · THE PLAN", parts, choices, columns))
    return 0


def rank_notes(plan: Plan, gets_line: str) -> list[str]:
    """
    Those that are added too. What changes most comes first, then what isn't left as it is after all.
    """
    steps = {step.note: step for step in plan.steps}

    def rank(path: str) -> tuple[int, int, str]:
        step, words = steps.get(path), plan.notes.get(path) or 0
        if not step or not step.number:
            return (2 if say_without_number(path, plan, gets_line) == AS_IT_IS else 1, -words, path)
        is_kept = step.do in (Do.FIX, Do.ADD) or (step.do is Do.MOVE and not step.words)
        return (0, 0 if is_kept else (step.words or 0) - words, path)

    return sorted({*plan.notes, *steps}, key=rank)


def make_rows(project: str, plan: Plan, shown: set[str], gets_line: str) -> list[Row]:
    added: dict[str, list[Step]] = {}
    for step in plan.steps:
        if step.do is Do.ADD and step.note in shown:
            added.setdefault(name_folder(step.note), []).append(step)
    steps = {step.note: step for step in plan.steps if step.do is not Do.ADD}
    last = len(plan.steps) + 1  # what has no number comes after what has one

    def order(path: str) -> int:
        numbers = [step.number for step in (steps.get(path), *added.get(path, [])[:1]) if step]
        return next(filter(None, numbers), last)

    rows = []
    for branch in grow_tree(project, shown & plan.notes.keys(), filter(None, added), order):
        path = branch.path
        if path in plan.notes:
            words = plan.notes[path]
            size = "a link" if words is None else say_words(words)
            step = steps.get(path)
            other = Line(NOT_NUMBERED, say_without_number(path, plan, gets_line))
            happens = [describe(step) if step and step.number else other]
        else:
            size, happens = "", [describe(step) for step in added.get(path, [])]
        left = Line(branch.start, branch.name, size, branch.under, is_name=True)
        rows.append(Row(left, happens[0] if happens else None, branch.name))
        rows += [Row(None, more, branch.name) for more in happens[1:]]
    return [*rows, Row(Line(), None), Row(Line(text="your code"), Line(NOT_NUMBERED, "not touched"), "your code")]


def find_rules_that_get_a_line(files: CommitFiles) -> str:
    """
    The note to which the setup itself adds a line, or nothing. As install.find_rules, which takes the first one that is
    there. When that is a link to outside the project, no note gets the line.
    """
    for name in LOADED_WITHOUT_A_LINK:
        path = files.find_file(name)
        if path:
            return path if has_room_for_keep_out(name, files.read_text(path)) else ""
        if files.is_outside(name):
            break
    return ""


def describe(step: Step) -> Line:
    return Line(f"{step.number}".ljust(len(NOT_NUMBERED)), say_what(step))


def say_without_number(path: str, plan: Plan, gets_line: str) -> str:
    givers = [f"{step.number}" for step in plan.steps if path in step.to and step.do is not Do.MOVE]
    if givers:
        return f"gets text from {' and '.join(givers)}"
    if path == gets_line:
        return "gets one line from the setup"
    broken = [rule for rule, where in plan.problems if where == path]
    return next((why for rule, why in ALTHOUGH.items() if rule in broken), A_NEW_RULE if broken else AS_IT_IS)


def say_what(step: Step) -> str:
    to = " and ".join(shorten_name(place, MOST_LETTERS) for place in step.to)
    if step.do is Do.SHORTEN and step.words:
        return f"shorten to about {say_words(step.words)}{f', the rest to {to}' if to else ''}"
    if step.do is Do.MOVE:
        folder, name = name_folder(step.to[0]), step.to[0].rsplit("/", 1)[-1]
        is_same_name = name.lower() == step.note.rsplit("/", 1)[-1].lower()
        place = shorten_name(folder, MOST_LETTERS) if folder and is_same_name else to
        return f"move to {place}{f', shorten to {step.words:,}' if step.words else ''}"
    if step.do is Do.ADD:
        name = shorten_name(step.note.rsplit("/", 1)[-1], MOST_LETTERS)
        return f"add {name}{f', {step.why}' if step.why else ''}"
    if step.do is Do.FIX:
        return "small corrections"
    if step.do is Do.SPLIT:
        folder = shorten_name(name_folder(step.to[0]), MOST_LETTERS)
        names = join_words(place.rsplit("/", 1)[-1] for place in step.to)  # whole, because the person agrees to them
        return f"split into {len(step.to)} notes{f' in {folder}' if folder else ''}: {names}"
    if step.do is Do.REMOVE:
        return f"remove{f', {step.why}' if step.why else ''}"
    return f"join with {to}"


def draw_where(branch: str) -> list[Line]:
    """
    A longer name gets fewer dots, so that the lines beside it still fit.
    """
    name = shorten_name(clean(branch), MOST_OF_A_BRANCH)
    main = f"  {name} {'──●' * min(3, (15 - measure(name)) // 3)}"
    stem = " " * (measure(main) - 1)
    beside = measure(main) + 12
    return [
        Line(pad(main, beside), "your own folder: nothing changes here", under=f"{stem}│"),
        Line(f"{stem}│"),
        Line(f"{stem}├── [S]".ljust(beside), "starting point: your way back", under=f"{stem}│"),
        Line(f"{stem}│"),
        Line(f"{stem}└──○──○──○".ljust(beside), "the try-out: a folder next to yours", under=stem),
    ]
