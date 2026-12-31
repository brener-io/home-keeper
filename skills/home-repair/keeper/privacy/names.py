"""
The list of private names.
"""

from __future__ import annotations

import os
import posixpath
import re
from collections import Counter, deque
from functools import cache
from pathlib import Path
from typing import NamedTuple

from keeper.errors import SetupError
from keeper.git import (
    END_OF_FILE,
    SERVER,
    Change,
    Hunk,
    Notes,
    find_in_git_folder,
    find_parents,
    find_project_folder,
    git,
    has_a_commit,
    read_change,
    read_setting,
)
from keeper.paths import SLASH, spell_path
from keeper.privacy.yes import explain_yes
from keeper.settings import is_on, load_config
from keeper.wording import show, tidy

NAMES_SETTING = "home-keeper.names"  # in Git's own settings: where the list of private names is

# What may stand between the words of a private name: two-words, two_words, two.words.
SEPARATOR = r"[\s._\-\u2010-\u2015]"
SEPARATORS = re.compile(f"{SEPARATOR}+")
LONG_NAME = 6  # letters
MOST_PLACES = 10  # to show for each name
PROJECTS = re.compile(r":(?!//)")  # what comes after a name in the list, which may be a web address
CUT_LINE = re.compile(r"^. -+ >8 -+$", re.MULTILINE)  # git leaves out what is below it
COPIED = re.compile(r"(fixup|squash|amend)! ")  # git repeats an older message after it
MESSAGE = "the commit message"


class NoNames(SetupError):
    """
    Names can't be checked on this computer. Work goes on.
    """


class PrivateName(NamedTuple):
    """
    One entry in the person's list. Messages give its line there, never the name.
    """

    line: int  # 0 for the place of the list itself
    squashed: str
    pattern: re.Pattern[str]
    is_fine: bool = False  # the person said that this project may mention it


class Place(NamedTuple):
    path: str
    line: int  # 0 for the name of the file or folder itself


MOST_PAIRS = 10_000  # of lines to compare within one hunk


@cache
def squash(text: str) -> str:
    return SEPARATORS.sub("", tidy(text).lower())


def make_pattern(name: str) -> re.Pattern[str]:
    """
    A long name is found however it is spaced, and as a part of a name in code. A short one only as a word of its own,
    or it would turn up inside ordinary words.
    """
    words = [word for word in SEPARATORS.split(name) if word]
    letters = "".join(words)
    if len(letters) < LONG_NAME:
        return re.compile(rf"(?<![^\W_]){f'{SEPARATOR}*'.join(map(re.escape, words))}(?![^\W_])", re.IGNORECASE)
    first, last = (r"\d" if letter.isdigit() else r"[^\W\d_]" for letter in (letters[0], letters[-1]))
    new_word = r"(?-i:(?<=[a-z\d])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z]))"  # where myName and MYName start a second word
    spaced = f"{SEPARATOR}*".join(r"[ _\-]?".join(map(re.escape, word)) for word in words)
    return re.compile(rf"(?:(?<!{first})|{new_word}){spaced}(?:(?!{last})|{new_word})", re.IGNORECASE)


def find_list(root: Path) -> Path:
    """
    The place is kept in Git's own settings on this computer, so it is never part of a project.
    """
    place = read_setting(root, "--type=path", "--get", NAMES_SETTING)
    if not place:
        raise NoNames("no list is set on this computer")
    return Path(place)


def read_names(root: Path) -> list[PrivateName]:
    """
    Read the list: one name on each line, then a colon and the projects where it is fine.
    """
    try:
        lines = find_list(root).read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        raise NoNames("the list isn't in its place on this computer") from None
    except (OSError, UnicodeDecodeError):
        raise NoNames("the list can't be read as UTF-8 text") from None
    here = {tidy(project).lower() for project in name_project(root)}
    names: list[PrivateName] = []
    for number, line in enumerate(lines, 1):
        name, projects = [*PROJECTS.split(tidy(line.strip()), maxsplit=1), ""][:2]
        if squash(name) and not name.startswith("#"):
            is_fine = any(project.strip().lower() in here for project in projects.split(","))
            names.append(PrivateName(number, squash(name), make_pattern(name), is_fine))
    if not names:
        raise NoNames("the list has no names in it")
    return names


