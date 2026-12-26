#!/usr/bin/env python3
"""
home-keeper: stops a repo's markdown and agent files from bloating.

  home_keeper.py check             everything on disk, old problems included
  home_keeper.py list              every note: size, last change, links to it, rules it breaks
  home_keeper.py check --staged    only what this commit makes worse, and new exceptions (git pre-commit)
  home_keeper.py check --message FILE   private names in a commit message (git commit-msg)
  home_keeper.py fine LINE         the person said that the name on this line of their list is fine here
  home_keeper.py hook              the file an agent just saved (Claude Code PostToolUse)
  home_keeper.py install REPO      copy into REPO, in warn mode; run again to update

Every rule compares with the last commit: a problem that was already there is
listed but never refused, unless it gets worse. Needs Python 3.9 and git.
"""

from __future__ import annotations

import argparse
import json
import os
import posixpath
import re
import shlex
import shutil
import subprocess
import sys
from collections import Counter
from fnmatch import fnmatchcase
from functools import cache
from pathlib import Path
from typing import Any, NamedTuple
from urllib.parse import unquote

HOME = ".home-keeper"
CONFIG = f"{HOME}/config.json"
DEFAULTS: dict[str, Any] = {
    "mode": "warn",
    "limits": {"AGENTS.md": 800, "CLAUDE.md": 800, "STATUS.md": 700},
    "root_allow": ["AGENTS.md", "CLAUDE.md", "STATUS.md", "README.md", "ARCHITECTURE.md", "GLOSSARY.md"],
    "ignore": [".claude/*", ".agents/*", ".github/*", "node_modules/*"],
    "working_files": [],  # where the agent may take finished entries out by itself, once the person agreed
    "rules": {"on_save": True, "on_commit": True, "names": False},
    "setup": {"done": False, "skill_sets": []},
}
GROUPS = ("rules", "setup")  # a setting left out of one of these keeps its default
MODES = ("off", "warn", "block")  # loosest first
LOADED_WITHOUT_A_LINK = ("AGENTS.md", "CLAUDE.md")  # agents read these in any folder
PRE_COMMIT = f"""#!/bin/sh
# home-keeper
[ -f {HOME}/home_keeper.py ] || exit 0
exec python3 {HOME}/home_keeper.py check --staged
"""
# For a hook somebody else wrote. A branch without home-keeper can still commit.
ADD_TO_HOOK = f"[ ! -f {HOME}/home_keeper.py ] || python3 {HOME}/home_keeper.py check --staged || exit 1"
# Git shows the commit message only to this hook. A branch with an older copy of the script, or none, can still commit.
COMMIT_MSG = f"""#!/bin/sh
# home-keeper
grep -qs -- --message {HOME}/home_keeper.py || exit 0
exec python3 {HOME}/home_keeper.py check --message "$1"
"""
ADD_TO_MESSAGE_HOOK = (
    f'! grep -qs -- --message {HOME}/home_keeper.py || python3 {HOME}/home_keeper.py check --message "$1" || exit 1'
)
NAMES_SETTING = "home-keeper.names"  # in Git's own settings: where the list of private names is
KEEP_OUT = "Only write down what this project needs. Leave out personal details and other projects, and ask if unsure."

Notes = dict[str, str]  # path -> text
Problems = dict[tuple[str, str], tuple[int, str]]  # (rule, path) -> (size, message)


class SetupError(Exception):
    """
    Something is wrong with the setup, not with the notes.
    """


def git(root: Path | str, *args: str, stdin: bytes | None = None) -> bytes:
    done = subprocess.run(
        ["git", "-C", str(root), *args],
        input=stdin,
        capture_output=True,
        check=False,
    )
    if done.returncode:
        raise SetupError(done.stderr.decode(errors="replace").strip())
    return done.stdout


def find_root(folder: Path | str) -> Path:
    return Path(git(folder, "rev-parse", "--show-toplevel").decode().rstrip("\n"))


