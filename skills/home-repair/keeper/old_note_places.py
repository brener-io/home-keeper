"""
What is in the place of a note now, and whether that is the same as a text in Git.
"""

from __future__ import annotations

import os
import unicodedata
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

from keeper.copies.install import take_keep_out
from keeper.errors import SetupError
from keeper.git import find_shared_git_folder, git, read_contents
from keeper.settings import LOADED_WITHOUT_A_LINK

NOTHING, FILE, LINK, CLOSED = "nothing", "file", "link", "closed"


class Found(NamedTuple):
    kind: str
    content: bytes = b""  # of a link only the path in it, as Git has it
    why: str = ""  # nothing can be put here


def look_at(root: Path, path: str) -> Found:
    file = root / path
    try:
        why = find_what_closes(root, path)
        if why:
            return Found(CLOSED, why=why)
        if file.is_symlink():
            return Found(LINK, os.fsencode(os.readlink(file)))
        if file.is_file():
            return Found(FILE, file.read_bytes())
        return Found(CLOSED, why=f"{path} is a folder now") if file.exists() else Found(NOTHING)
    except OSError as problem:
        return Found(CLOSED, why=f"{path} can't be read: {problem.strerror}")


def has_new_words(root: Path, path: str, seen: Found) -> bool:
    """
    Whether something is there now that wasn't when it was looked at. The line that home-keeper takes out of the rules
    in between is no difference.
    """
    now = look_at(root, path)
    if now.kind == NOTHING or now == seen:
        return False
    is_rules = path in LOADED_WITHOUT_A_LINK and now.kind == seen.kind == FILE
    return not (is_rules and now.content == take_line_out(seen.content))


def find_what_closes(root: Path, path: str) -> str:
    """
    Why a file with this path isn't one of this project, or can't be made. Of a link to a folder nobody can tell where
    it leads by the time that something is written.
    """
    folder = root
    for step in path.split("/")[:-1]:
        folder /= step
        name = folder.relative_to(root).as_posix()
        if folder.is_symlink():
            return f"{name} is a link now"
        if not folder.exists():
            return ""
        if not folder.is_dir():
            return f"{name} is a file now"
        if os.path.lexists(folder / ".git") or os.path.samefile(folder, find_shared_git_folder(root)):
            return f"{name} belongs to another project"
    return ""


def is_same(root: Path, path: str, found: Found, blob: str) -> bool:
    """
    Whether Git would keep it under this id, with the filters and the line ends of this project.
    """
    return bool(blob) and found.kind in (FILE, LINK) and any(blob == now for now in find_ids(root, path, found))


def is_same_but_for_own_line(root: Path, path: str, found: Found, blob: str) -> bool:
    """
    Also when one of the two lacks the line that home-keeper adds to the rules for agents. Setup adds it, and taking
    home-keeper out takes it away.
    """
    if is_same(root, path, found, blob):
        return True
    if not blob or found.kind != FILE or path not in LOADED_WITHOUT_A_LINK:
        return False
    text = read_contents(root, [blob], "").get(blob)
    if text is None:
        return False
    without = git(root, "hash-object", "--stdin", stdin=take_line_out(text)).decode().strip()
    return is_same(root, path, found, without)


def find_ids(root: Path, path: str, found: Found) -> Iterator[str]:
    """
    One after the other, because the first is nearly always the one. As it is comes second: Git leaves some line ends
    alone in a file that it has already, and doesn't say so when it is asked like this.
    """
    contents = [found.content]
    if found.kind == FILE and path in LOADED_WITHOUT_A_LINK:
        contents.append(take_line_out(found.content))
    for content in dict.fromkeys(contents):
        for how in ([f"--path={path}"], []) if found.kind == FILE else ([],):
            try:
                yield git(root, "hash-object", "--stdin", *how, stdin=content).decode().strip()
            except SetupError:  # a filter of the project that isn't on this computer
                continue


def take_line_out(content: bytes) -> bytes:
    return take_keep_out(content.decode(errors="surrogateescape")).encode(errors="surrogateescape")


def is_other_spelling(root: Path, path: str, other: str) -> bool:
    """
    Two paths of one file, on a disk that takes capitals and small letters for the same.
    """
    if path == other or spell(path).casefold() != spell(other).casefold():
        return False
    try:
        return os.path.samestat((root / path).lstat(), (root / other).lstat())
    except OSError:
        return False


def has_this_name(root: Path, path: str) -> bool:
    """
    As the disk spells it.
    """
    file = root / path
    return spell(file.name) in map(spell, os.listdir(file.parent))


def spell(name: str) -> str:
    """
    One way to write an accent, because a disk can have another way than Git.
    """
    return unicodedata.normalize("NFC", name)


def stands_in_its_place(root: Path, path: str, other: str) -> bool:
    """
    The other one is there now, and has to go before this path can be filled.
    """
    return (
        is_other_spelling(root, path, other) or is_file_in_the_way(root, path, other) or holds_only(root, path, other)
    )


def is_file_in_the_way(root: Path, path: str, other: str) -> bool:
    """
    The other one is a file where this path needs a folder.
    """
    file = root / other
    return path.startswith(f"{other}/") and (file.is_symlink() or file.is_file())


def holds_only(root: Path, path: str, other: str) -> bool:
    """
    This path is a folder now, with nothing in it but the other one. An empty folder counts too: it would stay there.
    """
    if not other.startswith(f"{path}/") or (root / path).is_symlink() or not (root / path).is_dir():
        return False
    return set((root / path).rglob("*")) - set((root / other).parents) == {root / other}
