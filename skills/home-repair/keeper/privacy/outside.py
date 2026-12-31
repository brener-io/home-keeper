"""
Files outside the project.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from keeper.agent import find_settings_folders
from keeper.git import find_main_folder, find_worktrees
from keeper.privacy.names import hide_in_a_hook
from keeper.privacy.whose import Whose

OUTSIDE = "outside"  # the kind under which a session keeps that it was told
TEMPORARY = ("/tmp", "/var/tmp", "/var/folders")
# Where Claude Code and Codex have an agent keep its own notes.
KEPT_BY_CLAUDE_CODE, KEPT_BY_CODEX = ("projects", "plans", "agent-memory"), ("memories",)


def find_outside(root: Path, whose: Whose) -> list[str]:
    """
    What this session wrote there with its own tools, as its hooks were told. Nothing there is searched or opened, only
    asked whether it still exists.
    """
    mine = [place for place, sessions in whose.writers.items() if whose.session in sessions]
    if all(root in Path(place).parents for place in mine):
        return []
    temporary = {Path(folder).resolve() for folder in (*TEMPORARY, tempfile.gettempdir())}
    claude, codex = find_settings_folders(os.environ)
    own = [claude / name for name in KEPT_BY_CLAUDE_CODE] + [codex / name for name in KEPT_BY_CODEX]
    fine = [
        find_main_folder(root),
        *find_worktrees(root),
        *(folder for folder in temporary if folder not in root.parents),  # a project can be in one itself
        *(folder.resolve() for folder in own),
    ]
    return [
        place for place in mine if os.path.lexists(place) and not any(folder in Path(place).parents for folder in fine)
    ]


def explain_outside(root: Path, places: list[str]) -> str:
    """
    Without the person's name in their home folder, or a private name anywhere in the path.
    """
    home = str(Path.home().resolve())
    shown = [f"~{place[len(home) :]}" if place.startswith(home + os.sep) else place for place in places]
    return (
        f"home-keeper: you or a helper of yours wrote outside the project in this conversation:"
        f" {hide_in_a_hook(root, ', '.join(shown))}. That comes from what your own tools reported. Nobody looked"
        " there or opened anything. End your reply with one line for the person that names each of them as it is"
        " written here, and ask whether it should stay there, unless they asked for it there. Move or remove nothing"
        " before their answer."
    )