def load_config(root: Path) -> dict[str, Any]:
    path = root / CONFIG
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise SetupError(f"No {CONFIG} here. Set it up with: home_keeper.py install {root}") from None
    except ValueError as error:
        raise SetupError(f"{path} is not valid text: {error}") from None
    return parse_config(text, path)


def parse_config(text: str, path: Path) -> dict[str, Any]:
    try:
        config = json.loads(text)
    except ValueError as error:
        raise SetupError(f"{path} is not valid JSON: {error}") from None
    if not isinstance(config, dict):
        raise SetupError(f"{path} must hold one JSON object")
    unknown = set(config) - set(DEFAULTS)
    if unknown:
        raise SetupError(f"{path}: unknown setting {', '.join(sorted(unknown))}")
    config = {**DEFAULTS, **config}
    for group in GROUPS:
        config[group] = read_group(path, group, config[group])
    if config["mode"] not in MODES:
        raise SetupError(f"{path}: mode must be one of {', '.join(MODES)}")
    limits = config["limits"]
    if not isinstance(limits, dict) or not all(type(limit) is int for limit in limits.values()):
        raise SetupError(f"{path}: limits must give each file a whole number of words")
    for name in ("root_allow", "ignore", "working_files"):
        if not isinstance(config[name], list):
            raise SetupError(f"{path}: {name} must be a list")
    rules_files = [name for name in config["working_files"] if posixpath.basename(str(name)) in LOADED_WITHOUT_A_LINK]
    if rules_files:
        raise SetupError(f"{path}: working_files can't hold rules for agents: {', '.join(rules_files)}")
    return config


def read_group(path: Path, group: str, given: object) -> dict[str, Any]:
    defaults = DEFAULTS[group]
    if not isinstance(given, dict):
        raise SetupError(f"{path}: {group} must hold {' and '.join(defaults)}")
    unknown = set(given) - set(defaults)
    if unknown:
        raise SetupError(f"{path}: unknown setting {', '.join(f'{group}.{name}' for name in sorted(unknown))}")
    for name, value in given.items():
        if type(value) is not type(defaults[name]):
            kind = "a list" if isinstance(defaults[name], list) else "true or false"
            raise SetupError(f"{path}: {group}.{name} must be {kind}")
    return {**defaults, **given}


# Reading the notes


def is_note(path: str) -> bool:
    return path.lower().endswith((".md", ".mdx"))


def split_names(output: bytes) -> list[str]:
    return output.decode(errors="surrogateescape").split("\0")[:-1]


def note_names(output: bytes) -> list[str]:
    return [name for name in split_names(output) if is_note(name)]


def read_blobs(root: Path, paths: list[str], prefix: str) -> Notes:
    """
    Read many files from git in one go. The prefix is "HEAD:", or ":" for what is staged.
    """
    if not paths:
        return {}
    asked = "".join(f"{prefix}{path}\n" for path in paths).encode(errors="surrogateescape")
    data = git(root, "cat-file", "--batch", stdin=asked)
    notes: Notes = {}
    at = 0
    for path in paths:
        end = data.index(b"\n", at)
        header = data[at:end].split()
        at = end + 1
        if header[-1] == b"missing":
            continue
        size = int(header[-1])
        notes[path] = data[at : at + size].decode(errors="replace")
        at += size + 1
    return notes


def has_a_commit(root: Path) -> bool:
    try:
        git(root, "rev-parse", "--verify", "--quiet", "HEAD")
    except SetupError:
        return False
    return True


def notes_in_last_commit(root: Path) -> Notes:
    if not has_a_commit(root):
        return {}
    return read_blobs(root, note_names(git(root, "ls-tree", "-r", "-z", "--name-only", "HEAD")), "HEAD:")


def notes_staged(root: Path) -> Notes:
    return read_blobs(root, note_names(git(root, "ls-files", "-z", "--cached")), ":")


def notes_on_disk(root: Path) -> Notes:
    listed = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    return {name: read_as_git_does(root / name) for name in set(note_names(listed)) if (root / name).is_file()}