def name_place(place: Path) -> PrivateName:
    """
    Where the list is kept is as private as what is in it.
    """
    home, tail, start = Path.home(), place, ""
    if home in place.parents:
        variable = r"\$\{?(?:env:)?(?:HOME|USERPROFILE)\}?|%USERPROFILE%"
        tail, start = place.relative_to(home), rf"(?:~|{variable}|{spell_path(tidy(home.as_posix()))}){SLASH}"
    path = tidy(tail.as_posix())
    return PrivateName(
        line=0,
        squashed=squash(max(re.split("[ /]", path), key=len)),
        pattern=re.compile(start + spell_path(path), re.IGNORECASE),
    )


def read_private(root: Path) -> list[PrivateName]:
    """
    All that has to stay out of this project.
    """
    names = [name for name in read_names(root) if not name.is_fine]
    place = find_list(root)
    return [*names, *(name_place(path) for path in {place, place.resolve()})]


def name_project(root: Path) -> list[str]:
    """
    The same in every worktree, also in a try-out: the path on the Git server, such as owner/repo, if there is one, and
    the project's folder. That one still counts once the project gets a server.
    """
    names = [str(find_project_folder(root))]
    address = read_setting(root, "--get", "remote.origin.url").strip()
    if address:
        names.insert(0, SERVER.sub("", address).strip("/").removesuffix(".git"))
    return [re.sub(r"[,:]", " ", name) for name in names]


def find_lines(name: PrivateName, text: str) -> dict[int, str]:
    """
    Map the number of each line with the name to that line.
    """
    if name.squashed not in squash(text):
        return {}
    text = tidy(text)
    lines = text.split("\n")
    found: dict[int, str] = {}
    number, at = 1, 0
    for match in name.pattern.finditer(text):
        number += text.count("\n", at, match.start())
        at = match.start()
        found[number] = lines[number - 1].strip()
    return found


def split_known(old: dict[int, str], new: dict[int, str], hunks: list[Hunk]) -> tuple[list[str], dict[int, str]]:
    """
    Pair the lines with a name before and after a commit. Returns the ones that went, and the ones that came.
    """
    went: list[str] = []
    came: dict[int, str] = {}
    old_left, new_left = deque(old), deque(new)
    shift = 0  # how much further down an unchanged line is now
    for hunk in (*hunks, END_OF_FILE):
        was = {line + shift: old[line] for line in take_until(hunk.old, old_left)}
        now = {line: new[line] for line in take_until(hunk.new, new_left)}
        went += [text for line, text in was.items() if line not in now]
        came.update({line: text for line, text in now.items() if line not in was})
        replaced = [old[line] for line in take_until(hunk.old_end, old_left)]
        put_there = {line: new[line] for line in take_until(hunk.new_end, new_left)}
        went += drop_edited(replaced, put_there)
        came.update(put_there)
        shift = hunk.new_end - hunk.old_end
    return went, came


def take_until(end: int, lines: deque[int]) -> list[int]:
    taken: list[int] = []
    while lines and lines[0] < end:
        taken.append(lines.popleft())
    return taken


def drop_edited(old: list[str], new: dict[int, str]) -> list[str]:
    """
    Take out of new the line that each old one was most likely edited into. Returns the old lines that are left over.
    """
    compare = len(old) * len(new) <= MOST_PAIRS
    words = {line: set(text.split()) for line, text in new.items()} if compare else {}
    for at, text in enumerate(old):
        if not new:
            return old[at:]
        likeness = {line: measure_likeness(set(text.split()), words[line]) for line in new} if compare else {}
        del new[max(new, key=likeness.__getitem__) if compare else min(new)]
    return []


