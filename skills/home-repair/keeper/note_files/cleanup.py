"""
Removes a file that is cleaned up, with a copy kept where Git has none, and puts it back.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import sys
import time
from contextlib import suppress
from pathlib import Path
from typing import NamedTuple

from keeper.errors import SetupError
from keeper.files import (
    DAY,
    MOST_REMEMBERED,
    find_place,
    find_shared_folder,
    is_no_text,
    read_as_git_does,
    remove_old_files,
    take_turn,
    write_whole,
)
from keeper.git import find_commit_on_a_branch, find_main_folder, git, name_folder
from keeper.named_file import find_file
from keeper.records import make_record
from keeper.settings import OWN_COMMAND, WORK, load_config_or_defaults
from keeper.wording import count_as

# Better one too many than a password in a copy: the person decides then, and only they know.
SECRET_FILE = re.compile(
    r"(.*/)?(\.env(\.(?!(example|sample|template)$).*)?|\.netrc|\.npmrc|\.pypirc|\.pgpass|\.htpasswd|\.git-credentials"
    r"|id_(rsa|dsa|ecdsa|ed25519)|[^/]*(secret|credential|password)[^/]*"
    r"|[^/]*\.(pem|key|p12|pfx|jks|keystore|kdbx|asc|gpg|ovpn))",
    re.IGNORECASE,
)
SECRET_WORD = (
    r"(?:passwords?|passwd|passphrase|passcode|(?<![a-z])(?:pwd|pw|pin)|secret|token|credentials?|authorization"
    r"|(?:api|access|private|signing)[ _-]?key|wachtwoord|passwort|kennwort|mot de passe|contraseña|senha)"
    r"(?:(?:[\d_-]|(?-i:[A-Z]))[\w-]*)?(?![a-z])"
)
# What can follow such a word and is no password: a type, a place where it is kept, or the rest of a sentence.
NO_SECRET = (
    r"(?:(?:str|string|bool|int|bytes|any)\b[\])|?,].*|none|null|nil|true|false|str|string|bool|int|bytes|any|todo|-+|\*+|x+|\.+|<.*|\{.*|\$.*|your\b.*"
    r"|os\.environ.*|process\.env.*|[\w.]+\([^\"'`]*|(?:a|an|the|not|in|on|at|for|from|no|never|now|only|also|needed"
    r"|required|optional|missing|empty|asked|read|kept|stored|sent|set|checked|used|wrong|valid|expired|hidden)\b.*)"
    r"[,;.)]*"
)
SECRET_LINES = (
    re.compile(
        rf"(?:{SECRET_WORD}[\"'`*]*\s*(?:[:=|]+>?|\b(?:is|was|are)\b)|--[\w-]*{SECRET_WORD}"
        rf"|\bbearer\b)\s*[\"'`*]*(?!{NO_SECRET}\s*$)[^\s\"'`*|]",
        re.IGNORECASE,
    ),
    re.compile(r"PRIVATE KEY-----"),
    re.compile(r"://[^/\s:@]+:[^/\s@]+@"),
    # How well-known keys start
    re.compile(
        r"\b(?:gh[opusr]_|github_pat_|glpat-|xox[a-z]-|npm_|hf_|[srp]k[-_](?:live|test|ant|proj)|AIza|AKIA|ASIA|eyJ)\w"
    ),
    # A long row of letters and digits, but not the 40 or 64 that Git and checksums use
    re.compile(r"(?<![0-9a-f])(?:[0-9a-f]{32,39}|[0-9a-f]{41,63})(?![0-9a-f])"),
    re.compile(r"(?<![\w+/=-])(?=[\w+/-]*[a-z])(?=[\w+/-]*[A-Z])(?=(?:[\w+/-]*?\d){3})[\w+/-]{24,}"),
)


class Copy(NamedTuple):
    """
    What is known of a file that was cleaned up. The copy itself is beside it.
    """

    number: int
    file: str
    folder: str  # its worktree, seen from the main folder
    is_removed: bool  # or it was only copied, before a part was cut


ANY_COPY = Copy(0, "", "", False)


def clean_up(root: Path, given: list[str], removes: bool) -> int:
    """
    Remove files, or only make sure that they can come back before a part of them is cut.
    """
    remove_old_copies(root)
    commit = find_commit_on_a_branch(root)
    are_done = [clean_up_file(root, name, commit, removes) for name in given]
    return 0 if all(are_done) else 1


ASK_IF_IT_MAY_GO = (
    "Agents: ask the person whether it may go for good, say why you ask, and end your reply there. An earlier request"
    " to clean it up is no yes, because they didn't know this. Once they say yes, do it without this command."
)


def clean_up_file(root: Path, name: str, commit: str | None, removes: bool) -> bool:
    place = find_place(name)
    path = Path(os.path.relpath(place, root.resolve())).as_posix()
    if place.is_symlink() or find_file(root, path) != path:
        print(f"home-keeper: {name} isn't a file of this project, so nothing was done with it.", file=sys.stderr)
        return False
    did = f"home-keeper: {path} is {'removed' if removes else 'as it was'}."
    if commit and is_in_last_commit(root, path):
        back = f"git checkout {commit} -- {shlex.quote(path)}"
    else:
        secret = find_secret(place, path)
        if secret:
            print(
                f"home-keeper: {secret}, so no copy is kept, and it is as it was. Git has no copy either."
                f" {ASK_IF_IT_MAY_GO}",
                file=sys.stderr,
            )
            return False
        days = find_days_kept(root)
        if not days:
            print(
                f"home-keeper: Git has no copy of {path}, and sweep.keep_cleaned_days is 0, so none would be kept here"
                f" either. It is as it was. {ASK_IF_IT_MAY_GO}",
                file=sys.stderr,
            )
            return False
        try:
            back = f"{OWN_COMMAND} undo {keep_copy(root, path, removes)}"
        except OSError as problem:
            why = problem.strerror
            print(f"home-keeper: no copy could be kept of {path}, so it is as it was: {why}.", file=sys.stderr)
            return False
        did += f" Git has no copy, so one is kept here for {count_as(days, 'day')}."
    if removes:
        place.unlink()
    print(f"{did} It can come back with: {back}")
    return True


def is_in_last_commit(root: Path, path: str) -> bool:
    """
    With the same text as now.
    """
    listed = git(root, "--literal-pathspecs", "ls-tree", "-z", "HEAD", "--", path).split()
    return len(listed) > 2 and listed[2] == git(root, "hash-object", "--", path).strip()


def find_secret(place: Path, path: str) -> str:
    """
    Why it may hold a password or a key, or nothing. It never repeats what it saw.
    """
    if SECRET_FILE.fullmatch(path):
        return f"{path} may hold a password or a key, by its name"
    if is_no_text(place) or place.stat().st_size > MOST_REMEMBERED:
        return f"{path} is no text or very long, so nobody can tell whether it holds a password or a key"
    for number, line in enumerate(read_as_git_does(place).splitlines(), 1):
        if any(shape.search(line) for shape in SECRET_LINES):
            return f"{path} may hold a password or a key, on line {number}"
    return ""


def find_copies(root: Path) -> Path:
    return find_main_folder(root) / WORK / "cleaned"


def keep_copy(root: Path, path: str, is_removed: bool) -> int:
    folder = find_shared_folder(root) / "cleaned"
    with take_turn(folder.with_suffix(".lock"), wait=True):
        number = max((int(file.stem) for file in folder.glob("*.copy")), default=0) + 1
        shutil.copy(root / path, folder / f"{number}.copy")
        write_whole(folder / f"{number}.json", Copy(number, path, name_folder(root), is_removed)._asdict())
    return number


def find_days_kept(root: Path) -> int:
    config = load_config_or_defaults(root)
    return config["sweep"]["keep_cleaned_days"]


def remove_old_copies(root: Path) -> None:
    with suppress(OSError):  # there are none, or a sandbox keeps them where they are
        remove_old_files(find_copies(root), find_days_kept(root))


def read_copies(root: Path) -> list[tuple[Copy, float]]:
    """
    Those that can come back, newest first, and when each was made.
    """
    found = []
    for file in find_copies(root).glob("*.copy"):
        with suppress(OSError, ValueError, TypeError):  # damaged, or on its way out
            one = make_record(ANY_COPY, json.loads(file.with_suffix(".json").read_text(encoding="utf-8")))
            found.append((one, file.stat().st_mtime))
    return sorted(found, reverse=True)


def undo(root: Path, numbers: list[int], to: str | None) -> int:
    if to and len(numbers) != 1:
        raise SetupError("--to goes with one number")
    remove_old_copies(root)
    copies = read_copies(root)
    if not numbers:
        list_copies(root, copies)
        return 0
    known = {one.number: one for one, _ in copies}
    for number in numbers:
        if number not in known:
            raise SetupError(f"there is no number {number} to undo. Without a number, undo lists what there is")
        one = known[number]
        folder = find_main_folder(root) / one.folder
        place = Path(to) if to else (folder if folder.is_dir() else root) / one.file
        if os.path.lexists(place):
            raise SetupError(
                f"there is a {to or one.file} now, and it was left as it is. Put the old one beside it with:"
                f" {OWN_COMMAND} undo {number} --to ANOTHER_PATH"
            )
        place.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(find_copies(root) / f"{number}.copy", place)
        print(f"home-keeper: {to or one.file} is back.")
    return 0


def list_copies(root: Path, copies: list[tuple[Copy, float]]) -> None:
    if not copies:
        print("home-keeper: there is nothing to undo. What Git has a copy of comes back with Git.")
        return
    print(f"home-keeper: these can come back with {OWN_COMMAND} undo and the number")
    days = find_days_kept(root)
    for one, when in copies:
        day, until = (time.strftime("%Y-%m-%d", time.localtime(at)) for at in (when, when + days * DAY))
        where = "" if one.folder == "." else f" in {one.folder}"
        print(
            f"  {one.number}: {one.file}{where}, {'removed' if one.is_removed else 'copied'} {day}, kept until {until}"
        )