def read_as_git_does(path: Path) -> str:
    """
    For a symbolic link, git holds only the name of the file it points to.
    """
    if path.is_symlink():
        return os.readlink(path)
    return path.read_text(encoding="utf-8", errors="replace")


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


# The first three rules, about notes

# A link's target, or a path in backticks, may hold any letters. A plain path ends at the first unusual one.
MARKED_PATH = re.compile(r"\]\(<([^>\n]+)>|\]\(([^)\s]+)|`([^`\n]+)`")
PLAIN_PATH = re.compile(r"[\w./%-]+")

# What may stand between the words of a private name: blue-heron, blue_heron, blue.heron.
SEPARATOR = r"[\s._\-\u2010-\u2015]"
SEPARATORS = re.compile(f"{SEPARATOR}+")
LONG_NAME = 6  # letters
MOST_PLACES = 10  # to show for each name


def is_ignored(path: str, config: dict[str, Any]) -> bool:
    return any(fnmatchcase(path, pattern) for pattern in config["ignore"])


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
        size = len(text.split())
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


def is_on(config: dict[str, Any], moment: str) -> bool:
    return config["mode"] != "off" and config["rules"][moment]


# Working files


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


def find_main_on_server(root: Path) -> str | None:
    """
    The Git server's main branch as last seen here, such as origin/main. Other branches get deleted after a merge.
    """
    lines = git(root, "for-each-ref", "--format=%(refname) %(symref)", "refs/remotes").decode().splitlines()
    points_to = dict(line.split(" ", 1) for line in lines)
    remotes = git(root, "remote").decode().split()
    for remote in sorted(remotes, key=lambda name: name != "origin"):
        folder = f"refs/remotes/{remote}"
        for branch in (points_to.get(f"{folder}/HEAD"), f"{folder}/main", f"{folder}/master"):
            if branch in points_to:
                return branch.removeprefix("refs/remotes/")
    return None


def find_commit_on_a_branch(root: Path) -> str | None:
    if not has_a_commit(root) or not git(root, "for-each-ref", "--contains", "HEAD", "refs/heads"):
        return None
    return git(root, "rev-parse", "--short=12", "HEAD").decode().strip()


# Private names


class Name(NamedTuple):
    """
    One entry in the person's list. Messages give its line there, never the name.
    """

    line: int
    squashed: str
    pattern: re.Pattern[str]
    is_fine: bool  # the person said that this project may mention it


class Place(NamedTuple):
    path: str
    line: int  # 0 for the name of the file or folder itself


class Side(NamedTuple):
    """
    What a commit changes, either as it was or as it will be.
    """

    texts: Notes
    paths: set[str]


@cache
def squash(text: str) -> str:
    return SEPARATORS.sub("", text.lower())


def make_pattern(name: str) -> re.Pattern[str]:
    """
    A long name is found however it is spaced, and as a part of a name in code. A short one only as a word of its own,
    or "Ana" would turn up in "an a-z list".
    """
    gap = f"{SEPARATOR}*"
    letters = SEPARATORS.sub("", name)
    if len(letters) < LONG_NAME:
        words = (re.escape(word) for word in SEPARATORS.split(name) if word)
        return re.compile(rf"(?<![^\W_]){gap.join(words)}(?![^\W_])", re.IGNORECASE)
    first, last = (r"\d" if letter.isdigit() else r"[^\W\d_]" for letter in (letters[0], letters[-1]))
    new_word = r"(?-i:(?<=[a-z\d])(?=[A-Z]))"  # where blueHeron starts its second word
    spaced = gap.join(map(re.escape, letters))
    return re.compile(rf"(?:(?<!{first})|{new_word}){spaced}(?:(?!{last})|{new_word})", re.IGNORECASE)


def find_list(root: Path) -> Path:
    """
    The place is kept in Git's own settings on this computer, so it is never part of a project.
    """
    return Path(git(root, "config", "--type=path", "--get", NAMES_SETTING).decode().rstrip("\n"))