def measure_likeness(one: set[str], other: set[str]) -> float:
    """
    From 0, no word in common, to 1, the same words.
    """
    return 2 * len(one & other) / (len(one) + len(other) or 1)


def find_new_places(name: PrivateName, change: Change) -> list[Place]:
    """
    Where the commit adds the name. Text that only moves, or a line that already had it, adds nothing.
    """
    moved: Counter[str] = Counter()
    found: list[tuple[Place, str]] = []
    for path in sorted({*change.before, *change.now}):
        old, new = (find_lines(name, texts.get(path, "")) for texts in (change.before, change.now))
        if old or new:
            went, came = split_known(old, new, change.hunks.get(path, []))
            moved.update(went)
            found += [(Place(path, line), text) for line, text in came.items()]
    places: list[Place] = []
    for place, text in found:
        if moved[text]:
            moved[text] -= 1
        else:
            places.append(place)
    for path in sorted(change.came):
        if has_it_in_its_name(name, path) and not any(find_lines(name, old) for old in change.origins.get(path, ())):
            places.append(Place(path, 0))
    return places


def has_it_in_its_name(name: PrivateName, path: str) -> bool:
    return bool(find_lines(name, posixpath.basename(path)))


def find_added_names(names: list[PrivateName], changes: list[Change]) -> dict[int, list[Place]]:
    """
    Map the line of each name that is new to every parent to the places where it was added.
    """
    added: dict[int, list[Place]] = {}
    for name in names:
        first, *others = (find_new_places(name, change) for change in changes)
        places = [place for place in first if all(place in other for other in others)]
        if places:
            added[name.line] = places
    return added


def hide(text: str, names: list[PrivateName]) -> str:
    if not names:
        return text
    text = tidy(text)
    for name in names:
        text = name.pattern.sub("***", text)
    return text


def describe_place(place: Place, names: list[PrivateName]) -> str:
    path = hide(place.path, names)
    return f"{path} line {place.line}" if place.line else f"the name of {path}"


def list_names(title: str, names: list[PrivateName], added: dict[int, list[Place]]) -> str:
    """
    Where each name was found, without repeating it.
    """
    messages = [f"home-keeper: {title}"]
    for line, places in added.items():
        shown = [describe_place(place, names) for place in places[:MOST_PLACES]]
        if len(places) > MOST_PLACES:
            shown.append(f"and {len(places) - MOST_PLACES} more")
        what = f"the name on line {line} of the list" if line else "where the list is kept"
        messages.append(f"  - {what}: {', '.join(shown)}")
    return "\n".join((*messages, "  Agents: keep the list closed, and write the name nowhere else."))


def explain_names(title: str, names: list[PrivateName], added: dict[int, list[Place]], project: str = "") -> str:
    """
    Where each name was found, and what to do about it.
    """
    messages = [list_names(title, names, added)]
    lines = [line for line in added if line]
    if lines:
        messages.append(
            "  Take each one out, or let the person say that it is fine in this project."
            f" {explain_yes(lines, project)}\n"
            "  Agents: ask the person which of the two they want, tell them what to type, and end your reply there."
            " If they want it left out, take it out: text without the name goes through."
        )
    else:
        messages.append("  Take it out.")
    return "\n".join(messages)


def hold(root: Path, names: list[PrivateName], added: dict[int, list[Place]]) -> bool:
    """
    True if there is any name, and then the commit has to wait.
    """
    if added:
        title = "this commit waits, because it adds private names"
        print(explain_names(title, names, added, find_project_folder(root).name))
    return bool(added)


def hide_in_a_hook(root: Path, text: str) -> str:
    """
    A path can hold a private name too, and a hook tells it the way a commit does.
    """
    try:
        return hide(text, read_private(root))
    except SetupError:  # no list on this computer
        return text


def read_private_or_say(root: Path) -> list[PrivateName] | None:
    """
    None, and one line about why, when this computer has no list that can be read.
    """
    try:
        return read_private(root)
    except NoNames as reason:
        print(f"home-keeper: private names weren't checked: {reason}. home-setup puts that right.")
        return None


