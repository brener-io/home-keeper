"""
Keeps what somebody changed in the copy in a project, before a new one takes its place.
"""

from __future__ import annotations

from pathlib import Path

from keeper.copies.state import NO_CHANGE, PARTS, Copy, State
from keeper.copies.version import find_own_files
from keeper.errors import SetupError
from keeper.git import find_changed_files, has_a_commit
from keeper.note_files.cleanup import find_days_kept, is_in_last_commit, keep_copy
from keeper.settings import HOME, OWN_COMMAND
from keeper.wording import count_as, name_files

# The modules that copies had before there were versions. Most have another place now, and are ours all the same.
FROM_BEFORE = """
    __init__ agent answers background check cleanup clues commands cost errors event everything exceptions files
    findings git handoff handoff_hooks handoff_place hook hooks install kinds known_reviews marks model
    model_yes names notes open_work outgoing outside paths person private programs pushes read_hooks reading_map
    records reminder review settings shell skills sweep unreviewed whose window wording write_hooks written yes
"""


def keep_changes(root: Path, copy: Copy) -> str:
    """
    What Git doesn't have, and what there is to say about it.
    """
    is_from_before = not copy.version and copy.state != State.NONE
    changed = find_changes_from_before(root) if is_from_before else copy.changed
    changed = [path for path in changed if (root / path).is_file()]
    changed = [path for path in changed if not (has_a_commit(root) and is_in_last_commit(root, path))]
    if not changed:
        return ""
    days = find_days_kept(root)
    if not days:
        raise SetupError(
            f"Commit {name_files(changed)} first, because sweep.keep_cleaned_days is 0 and Git has no copy"
        )
    for path in changed:
        keep_copy(root, path, is_removed=False)
    return (
        f" Git had no copy of {name_files(changed)} as it was, so one is kept for {count_as(days, 'day')}:"
        f" {OWN_COMMAND} undo"
    )


def find_changes_from_before(root: Path) -> list[str]:
    """
    A copy from before there were versions can't say what was changed in it, but Git can. When that copy is in no
    commit, all of it is new to Git, and then only a file by another name than ours is surely somebody's.
    """
    found = {
        path: how
        for path, how in find_changed_files(root).items()
        if path.startswith((PARTS[0], f"{PARTS[1]}/")) and not any(part in NO_CHANGE for part in Path(path).parts)
    }
    is_committed = "A" not in found.get(PARTS[0], "") and "?" not in found.get(PARTS[0], "")
    ours = {f"{HOME}/{path}" for path in find_own_files()} | {f"{PARTS[1]}/{name}.py" for name in FROM_BEFORE.split()}
    return [path for path, how in found.items() if "M" in how or is_committed or path not in ours]
