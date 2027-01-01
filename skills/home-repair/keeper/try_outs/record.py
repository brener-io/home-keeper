"""
Writes in the settings of a try-out what the notes were before it, and how its clean-up left them.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from keeper.errors import SetupError
from keeper.git import QUIETLY, find_commit, git
from keeper.note_files.commit_files import CommitFiles
from keeper.note_files.moves import find_moves
from keeper.note_files.splits import Splits, spell_as_there
from keeper.paths import is_note
from keeper.settings import CONFIG, HOME
from keeper.try_out_place import TryOut
from keeper.try_outs.kept import find_start, read_what_is_remembered
from keeper.try_outs.numbers import read_edits
from keeper.try_outs.splits import find_splits


def record_try_out(root: Path, one: TryOut) -> None:
    """
    First before the person's newest work comes in, because from then on a note can hold that too. And again after each
    correction in the try-out.
    """
    # An older version refuses a setting that it doesn't know, so without a split there is none
    record = {name: value for name, value in describe_notes(root, one).items() if value or name != "split"}
    file = one.folder / CONFIG
    settings = json.loads(file.read_text(encoding="utf-8"))
    if settings.get("try_out") != record:
        file.write_bytes(f"{json.dumps({**settings, 'try_out': record}, indent=2)}\n".encode())
        message = "Remember the starting point, and how the clean-up left the notes"
        git(one.folder, *QUIETLY, "commit", "--quiet", "-m", message, "--", CONFIG)


def is_up_to_date(root: Path, one: TryOut) -> bool:
    return describe_notes(root, one) == read_what_is_remembered(root, one)


def describe_notes(root: Path, one: TryOut) -> dict[str, Any]:
    """
    Only of the notes that are not as they were. Links to a note count too.
    """
    start = find_start(root, one)
    old, new = CommitFiles(root, start), CommitFiles(root, find_commit(root, one.branch_ref))
    known = read_what_is_remembered(root, one)
    left = read_ids_as_left(root, one, new, bool(known["starting_commit"]))
    notes = {
        path: left.get(path, "")
        for path in sorted({*old.ids, *left})
        if is_of_the_project(path) and old.ids.get(path, "") != left.get(path, "")
    }
    # The plan goes with the folder of the try-out, so what was split has to be in here
    splits = keep_what_was_made({**known["split"], **spell_as_there(find_splits(root, one), old, new)}, notes)
    parts = {path for to in splits.values() for path in to}
    moved: dict[str, str] = {}
    # One that is known can have changed too much by now to be found again. Some that are found are the person's own.
    for path, first in (*known["moved"].items(), *find_moves(old, new, splits).items()):
        if path in parts or first in splits:
            continue
        if notes.get(path) and first in notes and path not in moved and first not in moved.values():
            moved[path] = first
    return {"starting_commit": start, "notes": notes, "moved": dict(sorted(moved.items())), "split": splits}


def keep_what_was_made(splits: Splits, notes: dict[str, str]) -> Splits:
    """
    The new notes that the clean-up left. None of them is there once the split was taken out again.
    """
    made = {note: [path for path in to if notes.get(path)] for note, to in sorted(splits.items())}
    return {note: to for note, to in made.items() if to}


def is_of_the_project(path: str) -> bool:
    return is_note(path) and not path.startswith(f"{HOME}/")


def read_ids_as_left(root: Path, one: TryOut, new: CommitFiles, is_known: bool) -> dict[str, str]:
    """
    Git's id of each file as the clean-up left it. Once the person's work was merged, that is how it was before, with
    what the clean-up did later to notes without a change of the person in them. A later commit that touches one with
    such a change can put the person's words in any other note, so nothing in that commit counts. And when nothing was
    known before the merge, somebody did it by hand.
    """
    shown = ("rev-list", "--first-parent", "--reverse", "--parents", f"{one.setup}..{one.branch_ref}")
    steps = [line.split() for line in git(root, *shown).decode().splitlines()]
    merges = [place for place, (_, *parents) in enumerate(steps) if len(parents) > 1]
    if not merges:
        return new.ids
    before = steps[merges[0]][1]
    ids = {**CommitFiles(root, before).ids}
    later = [commit for commit, *parents in steps[merges[0] :] if len(parents) == 1]
    for commit in later:
        edits = {path: edit for path, edit in read_edits(root, commit).items() if is_of_the_project(path)}
        theirs = [path for path, edit in edits.items() if ids.get(path, "") != edit.before]
        if theirs and not is_known:
            raise SetupError(
                f"{theirs[0]} was changed in the try-out after your own work was merged into it by hand. So nobody can "
                "tell any more how the clean-up itself left it, and the way back needs that. Nothing was changed. "
                f"Take that merge out first, in {one.folder}: git reset --hard {before[:12]}, and then "
                f"git cherry-pick {' '.join(one_more[:12] for one_more in later)}. Your newest work then comes in "
                "by itself, with the same command as now."
            )
        if not theirs:
            ids.update({path: edit.after for path, edit in edits.items()})
    return ids