def read_names(root: Path) -> list[Name]:
    """
    Read the list: one name on each line, then a colon and the projects where it is fine. None if there is no list.
    """
    try:
        lines = find_list(root).read_text(encoding="utf-8").splitlines()
    except (SetupError, OSError, ValueError):
        return []
    here = squash(name_project(root))
    names: list[Name] = []
    for number, line in enumerate(lines, 1):
        name, _, projects = line.strip().partition(":")
        if squash(name) and not name.startswith("#"):
            is_fine = bool(here) and here in map(squash, projects.split(","))
            names.append(Name(number, squash(name), make_pattern(name), is_fine))
    return names


def name_project(root: Path) -> str:
    """
    The same in every clone and worktree: owner/repo on the Git server, or else the name of the main folder.
    """
    try:
        address = git(root, "config", "--get", "remote.origin.url").decode().strip()
    except SetupError:
        git_folder = (root / git(root, "rev-parse", "--git-common-dir").decode().rstrip("\n")).resolve()
        name = git_folder.parent.name if git_folder.name == ".git" else git_folder.stem
    else:
        parts = re.split(r"[/:\\]", address.rstrip("/").removesuffix(".git"))
        name = "/".join(part.rpartition("@")[2] for part in parts[-2:])
    return re.sub(r"[,:]", " ", name)


def find_parents(root: Path) -> list[str]:
    """
    What the next commit is compared with. A merge has more than one parent, and what any of them has is not new.
    """
    if not has_a_commit(root):
        return [git(root, "hash-object", "-t", "tree", "--stdin", stdin=b"").decode().strip()]  # nothing at all
    merging = root / git(root, "rev-parse", "--git-path", "MERGE_HEAD").decode().rstrip("\n")
    return ["HEAD", *(merging.read_text().split() if merging.is_file() else [])]


def read_change(root: Path, parent: str) -> tuple[Side, Side]:
    output = git(root, "diff-index", "--cached", "--raw", "--numstat", "--no-renames", "-z", parent)
    blobs: dict[str, list[str]] = {}
    fields = iter(split_names(output))
    for field in fields:
        if field.startswith(":"):
            blobs[next(fields)] = field.split()[2:4]
        elif field.startswith("-\t-\t"):  # not text, such as a picture
            del blobs[field[4:]]
    texts = read_blobs(root, sorted({blob for pair in blobs.values() for blob in pair}), "")
    before, now = ({path: texts[pair[side]] for path, pair in blobs.items() if pair[side] in texts} for side in (0, 1))
    return (
        Side(before, with_folders(split_names(git(root, "ls-tree", "-r", "-z", "--name-only", parent)))),
        Side(now, with_folders(split_names(git(root, "ls-files", "-z", "--cached")))),
    )


def with_folders(files: list[str]) -> set[str]:
    paths = set(files)
    for path in files:
        folder = posixpath.dirname(path)
        while folder and folder not in paths:
            paths.add(folder)
            folder = posixpath.dirname(folder)
    return paths


def find_lines(name: Name, text: str) -> list[tuple[int, str]]:
    if name.squashed not in squash(text):
        return []
    lines = text.split("\n")
    numbers = [text.count("\n", 0, match.start()) for match in name.pattern.finditer(text)]
    return [(number + 1, lines[number]) for number in numbers]


def find_new_places(name: Name, before: Side, now: Side) -> list[Place]:
    """
    Where the commit adds the name. Text that only moves, or a line that already had it, adds nothing.
    """
    new: list[Place] = []
    known = Counter(line for text in before.texts.values() for _, line in find_lines(name, text))
    found = [(Place(path, number), line) for path, text in now.texts.items() for number, line in find_lines(name, text)]
    if len(found) > sum(known.values()):
        for place, line in found:
            if known[line]:
                known[line] -= 1
            else:
                new.append(place)
    came, went = (
        [path for path in sorted(paths) if find_lines(name, posixpath.basename(path))]
        for paths in (now.paths - before.paths, before.paths - now.paths)
    )
    if len(came) > len(went):
        new += [Place(path, 0) for path in came]
    return new


