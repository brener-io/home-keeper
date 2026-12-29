"""
Which notes moved between two commits, also those that were cut so much later that the ends no longer show it.
"""

from __future__ import annotations

from pathlib import Path

from keeper.git import git, split_names

# This command of Git's follows no settings of the person, such as diff.renameLimit. The half of a note has to be the
# same, and it looks at any number of them.
HOW = ("diff-tree", "--stdin", "--no-commit-id", "-r", "-z", "--name-status", "--diff-filter=RD", "-M50%", "-l0")
ONLY_NOTES = (":(top,icase)*.md", ":(top,icase)*.mdx")


def find_moves(root: Path, before: str, after: str) -> dict[str, str]:
    """
    The path that each one had before, by the path that it has now.
    """
    listed = git(root, "rev-list", "--first-parent", "--reverse", "--parents", f"{before}..{after}").decode()
    # A merge is compared with its first parent only, so what came in with it counts as one step.
    steps = [line.split()[:2] for line in listed.splitlines()]
    pairs = "".join(f"{commit} {' '.join(parent)}\n" for commit, *parent in steps if parent)
    moves: dict[str, str] = {}
    fields = iter(split_names(git(root, *HOW, "--", *ONLY_NOTES, stdin=pairs.encode())))
    for how in fields:
        old = next(fields)
        first = moves.pop(old, old)
        if how.startswith("R"):
            moves[next(fields)] = first
    return moves
