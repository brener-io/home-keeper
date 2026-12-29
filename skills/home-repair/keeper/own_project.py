"""
Keeps who tries home-keeper in its own project from changing the hooks of everybody at work there.
"""

from __future__ import annotations

from pathlib import Path

from keeper.errors import SetupError
from keeper.git import is_added_worktree
from keeper.settings import STARTER
from keeper.version import find_link

SOURCE = "skills/home-repair"  # where home-keeper is made


def is_own_project(root: Path) -> bool:
    """
    By what is there, because a clone can have any name: the script itself, and links to it in place of a copy.
    """
    has_script = all((root / folder / STARTER.name).is_file() for folder in ("", SOURCE))
    return has_script and bool(find_link(root))


def refuse_in_own_worktree(root: Path) -> None:
    """
    Comes before the first change. All worktrees share one folder of Git hooks, and what is tried can be half-finished.
    """
    if is_added_worktree(root) and is_own_project(root):
        raise SetupError(
            f"nothing was changed in {root}, a worktree of home-keeper's own project. The hooks are for everybody at"
            " work there, so try this in a throwaway project."
        )