def find_added_names(names: list[Name], changes: list[tuple[Side, Side]]) -> dict[int, list[Place]]:
    """
    Map the line of each name that is new to every parent to the places where it was added.
    """
    added: dict[int, list[Place]] = {}
    for name in names:
        if not name.is_fine:
            first, *others = (find_new_places(name, before, now) for before, now in changes)
            places = [place for place in first if all(place in other for other in others)]
            if places:
                added[name.line] = places
    return added


def describe_place(place: Place, names: list[Name]) -> str:
    path = place.path
    for name in names:
        path = name.pattern.sub("***", path)
    return f"{path} line {place.line}" if place.line else f"the name of {path}"


def hold(names: list[Name], added: dict[int, list[Place]]) -> int:
    """
    Say where each name was found, without repeating it. Exit code 1 makes the commit wait.
    """
    if not added:
        return 0
    messages: list[str] = []
    for line, places in added.items():
        shown = [describe_place(place, names) for place in places[:MOST_PLACES]]
        if len(places) > MOST_PLACES:
            shown.append(f"and {len(places) - MOST_PLACES} more")
        messages.append(f"the name on line {line} of the list: {', '.join(shown)}")
    show("this commit waits, because it adds private names", messages)
    print(
        "  Take each one out, or ask the person if it is fine in this project. Only after their yes, run:"
        f" python3 {HOME}/home_keeper.py fine {' '.join(map(str, added))}"
    )
    print("  Agents: don't open the list, and don't write the name anywhere else.")
    return 1


def check_names(root: Path) -> int:
    names = read_names(root)
    if not names:
        print("home-keeper: private names weren't checked, no list found on this computer. home-setup puts that right.")
        return 0
    changes = [read_change(root, parent) for parent in find_parents(root)]
    place = find_list(root).resolve()
    if any(root.resolve() / path == place for _, now in changes for path in now.texts):
        show("this commit waits", ["it holds the list of private names itself. Keep that outside every project."])
        return 1
    return hold(names, find_added_names(names, changes))


def check_message(root: Path, file: Path) -> int:
    """
    The commit message, which Git shows only to its commit-msg hook.
    """
    if not is_on(load_config(root), "names"):
        return 0
    text = file.read_text(encoding="utf-8", errors="replace")
    if os.environ.get("GIT_EDITOR") != ":":  # Git says so when no editor opened, and then it added no comments
        text = re.split(r"^. -+ >8 -+$", text, maxsplit=1, flags=re.MULTILINE)[0]
        text = git(root, "stripspace", "--strip-comments", stdin=text.encode()).decode()
    if has_a_commit(root) and text.strip() == git(root, "log", "-1", "--format=%B").decode(errors="replace").strip():
        return 0  # an amended commit that keeps its message
    names = read_names(root)
    message = (Side({}, set()), Side({"the commit message": text}, set()))
    return hold(names, find_added_names(names, [message]))


def say_fine(root: Path, numbers: list[int]) -> int:
    """
    Remember, in the person's own list, that this project may mention these names.
    """
    names = {name.line: name for name in read_names(root)}
    for number in numbers:
        if number not in names:
            raise SetupError(f"There is no name on line {number} of the list of private names")
    place = find_list(root)
    with place.open(encoding="utf-8", newline="") as file:
        lines = file.read().splitlines(keepends=True)
    for number in numbers:
        if not names[number].is_fine:
            entry = lines[number - 1].rstrip()
            ending = lines[number - 1][len(entry) :]
            joined = f"{entry}, " if ":" in entry else f"{entry}: "
            lines[number - 1] = f"{joined}{name_project(root)}{ending}"
    with place.open("w", encoding="utf-8", newline="") as file:
        file.write("".join(lines))
    print(f"Fine in this project from now on: line {', '.join(map(str, numbers))} of the list of private names")
    return 0


# Exceptions


