"""
Writes in the settings of a try-out what the notes were before it, and how its clean-up left them.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from keeper.commit_files import CommitFiles
from keeper.git import find_commit, git
from keeper.note_moves import find_moves
from keeper.paths import is_note
from keeper.settings import CONFIG, HOME
from keeper.try_out import QUIETLY
from keeper.try_out_kept import find_start
from keeper.try_out_place import TryOut


def record_try_out(root: Path, one: TryOut) -> int:
    """
    Before the person's newest work comes in, because from then on a note can hold that too. How many notes there are.
    """
    record = describe_notes(root, one)
    file = one.folder / CONFIG
    settings = json.loads(file.read_text(encoding="utf-8"))
    if settings.get("try_out") != record:
        file.write_bytes(f"{json.dumps({**settings, 'try_out': record}, indent=2)}\n".encode())
        message = "Remember the starting point, and how the clean-up left the notes"
        git(one.folder, *QUIETLY, "commit", "--quiet", "-m", message, "--", CONFIG)
    return len(record["notes"])


def describe_notes(root: Path, one: TryOut) -> dict[str, Any]:
    """
    Only of the notes that are not as they were. Links to a note count too.
    """
    start = find_start(root, one)
    old, new = CommitFiles(root, start), CommitFiles(root, find_commit(root, one.branch_ref))
    paths = (path for path in sorted({*old.ids, *new.ids}) if is_note(path) and not path.startswith(f"{HOME}/"))
    return {
        "starting_commit": start,
        "notes": {path: new.ids.get(path, "") for path in paths if old.ids.get(path) != new.ids.get(path)},
        "moved": dict(sorted(find_moves(old, new).items())),
    }
