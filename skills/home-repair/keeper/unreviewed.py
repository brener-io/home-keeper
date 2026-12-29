"""
Which lines of code nobody reviewed yet. No model is asked.
"""

from __future__ import annotations

import hashlib
import re
import time
from collections import Counter
from collections.abc import Iterable
from contextlib import suppress
from pathlib import Path
from typing import Any, NamedTuple

from keeper.errors import SetupError
from keeper.files import is_no_text
from keeper.git import find_commit, find_empty_tree, find_main_on_server, git, has_a_commit, read_blobs, split_names
from keeper.kinds import SETTINGS, is_swept
from keeper.known_reviews import BEGUN, SAID, SETTLED, SHOWN, Review, keep_review, read_reviews
from keeper.marks import add_key
from keeper.paths import is_note
from keeper.shell import LONGEST_FILE

# What changed isn't code when only these did. The settings can leave out more, with ignore.
NO_CODE = (
    *SETTINGS,
    *(".txt", ".rst", ".adoc", ".csv", ".tsv", ".svg", ".log", ".po", ".pot"),
    *(".min.js", ".min.css", ".map", ".snap", ".sum"),
)
LEFT_BY_SKILL_SETS = re.compile(r"^\.(?:agents|specify)/|^\.(?:claude|codex)/skills/|(?:^|/)node_modules/")
MADE_BY_A_PROGRAM = re.compile(r"@generated\b|\bgenerated\b.*\bdo not (?:edit|modify)\b", re.IGNORECASE | re.DOTALL)
FIRST_LINES = 10  # where a program says that it made the file
COMMIT_LINE = re.compile(rb"\0([0-9a-f]{40,64}) (\d+)")
CHANGED_LINES = re.compile(rb"@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@")
AS_A_PATCH = (
    *("--patch", "--unified=0", "--inter-hunk-context=0", "--find-renames", "--ignore-submodules=all"),
    *("--no-color", "--no-ext-diff", "--no-textconv", "--src-prefix=a/", "--dst-prefix=b/"),
)


class Changed(NamedTuple):
    commit: str  # or empty, when it isn't committed
    when: float
    path: str
    mark: str


class Unreviewed(NamedTuple):
    lines: list[str]
    since: float  # when the oldest of it was written
    base: str  # the commit just before it


def find_unreviewed(
    root: Path,
    config: dict[str, Any],
    tips: list[str],
    uncommitted: Iterable[Changed] = (),
    counts: tuple[str, ...] = SETTLED,
) -> Unreviewed | None:
    """
    The code up to these commits that no server has and nobody reviewed. None without any. No model is asked.
    """
    settled = [review for review in read_reviews(root) if review.what in counts]
    settled += begin(root, settled)
    begun = [tip for review in settled if review.what == BEGUN for tip in review.tips]
    unsent: set[str] = set()
    if tips and has_a_commit(root):
        listed = git(root, "rev-list", "--ignore-missing", *tips, "--not", "--remotes", *begun)
        unsent = set(listed.decode().split())
    # By its commit where that is still there, and by its lines after a rebase.
    there = [review for review in settled if review.tips and unsent.issuperset(review.tips)]
    elsewhere = [review for review in settled if review.tips and review not in there and review.what != BEGUN]
    sent = find_sent(root, {tip for review in elsewhere for tip in review.tips})
    settled = [review for review in settled if review not in elsewhere or not sent.issuperset(review.tips)]
    known = Counter(mark for review in settled if review not in there for mark in review.lines)
    before = [tip for review in there for tip in review.tips]
    changed = read_commits(root, [*tips, "--not", "--remotes", *begun, *before]) if unsent else []
    left = []
    for one in (*changed, *uncommitted):
        if known[one.mark]:
            known[one.mark] -= 1
        elif is_code(one.path, config):
            left.append(one)
    made = find_generated(root, {one.path for one in left}, tips)
    left = [one for one in left if one.path not in made]
    if not left:
        return None
    first = next((one.commit for one in left if one.commit), "")
    return Unreviewed([one.mark for one in left], min(one.when for one in left), find_base(root, first, tips))


def say_only_said(
    root: Path,
    config: dict[str, Any],
    tips: list[str],
    now: Unreviewed | None,
    uncommitted: Iterable[Changed] = (),
) -> str:
    """
    A line about the code that goes out as reviewed on the agent's word alone. Empty without any.
    """
    if not any(review.what == SAID for review in read_reviews(root)):
        return ""
    everything = find_unreviewed(root, config, tips, uncommitted, SHOWN)
    lines = Counter(everything.lines if everything else ()) - Counter(now.lines if now else ())
    if not lines:
        return ""
    return (
        f"home-keeper: {count_lines(list(lines.elements()))} of code go out, and the agent says that they were"
        " reviewed. Nothing in its conversation shows a review that was finished."
    )


def find_sent(root: Path, tips: set[str]) -> set[str]:
    """
    The commits that a server has. What was reviewed up to there is over, so a line that comes back later is new.
    """
    there = {tip for tip in tips if find_commit(root, tip)}
    if not there:
        return set()
    return there - set(git(root, "rev-list", *there, "--not", "--remotes").decode().split())