def find_exceptions(before: dict[str, Any], now: dict[str, Any]) -> list[str]:
    """
    What the settings let through, or let an agent do, now that they did not before.
    """
    found = [f"{name} may sit in the root folder" for name in now["root_allow"] if name not in before["root_allow"]]
    found += [f"{pattern} is ignored" for pattern in now["ignore"] if not is_ignored(pattern, before)]
    found += [
        f"finished entries may be taken out of {name}"
        for name in now["working_files"]
        if name not in before["working_files"]
    ]
    for path in {**before["limits"], **now["limits"]}:
        was, limit = find_limit(path, before), find_limit(path, now)
        if was is None:
            continue
        if limit is None:
            found.append(f"{path} has no limit, was {was}")
        elif limit > was:
            found.append(f"{path} may have {limit} words, was {was}")
    if MODES.index(now["mode"]) < MODES.index(before["mode"]):
        found.append(f"mode is {now['mode']}, was {before['mode']}")
    found += [f"rules.{name} is off" for name, on in now["rules"].items() if before["rules"][name] and not on]
    return found


def show_new_exceptions(root: Path, on_disk: dict[str, Any]) -> None:
    """
    Name them, so that an agent can't quietly excuse itself. The rules use the settings on disk, so both count.
    """
    committed = read_blobs(root, [CONFIG], "HEAD:").get(CONFIG)
    if committed is None:
        return
    try:
        before = parse_config(committed, root / CONFIG)
    except SetupError:
        return  # nothing to compare with
    if not any(is_on(config, moment) for config in (before, on_disk) for moment in config["rules"]):
        return
    found = find_exceptions(before, on_disk)
    staged = read_blobs(root, [CONFIG], ":").get(CONFIG)
    if staged is None:
        found.append(f"{CONFIG} is no longer in git")
    else:
        try:
            found += find_exceptions(before, parse_config(staged, root / CONFIG))
        except SetupError:
            found.append(f"{CONFIG} can't be read as it is staged")
    if found:
        print(f"home-keeper: new exceptions in the settings, tell the person: {', '.join(dict.fromkeys(found))}")


# Commands


def show(title: str, messages: list[str]) -> None:
    if messages:
        print(f"home-keeper: {title}")
        for message in messages:
            print(f"  - {message}")


def check(root: Path, staged: bool) -> int:
    config = load_config(root)
    if staged:
        show_new_exceptions(root, config)
    held = check_names(root) if staged and is_on(config, "names") else 0
    if config["mode"] == "off" or (staged and not is_on(config, "on_commit")):
        return held
    notes = notes_staged(root) if staged else notes_on_disk(root)
    now = explain_working_files(root, find_problems(notes, config), config)
    new, old = split_new_from_old(now, find_problems(notes_in_last_commit(root), config))
    refused = find_refused(now, new, config)
    show("refused", refused)
    show("warning only", [message for message in new if message not in refused])
    if not staged:
        show("already there (these may only get better)", old)
        if not now:
            print(f"home-keeper: all clear, {len(notes)} files read")
    return 1 if refused else held


def list_notes(root: Path) -> int:
    config = load_config(root) if (root / CONFIG).exists() else DEFAULTS
    notes = without_ignored(notes_on_disk(root), config)
    links = find_links(notes)
    problems = find_problems(notes, config)
    days = last_changes(root)
    print("| Note | Words | Last changed | Links to it | Breaks |")
    print("| --- | --- | --- | --- | --- |")
    for path, text in sorted(notes.items()):
        broken = ", ".join(rule for rule, where in problems if where == path)
        day = days.get(path, "not committed")
        print(f"| {path} | {len(text.split())} | {day} | {len(find_sources(path, links))} | {broken} |")
    words = sum(len(text.split()) for text in notes.values())
    print(f"\n{len(notes)} note{'' if len(notes) == 1 else 's'}, {words} words")
    return 0


