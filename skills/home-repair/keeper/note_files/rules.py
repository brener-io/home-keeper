"""
What is wrong with the size, the place and the links of notes, and how to make room in a working file.
"""

from __future__ import annotations

import posixpath
import re
import shlex
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from keeper.files import read_if_there
from keeper.git import Notes, find_commit_on_a_branch, find_main_on_server, git, has_a_commit, read_blobs, split_names
from keeper.paths import is_note
from keeper.settings import LOADED_WITHOUT_A_LINK, is_ignored
from keeper.wording import count_note

Problems = dict[tuple[str, str], tuple[int, str]]  # (rule, path) -> (size, message)


def note_names(output: bytes) -> list[str]:
    return [name for name in split_names(output) if is_note(name)]


def notes_in_last_commit(root: Path) -> Notes:
    if not has_a_commit(root):
        return {}
    return read_blobs(root, note_names(git(root, "ls-tree", "-r", "-z", "--name-only", "HEAD")), "HEAD:")


def notes_staged(root: Path) -> Notes:
    return read_blobs(root, note_names(git(root, "ls-files", "-z", "--cached")), ":")


def notes_on_disk(root: Path) -> Notes:
    listed = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    there = [name for name in set(note_names(listed)) if (root / name).is_file()]
    return {name: text for name in there if (text := read_if_there(root / name)) is not None}


def last_changes(root: Path) -> dict[str, str]:
    """
    The day each note last changed. A note with changes git does not hold is left out.
    """
    if not has_a_commit(root):
        return {}
    days: dict[str, str] = {}
    day = ""
    # Asking for notes only means every other word git prints is a day.
    log = git(root, "log", "-z", "--format=%cs", "--name-only", "--", ":(icase)*.md", ":(icase)*.mdx")
    for word in log.decode(errors="surrogateescape").split("\0"):
        word = word.strip("\n")
        if is_note(word):
            days.setdefault(word, day)
        elif word:
            day = word
    unsaved = git(root, "diff", "-z", "--name-only", "HEAD")
    return {path: day for path, day in days.items() if path not in note_names(unsaved)}


# A link's target, or a path in backticks, may hold any letters. A plain path ends at the first unusual one. It keeps
# the ~ or the <project> that it starts with, because that is another folder than the root of this one.
MARKED_PATH = re.compile(r"\]\(<([^>\n]+)>|\]\(([^)\s]+)|`([^`\n]+)`")
PLAIN_PATH = re.compile(r"(?:(?:~|<[^<>\s]+>)(?=/))?[\w./%-]+")


def without_ignored(notes: Notes, config: dict[str, Any]) -> Notes:
    return {path: text for path, text in notes.items() if not is_ignored(path, config)}


def find_paths(text: str) -> set[str]:
    """
    Every note or folder the text names.
    """
    marked = {name.split("#")[0] for groups in MARKED_PATH.findall(text) for name in groups}
    paths = {unquote(found.rstrip(".")) for found in marked.union(PLAIN_PATH.findall(text))}
    return {path for path in paths if is_note(path) or (path.endswith("/") and path.strip("./"))}


def find_links(notes: Notes) -> dict[str, set[str]]:
    """
    Map every note or folder that is mentioned to the notes that mention it.
    """
    links: dict[str, set[str]] = {}
    for source, text in notes.items():
        for word in find_paths(text):
            for base in (posixpath.dirname(source), ""):
                target = posixpath.normpath(posixpath.join(base, word.lstrip("/")))
                links.setdefault(target, set()).add(source)
    return links


def find_sources(path: str, links: dict[str, set[str]]) -> set[str]:
    """
    The other notes that link to this one, or to its folder.
    """
    return (links.get(path, set()) | links.get(posixpath.dirname(path), set())) - {path}


def find_limit(path: str, config: dict[str, Any]) -> int | None:
    return next((limit for pattern, limit in config["limits"].items() if fnmatchcase(path, pattern)), None)


def find_problems(notes: Notes, config: dict[str, Any]) -> Problems:
    notes = without_ignored(notes, config)
    links = find_links(notes)
    problems: Problems = {}
    for path, text in sorted(notes.items()):
        size = count_note(text)
        limit = find_limit(path, config)
        if limit is not None and size > limit:
            problems["size", path] = (
                size,
                f"{path} is {size} words, limit {limit}. Cut what is finished or no longer true.",
            )

        folder, name = posixpath.split(path)
        if not folder:
            if name not in config["root_allow"]:
                problems["root", path] = (0, f"{path} is not on the list of notes allowed in the root folder.")
        elif name not in LOADED_WITHOUT_A_LINK and not find_sources(path, links):
            problems["unlinked", path] = (
                0,
                f"{path}: no other note links to it, so nobody will read it. Link it or delete it.",
            )
    return problems


def split_new_from_old(now: Problems, before: Problems) -> tuple[list[str], list[str]]:
    """
    Separate problems that are new or worse from those that were already there.
    """
    new: list[str] = []
    old: list[str] = []
    for key, (size, message) in now.items():
        worse = key not in before or size > before[key][0]
        (new if worse else old).append(message)
    return new, old


def find_refused(now: Problems, new: list[str], config: dict[str, Any]) -> list[str]:
    """
    The new problems that stop a commit. A full working file never does: making room can need a commit and a push first.
    """
    if config["mode"] != "block":
        return []
    full = [now["size", path][1] for path in config["working_files"] if ("size", path) in now]
    return [message for message in new if message not in full]


def explain_working_files(root: Path, problems: Problems, config: dict[str, Any]) -> Problems:
    """
    Tell the agent how to make room in a file it may tidy, in place of only saying that it is too long.
    """
    explained = dict(problems)
    for path in config["working_files"]:
        if ("size", path) in problems:
            size, _ = problems["size", path]
            limit = find_limit(path, config)
            explained["size", path] = (size, f"{path} is {size} words, limit {limit}. {how_to_make_room(root, path)}")
    return explained


def how_to_make_room(root: Path, path: str) -> str:
    online = bool(git(root, "remote"))
    copy = find_main_on_server(root) if online else find_commit_on_a_branch(root)
    if copy is None or path not in read_blobs(root, [path], f"{copy}:"):
        place = "on the main branch of the Git server" if online else "committed on a branch"
        return f"Its finished entries stay until they are {place}. Tell the person."
    name = shlex.quote(path)
    newest = (
        f" First run `git fetch {copy.split('/')[0]}`. If that fails, take nothing out."
        f" If `git log --oneline HEAD..{copy} -- {name}` shows anything, bring that in before you go on."
    )
    return (
        "The person agreed that you take finished entries out of it to make room."
        f" Run these commands in {root}.{newest if online else ''}"
        f" Take out only what `git show {shlex.quote(f'{copy}:{path}')}` holds too, because that copy is kept."
        " Leave an entry and ask the person if it is open, unclear or private,"
        " or says something that still matters and is written nowhere else."
        f" Another session may write here too: run `git hash-object {name}` before you read the file,"
        " and again just before you write. Stop if the two differ."
        " Then tell the person in one line what you took out and which command shows it,"
        " with the number of the commit in it, because a branch moves on."
    )
