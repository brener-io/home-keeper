"""
Writes in the settings of a try-out what the notes were before it, and how its clean-up left them.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from keeper.commit_files import CommitFiles
from keeper.errors import SetupError
from keeper.git import find_commit, git
from keeper.note_moves import find_moves
from keeper.paths import is_note
from keeper.settings import CONFIG, HOME
from keeper.try_out import QUIETLY
from keeper.try_out_kept import find_start
from keeper.try_out_numbers import read_edits
from keeper.try_out_place import TryOut


def record_try_out(root: Path, one: TryOut) -> None:
    """
    Before the person's newest work comes in, because from then on a note can hold that too.
    """
    record = describe_notes(root, one)
    file = one.folder / CONFIG
    settings = json.loads(file.read_text(encoding="utf-8"))
    if settings.get("try_out") != record:
        file.write_bytes(f"{json.dumps({**settings, 'try_out': record}, indent=2)}\n".encode())
        message = "Remember the starting point, and how the clean-up left the notes"
        git(one.folder, *QUIETLY, "commit", "--quiet", "-m", message, "--", CONFIG)


def describe_notes(root: Path, one: TryOut) -> dict[str, Any]:
    """
    Only of the notes that are not as they were. Links to a note count too.
    """
    start = find_start(root, one)
    old, new = CommitFiles(root, start), CommitFiles(root, find_commit(root, one.branch_ref))
    left = read_ids_as_left(root, one, new)
    paths = (path for path in sorted({*old.ids, *left}) if is_note(path) and not path.startswith(f"{HOME}/"))
    notes = {path: left.get(path, "") for path in paths if old.ids.get(path, "") != left.get(path, "")}
    moves = sorted(find_moves(old, new).items())  # of which some can be the person's own
    return {
        "starting_commit": start,
        "notes": notes,
        "moved": {path: first for path, first in moves if path in notes and first in notes},
    }


def read_ids_as_left(root: Path, one: TryOut, new: CommitFiles) -> dict[str, str]:
    """
    Git's id of each file as the clean-up left it. Did somebody merge the person's work by hand? Then that is how it was
    before that merge, with what the clean-up did later to files without a change of the person in them.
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
        for path, edit in read_edits(root, commit).items():
            if is_note(path) and ids.get(path, "") != edit.before:
                raise SetupError(
                    f"{path} was changed in the try-out after your own work was merged into it by hand. So nobody can "
                    "tell any more how the clean-up itself left it, and the way back needs that. Nothing was changed. "
                    f"Take that merge out first, in {one.folder}: git reset --hard {before[:12]}, and then "
                    f"git cherry-pick {' '.join(one_more[:12] for one_more in later)}. Your newest work then comes in "
                    "by itself, with the same command as now."
                )
            ids[path] = edit.after
    return ids