def check_names(root: Path) -> list[PrivateName]:
    """
    Returns what the rest of the output has to hide while the commit waits. Nothing if it may go on.
    """
    names = read_private_or_say(root)
    if names is None:
        return []
    changes = [read_change(root, parent) for parent in find_parents(root)]
    place = os.path.realpath(find_list(root))
    if any(os.path.realpath(root / path) == place for change in changes for path in change.now):
        show("this commit waits", ["it holds the list of private names itself. Keep that outside every project."])
        return names
    return names if hold(root, names, find_added_names(names, changes)) else []


def check_message(root: Path, file: Path, edited: bool) -> int:
    """
    The commit message, which Git shows only to its commit-msg hook.
    """
    if not is_on(load_config(root), "names"):
        return 0
    try:
        text = file.read_text(encoding="utf-8", errors="replace")
    except OSError as problem:
        raise SetupError(f"I can't read the commit message in {file}: {problem.strerror}") from None
    try:
        names = read_private(root)
    except NoNames:
        return 0  # the check of the files said so
    text = drop_what_git_added(root, text, edited)
    return 1 if hold(root, names, find_new_names(names, {MESSAGE: text})) else 0


def drop_what_git_added(root: Path, message: str, edited: bool) -> str:
    """
    Leave only new text: no help for the editor, and no lines that git took from an older message.
    """
    if edited:
        message = CUT_LINE.split(message, maxsplit=1)[0]
        if read_setting(root, "--get", "commit.cleanup") not in ("scissors", "whitespace", "verbatim"):
            message = git(root, "stripspace", "--strip-comments", stdin=message.encode()).decode()
    known = {line.strip() for line in read_older_messages(root).split("\n")}
    return "\n".join("" if line.strip() in known or COPIED.match(line) else line for line in message.split("\n"))


def read_older_messages(root: Path) -> str:
    """
    What git offers as the message when a commit is amended, picked, reverted or squashed.
    """
    messages = [git(root, "log", "-1", "--format=%B").decode(errors="replace")] if has_a_commit(root) else []
    files = [find_in_git_folder(root, "SQUASH_MSG")]
    if any(find_in_git_folder(root, name).is_file() for name in ("CHERRY_PICK_HEAD", "REVERT_HEAD")):
        files.append(find_in_git_folder(root, "MERGE_MSG"))
    messages += [file.read_text(encoding="utf-8", errors="replace") for file in files if file.is_file()]
    return "\n".join(messages)


def make_fine(root: Path, numbers: list[int]) -> str:
    """
    Remember, in the person's own list, that this project may mention these names. Returns what to tell them.
    """
    names = {name.line: name for name in read_names(root)}
    for number in numbers:
        if number not in names:
            raise SetupError(f"There is no name on line {number} of the list of private names")
    place = find_list(root)
    with place.open(encoding="utf-8", newline="") as file:
        lines = file.read().splitlines(keepends=True)
    for number in dict.fromkeys(numbers):
        if not names[number].is_fine:
            entry = lines[number - 1].rstrip()
            ending = lines[number - 1][len(entry) :]
            joined = f"{entry}, " if PROJECTS.search(entry) else f"{entry}: "
            lines[number - 1] = f"{joined}{name_project(root)[0]}{ending}"
    try:
        with place.open("w", encoding="utf-8", newline="") as file:
            file.write("".join(lines))
    except OSError as problem:
        raise SetupError(f"The list of private names can't be changed: {problem.strerror}") from None
    where = f"line {', '.join(map(str, numbers))} of the list of private names"
    return f"Fine in {find_project_folder(root).name} from now on: {where}."


def find_new_names(names: list[PrivateName], texts: Notes) -> dict[int, list[Place]]:
    return find_added_names(names, [Change(before={}, now=texts, hunks={}, came=set(), origins={})])
