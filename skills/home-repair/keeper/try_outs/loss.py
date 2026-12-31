"""
Finds what would be gone for good with a try-out: work that is in it and nowhere else.
"""

from __future__ import annotations

import os
from contextlib import suppress
from pathlib import Path
from typing import NamedTuple

from keeper.errors import SetupError
from keeper.files import KEPT_PARTS, find_files_of_others
from keeper.git import find_changed_files, find_commit, find_root, find_shared_git_folder, git, split_names
from keeper.settings import WORK
from keeper.try_out_place import TryOut, is_same_folder
from keeper.try_outs.kept import (
    find_lasting_places,
    find_part_as_new_commit,
    find_where_it_is,
    is_starting_point_needed,
)
from keeper.wording import count_as

EVERYTHING = "everything in that folder, because Git can't say what changed in it"
SUBMODULE = "160000"  # how Git writes down that another project is there


class Loss(NamedTuple):
    what: str
    names: list[str]


def find_losses(root: Path, one: TryOut) -> list[Loss]:
    """
    The work that is hardest to miss comes first.
    """
    alone = find_lone_commits(root, one)
    commits = [Loss(f"{count_as(len(alone), 'commit')} that no other branch or folder has", alone)] if alone else []
    return [*commits, *find_unsaved(root, one)]


def find_lone_commits(root: Path, one: TryOut) -> list[str]:
    """
    Of its branches, its mark and its folder. All but the setup, which home-keeper makes again. A stash doesn't count as
    another place, because it goes at the next word of the person. What is surely in another branch isn't lost, also
    when it went in as one new commit.
    """
    listed = os.fsdecode(git(root, "worktree", "list", "--porcelain")).split("\n\n")
    inside, elsewhere = [], []
    for lines in (block.split("\n") for block in listed):
        heads = [line[len("HEAD ") :] for line in lines if line.startswith("HEAD ")]
        heads = [head for head in heads if head.strip("0")]  # which is what Git gives for a branch without a commit
        folder = Path(lines[0][len("worktree ") :])
        (inside if is_same_folder(folder, one.folder) else elsewhere).extend(heads)
    parts = [commit for ref in (one.branch_ref, one.starting_ref, one.mark) if (commit := find_commit(root, ref))]
    but = ["--not", f"--exclude={one.branch}", f"--exclude={one.starting_point}", "--branches", "--tags", "--remotes"]
    if find_where_it_is(root, one):
        but += [one.branch_ref]
    elif one.setup and (part := find_part_as_new_commit(root, one)):
        but += [part.commit]
    but += [one.starting_ref] if is_starting_point_needed(root, one) else []  # which then stays
    commits = read_commits(root, (), [*parts, *inside, *but, *elsewhere])
    return [said for commit, said in commits if commit != one.setup]


def find_last_commit_that_goes(root: Path, one: TryOut) -> str:
    """
    That of its branch, also when all that it made is in another one by its text. Empty when Git's history has it there,
    and when it holds only the setup.
    """
    last = find_commit(root, one.branch_ref)
    return "" if last in ("", one.setup) or find_lasting_places(root, one, last) else last


def find_unsaved(root: Path, one: TryOut) -> list[Loss]:
    """
    What it has besides the commits of the project itself.
    """
    in_parts = find_commits_in_submodules(root, one.folder)
    what = "commits of a submodule, which its Git server doesn't have"
    return [*([Loss(what, in_parts)] if in_parts else []), *find_unsaved_files(one.folder)]


def find_unsaved_files(folder: Path) -> list[Loss]:
    if not folder.exists():
        return []
    try:
        if has_lost_git(folder):
            return [Loss(EVERYTHING, [])] if any(folder.iterdir()) else []
        changed, ignored = (
            [path for path in paths if not f"{path}/".startswith(f"{WORK}/")] for paths in find_files(folder)
        )
        kept = [
            f"{WORK}/{part}/{file.name}" for part in KEPT_PARTS for file in sorted((folder / WORK / part).glob("*"))
        ]
        others = [path.relative_to(folder).as_posix() for path in find_files_of_others(folder)]
    except (OSError, SetupError):
        return [Loss(EVERYTHING, [])]
    found = (
        (f"{count_as(len(others), 'path')} that home-keeper didn't put in {WORK}", others),
        (f"{count_as(len(kept), 'file')} that home-keeper kept there itself", kept),
        (f"{count_as(len(changed), 'file')} with changes that aren't committed", changed),
        (f"{count_as(len(ignored), 'path')} that Git ignores", ignored),
    )
    return [Loss(what, names) for what, names in found if names]


