"""
Fingerprints of lines, kept in place of the text.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
from collections import Counter
from collections.abc import Iterable
from contextlib import suppress
from functools import cache
from pathlib import Path

from keeper.files import write_whole
from keeper.git import find_shared_git_folder
from keeper.records import Picked, pick


def mark_lines(root: Path, text: str) -> list[str]:
    """
    A fingerprint of each line, so that no copy of what the person wrote is kept.
    """
    lines = (line.encode(errors="surrogatepass") for line in text.splitlines())
    return add_key(root, (hashlib.blake2b(line, digest_size=6).hexdigest() for line in lines))


def add_key(root: Path, marks: Iterable[str]) -> list[str]:
    """
    Without the key, a line with only a phone number is found by trying them all.
    """
    try:
        secret = read_secret(root)
    except OSError:  # it can't be kept now, so they get it when they are read again
        return [*marks]
    return [hashlib.blake2b(mark.encode(), key=secret, digest_size=8).hexdigest() for mark in marks]


def read_marked(root: Path, file: Path, kind: type[Picked]) -> Picked:
    """
    What is kept with fingerprints in it. Those without the key get it here, so that an old one is still known.
    """
    kept = file.read_text(encoding="utf-8")
    now = WITHOUT_KEY.sub(lambda mark: f'"{add_key(root, [mark[1]])[0]}"', kept)
    if now != kept:
        with suppress(OSError):
            before = file.stat()
            write_whole(file, json.loads(now))
            os.utime(file, ns=(before.st_atime_ns, before.st_mtime_ns))  # how old it is counts
    return pick(json.loads(now), kind)


def find_added_lines(root: Path, old: Iterable[str], new: str) -> str:
    """
    The lines of a text whose fingerprints aren't among the old ones.
    """
    left = Counter(old)  # a Counter given here stays as it is
    added: list[str] = []
    for line, mark in zip(new.splitlines(), mark_lines(root, new)):
        if left[mark]:
            left[mark] -= 1
        else:
            added.append(line)
    return "\n".join(added)


SECRET = "home-keeper.key"
WITHOUT_KEY = re.compile(r'(?<!: )"([0-9a-f]{12})"(?!:)')  # a fingerprint, but not a name or a value of its own


@cache
def read_secret(root: Path) -> bytes:
    """
    What the fingerprints are made with. It is beside the project's history and not with the fingerprints, so a copy of
    those alone gives nothing away.
    """
    file = find_shared_git_folder(root) / SECRET
    if not file.exists():
        # Another hook may make it at the same time, and then that one counts
        with suppress(FileExistsError), open(os.open(file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as new:  # noqa: PTH123
            new.write(secrets.token_bytes(32))
    secret = file.read_bytes()
    if not secret:
        raise OSError(f"{SECRET} is still empty")
    return secret
