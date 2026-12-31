"""
Finds private names in commits that were made already.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from keeper.git import find_empty_tree, git, read_blobs, read_change, split_names
from keeper.privacy.names import Place, PrivateName, find_added_names, find_lines, find_new_names

MOST_AT_ONCE = 500  # files to have in memory


def find_names_in_commits(root: Path, names: list[PrivateName], commits: list[str]) -> dict[int, list[Place]]:
    """
    Map the line of each name to the places where one of these commits adds it, or has it in its message. A name that a
    later commit takes out again still counts, because the older one goes along.
    """
    if not commits:
        return {}
    asked = "".join(f"{commit}\n" for commit in commits).encode()
    shown = ("log", "-z", "--no-walk=unsorted", "--no-show-signature", "--no-color", "--format=%H%x00%P%x00%B")
    fields = git(root, *shown, "--stdin", stdin=asked).decode(errors="replace").split("\0")
    suspects = find_suspects(root, names, asked)
    found: dict[int, list[Place]] = defaultdict(list)
    for commit, parents, message in zip(fields[::3], fields[1::3], fields[2::3]):
        short = f"commit {commit[:10]}"
        added = find_new_names(names, {f"the message of {short}": message})
        if commit in suspects:
            changes = [read_change(root, parent, commit) for parent in parents.split() or [find_empty_tree(root)]]
            for line, places in find_added_names(names, changes).items():
                added.setdefault(line, []).extend(Place(f"{place.path} ({short})", place.line) for place in places)
        for line, places in added.items():
            found[line] += places
    return dict(sorted(found.items()))


def find_suspects(root: Path, names: list[PrivateName], commits: bytes) -> set[str]:
    """
    Those with a name anywhere in a file that they change. A long history is read once for this, in place of a look at
    each commit, which takes far longer.
    """
    listing = ("diff-tree", "--stdin", "-m", "-r", "--root", "--raw", "-z", "--no-renames")
    fields = iter(split_names(git(root, *listing, stdin=commits)))
    changed_in: dict[str, set[str]] = defaultdict(set)  # Git's id of a file to the commits
    suspects: set[str] = set()
    commit = ""
    for field in fields:
        if not field.startswith(":"):
            commit = field.strip()
            continue
        changed_in[field.split()[3]].add(commit)
        if has_a_name(names, next(fields)):
            suspects.add(commit)
    blobs = list(changed_in)
    for start in range(0, len(blobs), MOST_AT_ONCE):
        for blob, text in read_blobs(root, blobs[start : start + MOST_AT_ONCE], "").items():
            if "\0" not in text and has_a_name(names, text):
                suspects |= changed_in[blob]
    return suspects


def has_a_name(names: list[PrivateName], text: str) -> bool:
    return any(find_lines(name, text) for name in names)