def has_lost_git(folder: Path) -> bool:
    """
    Its own link to Git is gone or leads nowhere. Git can then answer about another project around it.
    """
    try:
        return not is_same_folder(find_root(folder), folder)
    except SetupError:
        return True


def find_files(folder: Path) -> tuple[list[str], list[str]]:
    """
    Those that changed and those that Git ignores, also in the submodules.
    """
    listing = ("ls-files", "--others", "--ignored", "--exclude-standard", "--directory", "-z")
    changed = {*find_changed_files(folder), *find_overlooked_files(folder)}
    ignored = {*split_names(git(folder, *listing))}
    for part in find_submodules(folder):
        for all_of_them, more in zip((changed, ignored), find_files(folder / part)):
            all_of_them.update(f"{part}/{name}" for name in more)
    return sorted(changed), sorted(ignored)


def find_overlooked_files(folder: Path) -> list[str]:
    """
    Files that changed, while Git was told not to look at them.
    """
    held = {}
    for entry in split_names(git(folder, "ls-files", "-v", "--stage", "-z")):
        about, path = entry.split("\t", 1)
        tag, mode, blob, _ = about.split()
        # A small letter or an S. Where Git shows only a part of a project, the rest has it too, and isn't there.
        if (tag.islower() or tag == "S") and mode != SUBMODULE and os.path.lexists(folder / path):
            held[path] = blob
    # Git can't be asked about a link or a name with a line end in it, so such a one counts as changed.
    asked = [
        path for path in held if "\n" not in path and (folder / path).is_file() and not (folder / path).is_symlink()
    ]
    names = "".join(f"{path}\n" for path in asked)
    now = git(folder, "hash-object", "--stdin-paths", stdin=os.fsencode(names)).decode().split() if asked else []
    same = {path for path, blob in zip(asked, now) if held[path] == blob}
    return [path for path in held if path not in same]


def find_submodules(folder: Path) -> list[str]:
    entries = (entry.split("\t", 1) for entry in split_names(git(folder, "ls-files", "--stage", "-z")))
    paths = [path for about, path in entries if about.startswith(SUBMODULE)]
    return [path for path in paths if os.path.lexists(folder / path / ".git")]


def find_commits_in_submodules(root: Path, folder: Path) -> list[str]:
    """
    Git deletes the whole history of a submodule with the folder, also of one that was taken out of the project since.
    It keeps that history in the project's own Git folder, so it is still there when the folder is gone.
    """
    places = set()
    for link in (find_shared_git_folder(root) / "worktrees").glob("*/gitdir"):
        named = link.parent / os.fsdecode(link.read_bytes()).rstrip("\n")  # which can be a whole path
        if is_same_folder(named.parent, folder):
            heads = (link.parent / "modules").rglob("HEAD")
            places.update(head.parent.resolve() for head in heads if (head.parent / "objects").is_dir())
    # Without an answer from Git, find_unsaved_files says that everything can be lost.
    with suppress(SetupError):
        is_linked = folder.exists() and not has_lost_git(folder)
        for part in find_submodules(folder) if is_linked else ():  # one can have its history in its own folder
            own = os.fsdecode(git(folder / part, "rev-parse", "--absolute-git-dir")).rstrip("\n")
            places.add(Path(own).resolve())
    found = []
    for place in sorted(places):
        name = place.parent.name if place.name == ".git" else place.name
        try:
            # As a folder of Git's own, because the folder with its files can be gone
            commits = read_commits(place, ("--git-dir=.", "--work-tree=."), ["--all", "--not", "--remotes"])
        except SetupError:
            found.append(f"everything in {name}, because Git can't read it")
        else:
            found += [f"{said} (in {name})" for _, said in commits]
    return found


def read_commits(root: Path, options: tuple[str, ...], which: list[str]) -> list[tuple[str, str]]:
    """
    Each with its whole id, and with its short one and its first line for the person.
    """
    shown = ("log", "--no-show-signature", "--no-color", "--format=%H%x00%h %s")
    lines = git(root, *options, *shown, *which, "--").decode(errors="replace").split("\n")
    return [(commit, said) for commit, found, said in (line.partition("\0") for line in lines) if found]