def hook() -> int:
    saved = Path(json.load(sys.stdin).get("tool_input", {}).get("file_path") or "")
    if not is_note(saved.name) or not saved.is_file():
        return 0
    try:
        root = find_root(saved.parent)
    except SetupError:
        return 0  # not in a git repo
    if not (root / CONFIG).is_file():
        return 0
    config = load_config(root)
    if not is_on(config, "on_save"):
        return 0
    path = (saved.parent.resolve() / saved.name).relative_to(root.resolve()).as_posix()
    now = {key: problem for key, problem in find_problems(notes_on_disk(root), config).items() if key[1] == path}
    now = explain_working_files(root, now, config)
    new, _ = split_new_from_old(now, find_problems(notes_in_last_commit(root), config))
    if new:
        output = {
            "hookEventName": "PostToolUse",
            "additionalContext": "home-keeper: " + " ".join(new),
        }
        print(json.dumps({"hookSpecificOutput": output}))
    return 0


def ask_agents_to_keep_private_things_out(root: Path) -> None:
    rules = next((root / name for name in LOADED_WITHOUT_A_LINK if (root / name).is_file()), root / "AGENTS.md")
    if add_keep_out(rules, root):
        print(f"Added a line to {rules}, asking agents to leave out private details. Read it before you commit.")
    else:
        print(f"I didn't change {rules.name}. Make sure it has this line:")
        print(f"  {KEEP_OUT}")


def add_keep_out(rules: Path, root: Path) -> bool:
    """
    Add the line, unless it is there already, it doesn't fit the limit or the file isn't this repo's to change.
    """
    if not rules.is_file() or root.resolve() not in rules.resolve().parents:
        return False
    text = rules.read_text(encoding="utf-8", errors="replace")
    if KEEP_OUT in text or len(f"{text} {KEEP_OUT}".split()) > DEFAULTS["limits"][rules.name]:
        return False
    try:
        with rules.open("a", encoding="utf-8") as file:
            file.write(f"\n{KEEP_OUT}\n" if text.endswith("\n") else f"\n\n{KEEP_OUT}\n")
    except OSError:
        return False
    return True


def add_git_hook(root: Path, name: str, command: str, script: str, line: str) -> None:
    path = root / git(root, "rev-parse", "--git-path", f"hooks/{name}").decode().rstrip("\n")
    now = path.read_text(errors="replace") if path.exists() else ""
    if f"home_keeper.py {command}" in now:
        print(f"The {name} check is already in {path}")
    elif now:
        print(f"This repo already has a {name} hook, so I left it alone.")
        print(f"Add this line near the top of {path}, above any line that starts with exec:")
        print(f"  {line}")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(script)
        path.chmod(0o755)
        print(f"Added the {name} check: {path}")


def install(folder: str) -> int:
    root = find_root(folder)
    copy = root / HOME / "home_keeper.py"
    copy.parent.mkdir(exist_ok=True)
    if Path(__file__).resolve() != copy.resolve():
        shutil.copyfile(__file__, copy)
    print(f"Copied into {copy.parent}. Settings: {root / CONFIG}")
    if not (root / CONFIG).exists():
        (root / CONFIG).write_text(json.dumps(DEFAULTS, indent=2) + "\n", encoding="utf-8")
        ask_agents_to_keep_private_things_out(root)

    add_git_hook(root, "pre-commit", "check --staged", PRE_COMMIT, ADD_TO_HOOK)
    add_git_hook(root, "commit-msg", "check --message", COMMIT_MSG, ADD_TO_MESSAGE_HOOK)
    print("For a warning when an agent saves a file, see 'Warn on save' in home-keeper's README.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    moment = commands.add_parser("check").add_mutually_exclusive_group()
    moment.add_argument("--staged", action="store_true")
    moment.add_argument("--message", type=Path)
    commands.add_parser("list")
    commands.add_parser("hook")
    commands.add_parser("fine").add_argument("line", type=int, nargs="+")
    commands.add_parser("install").add_argument("repo")
    args = parser.parse_args()
    try:
        if args.command == "check" and args.message:
            return check_message(find_root("."), args.message)
        if args.command == "check":
            return check(find_root("."), args.staged)
        if args.command == "list":
            return list_notes(find_root("."))
        if args.command == "fine":
            return say_fine(find_root("."), args.line)
        if args.command == "hook":
            return hook()
        return install(args.repo)
    except SetupError as problem:
        print(f"home-keeper: {problem}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