def begin(root: Path, settled: list[Review]) -> list[Review]:
    """
    Without a copy on a server nothing tells old code from new. So what is there at the first look is old.
    """
    if any(review.what == BEGUN for review in settled):
        return []
    if git(root, "for-each-ref", "--count=1", "--format=%(refname)", "refs/remotes"):
        return []
    keep_review(root, BEGUN, tips=name_commits(root, ["HEAD"]))
    return [review for review in read_reviews(root) if review.what == BEGUN]


def name_commits(root: Path, tips: list[str]) -> list[str]:
    return git(root, "rev-parse", *tips).decode().split() if tips and has_a_commit(root) else []


def count_lines(lines: list[str]) -> str:
    return f"{len(lines):,} changed line{'s' * (len(lines) != 1)}"


def read_commits(root: Path, which: list[str]) -> list[Changed]:
    """
    Each line that these commits changed, oldest first. A merge adds nothing of its own here.
    """
    log = ("log", "--ignore-missing", "--reverse", "--no-show-signature", "--format=%x00%H %at")
    return read_changed_lines(root, git(root, "-c", "core.quotePath=false", *log, *AS_A_PATCH, *which))


def read_uncommitted(root: Path, only_staged: bool = False) -> list[Changed]:
    against = "HEAD" if has_a_commit(root) else find_empty_tree(root)
    staged = ("--cached",) if only_staged else ()
    found = read_changed_lines(root, git(root, "-c", "core.quotePath=false", "diff", *staged, *AS_A_PATCH, against))
    new = [] if only_staged else split_names(git(root, "ls-files", "-z", "--others", "--exclude-standard"))
    for path in new:
        file = root / path
        with suppress(OSError):
            if file.is_file() and file.stat().st_size <= LONGEST_FILE and not is_no_text(file):
                lines = file.read_bytes().split(b"\n")
                found += [
                    Changed("", time.time(), path, mark_change(root, path, b"+" + line)) for line in lines if line
                ]
    return found


def read_changed_lines(root: Path, patch: bytes) -> list[Changed]:
    found: list[Changed] = []
    commit, when, path = "", time.time(), ""
    old = new = 0  # lines still to come of this part
    for line in patch.split(b"\n"):
        if (old and line.startswith(b"-")) or (new and line.startswith(b"+")):
            old, new = (old - 1, new) if line.startswith(b"-") else (old, new - 1)
            if line[1:].strip():
                found.append(Changed(commit, when, path, mark_change(root, path, line)))
        elif header := COMMIT_LINE.fullmatch(line):
            commit, when = header[1].decode(), float(header[2])
        elif part := CHANGED_LINES.match(line):
            old, new = (int(count) if count is not None else 1 for count in part.groups())
        elif line.startswith((b"--- a/", b"+++ b/", b'--- "a/', b'+++ "b/')):
            path = line[4:].rstrip(b"\t").strip(b'"')[2:].decode(errors="surrogateescape")
    return found


def mark_change(root: Path, path: str, line: bytes) -> str:
    """
    A fingerprint, so that no copy of the code is kept.
    """
    whole = path.encode(errors="surrogateescape") + b"\0" + line.rstrip(b"\r")
    return add_key(root, [hashlib.blake2b(whole, digest_size=6).hexdigest()])[0]


def is_code(path: str, config: dict[str, Any]) -> bool:
    is_left_out = is_note(path) or path.lower().endswith(NO_CODE) or LEFT_BY_SKILL_SETS.search(path)
    return not is_left_out and is_swept(path, config)


def find_generated(root: Path, paths: set[str], tips: list[str]) -> set[str]:
    """
    The files that a program wrote, by what the project tells Git about them or by what is on their first lines.
    """
    if not paths:
        return set()
    names = sorted(paths)
    asked = "".join(f"{path}\0" for path in names).encode(errors="surrogateescape")
    fields = split_names(
        git(root, "check-attr", "-z", "--stdin", "linguist-generated", "linguist-vendored", stdin=asked)
    )
    made = {path for path, value in zip(fields[::3], fields[2::3]) if value in ("set", "true")}
    texts = read_blobs(root, names, f"{tips[0]}:") if tips and has_a_commit(root) else {}
    for path in names:
        with suppress(OSError):
            text = texts.get(path) or (root / path).read_text(encoding="utf-8", errors="replace")
            if MADE_BY_A_PROGRAM.search("\n".join(text.split("\n", FIRST_LINES)[:FIRST_LINES])):
                made.add(path)
    return made


def find_base(root: Path, first: str, tips: list[str]) -> str:
    """
    What to compare with, so that a review sees all of it: the commit before the first one. When the main branch was
    merged in since, that would show what others did too.
    """
    if not first:
        return "HEAD"
    main = find_main_on_server(root)
    if main and git(root, "rev-list", "--merges", "--max-count=1", *tips, "--not", first, "--remotes"):
        with suppress(SetupError):  # nothing in common
            return git(root, "merge-base", tips[0], main).decode().strip()[:12]
    parents = git(root, "rev-list", "--parents", "--max-count=1", first).decode().split()[1:]
    return parents[0][:12] if parents else find_empty_tree(root)
