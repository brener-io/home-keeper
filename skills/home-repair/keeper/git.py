"""
Starting Git, which no other module does, and what a repo, a commit and a change are.
"""

from __future__ import annotations

import os
import posixpath
import re
import signal
import subprocess
import sys
import tempfile
from collections import defaultdict
from collections.abc import Mapping
from contextlib import suppress
from functools import cache
from pathlib import Path
from typing import NamedTuple

from keeper.errors import SetupError

Notes = dict[str, str]  # path -> text
A_LINK = "120000"  # how Git marks a symbolic link, of which it holds only the path in it
# With one of these, Git works on the folder that it names, whichever folder it is asked about.
SENT_ELSEWHERE = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR")
# For each command that changes something for a try-out: no hook of the project runs, no clean-up of its history starts,
# and Git doesn't write in the project's settings that its folders are linked in another way.
QUIETLY = (
    *("-c", "core.hooksPath=/dev/null"),
    *("-c", "gc.auto=0"),
    *("-c", "maintenance.auto=false"),
    *("-c", "worktree.useRelativePaths=false"),
)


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


def refuse_when_sent_elsewhere(env: Mapping[str, str]) -> None:
    """
    For a command that changes or removes much: it would do half of it here, and the other half there.
    """
    found = [name for name in SENT_ELSEWHERE if name in env]
    if found:
        raise SetupError(
            f"{', '.join(found)} is set here, which can send Git to another project or folder than this one. "
            "Run this in a terminal without it."
        )


class Answer(NamedTuple):
    code: int | None  # None when Git was stopped, because it took too long
    said: str
    wrong: str


def ask_server(root: Path, *args: str, seconds: float) -> Answer:
    """
    For what goes over a network, where Git can want a login and wait for it without end. It gets no terminal to ask in,
    and for a window that nobody answers there is the limit.
    """
    # In files, because a program that Git leaves running, such as one that keeps a connection open, would hold a pipe.
    with tempfile.TemporaryFile() as said, tempfile.TemporaryFile() as wrong:
        process = subprocess.Popen(
            ["git", "-C", str(root), *args],
            stdin=subprocess.DEVNULL,
            stdout=said,
            stderr=wrong,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
            start_new_session=True,
        )
        try:
            code = process.wait(seconds)
        except subprocess.TimeoutExpired:
            code = None
        finally:
            if process.poll() is None:  # also when the person stops it, which doesn't reach another session
                stop_all_of(process)
        texts = []
        for file in (said, wrong):
            file.seek(0)
            texts.append(file.read().decode(errors="replace"))
        return Answer(code, *texts)


def stop_all_of(process: subprocess.Popen[bytes]) -> None:
    """
    Git, and what it started to reach the server.
    """
    if os.name == "nt":
        process.kill()
    else:
        with suppress(OSError):  # it finished at the last moment
            os.killpg(process.pid, signal.SIGKILL)
    process.wait()


def ask_for_path(folder: Path | str, *asked: str) -> Path:
    return Path(git(folder, "rev-parse", *asked).decode().rstrip("\n"))


def find_in_git_folder(root: Path, name: str) -> Path:
    return root / ask_for_path(root, "--git-path", name)


def find_root(folder: Path | str) -> Path:
    return ask_for_path(folder, "--show-toplevel")


def find_root_without_git(folder: Path | str) -> Path:
    """
    The same for where Git would take too long, such as after every step of an agent.
    """
    inside = Path(folder).resolve()
    for root in (inside, *inside.parents):
        if (root / ".git").exists():
            return root
    raise SetupError(f"{folder} isn't in a Git repo")


def split_names(output: bytes) -> list[str]:
    return output.decode(errors="surrogateescape").split("\0")[:-1]


def read_blobs(root: Path, paths: list[str], prefix: str) -> Notes:
    return {path: content.decode(errors="replace") for path, content in read_contents(root, paths, prefix).items()}


def read_contents(root: Path, paths: list[str], prefix: str) -> dict[str, bytes]:
    """
    Read many files from git in one go. The prefix is "HEAD:", ":" for what is staged, or "" to ask by git's own ids.
    """
    if not paths:
        return {}
    asked = "".join(f"{prefix}{path}\n" for path in paths).encode(errors="surrogateescape")
    data = git(root, "cat-file", "--batch", stdin=asked)
    contents: dict[str, bytes] = {}
    at = 0
    for path in paths:
        end = data.index(b"\n", at)
        header = data[at:end].split()
        at = end + 1
        if header[-1] == b"missing":
            continue
        size = int(header[-1])
        contents[path] = data[at : at + size]
        at += size + 1
    return contents


def has_a_commit(root: Path) -> bool:
    try:
        git(root, "rev-parse", "--verify", "--quiet", "HEAD")
    except SetupError:
        return False
    return True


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


def find_same_on_server(root: Path, branch: str) -> str:
    """
    The branch on a Git server that belongs to this one, both by their whole names: the one that it follows, or else one
    with the same name. As last seen here, and empty when there is none.
    """
    name = branch.removeprefix("refs/heads/")
    follows = git(root, "for-each-ref", "--format=%(upstream)", branch).decode().split()
    remotes = sorted(git(root, "remote").decode().split(), key=lambda remote: remote != "origin")
    places = [*follows, *(f"refs/remotes/{remote}/{name}" for remote in remotes)]
    there = {*git(root, "for-each-ref", "--format=%(refname)", "refs/remotes").decode().splitlines()}
    return next((place for place in places if place in there), "")


def find_commit_on_a_branch(root: Path) -> str | None:
    if not has_a_commit(root) or not git(root, "for-each-ref", "--contains", "HEAD", "refs/heads"):
        return None
    return git(root, "rev-parse", "--short=12", "HEAD").decode().strip()


SERVER = re.compile(r"^(?:[\w+.-]+://[^/]*/|[^/:]+:)")  # the start of https://host/owner/repo and git@host:owner/repo

# What the commit changes. A file announced with git add -N isn't part of it.
STAGED = ("diff-index", "--cached", "--find-renames", "--ita-invisible-in-index")


class Hunk(NamedTuple):
    """
    Lines that a commit replaces, and what it puts there. Each part ends before its end line.
    """

    old: int
    old_end: int
    new: int
    new_end: int


WHOLE_FILE = Hunk(1, sys.maxsize, 1, sys.maxsize)
END_OF_FILE = Hunk(sys.maxsize, sys.maxsize, sys.maxsize, sys.maxsize)


class Change(NamedTuple):
    """
    What a commit changes, compared with one parent. A renamed file goes by its new path.
    """

    before: dict[str, str]
    now: dict[str, str]
    hunks: dict[str, list[Hunk]]
    came: set[str]  # new paths, of files and of folders
    origins: dict[str, set[str]]  # new path to the old paths of the files that moved to it, or into it


def read_setting(root: Path, *args: str) -> str:
    try:
        return git(root, "config", *args).decode().rstrip("\n")
    except SetupError:
        return ""  # not set


# Here and not in try_out_place, because every job asks find_main_folder where it keeps things. A day follows the
# first, in the name of a try-out's branch and at the end of its folder's name. The branch follows the second.
TRY_OUT = "home-keeper-try-out-"
TRY_OUT_MARKS = "refs/home-keeper/"


def find_main_folder(root: Path) -> Path:
    """
    Where home-keeper keeps things, the same in every worktree. Only a try-out keeps to itself, because nothing of it
    may come in the person's own folder.
    """
    return root.resolve() if is_try_out(root) else find_project_folder(root)


def is_try_out(root: Path) -> bool:
    _, found, day = root.resolve().name.rpartition(TRY_OUT)
    return bool(found and is_added_worktree(root) and find_commit(root, f"{TRY_OUT_MARKS}{TRY_OUT}{day}"))


def find_project_folder(root: Path) -> Path:
    """
    The one that all worktrees belong to, a try-out too. Its name is what the person calls the project.
    """
    folder = find_shared_git_folder(root)
    return folder.parent if folder.name == ".git" else folder


@cache
def find_shared_git_folder(root: Path) -> Path:
    return (root / ask_for_path(root, "--git-common-dir")).resolve()


def is_added_worktree(root: Path) -> bool:
    """
    Not the main folder, but one that "git worktree add" made. It has the same hooks.
    """
    return (root / ask_for_path(root, "--git-dir")).resolve() != find_shared_git_folder(root)


def find_places(root: Path) -> list[Path]:
    """
    Where something can be kept: the main folder, because a worktree goes one day, and its folder with it. Or else this
    worktree, because in a sandbox the main folder can be closed.
    """
    return list(dict.fromkeys((find_main_folder(root), root.resolve())))


def find_parents(root: Path) -> list[str]:
    """
    What the next commit is compared with. A merge has more than one parent, and what any of them has is not new.
    """
    if not has_a_commit(root):
        return [git(root, "hash-object", "-t", "tree", "--stdin", stdin=b"").decode().strip()]  # nothing at all
    merging = find_in_git_folder(root, "MERGE_HEAD")
    return ["HEAD", *(merging.read_text(encoding="utf-8").split() if merging.is_file() else [])]


def compare_with(parent: str, commit: str, *shown: str) -> tuple[str, ...]:
    """
    What to ask Git: how a commit differs from this parent, or what is staged when there is no commit yet.
    """
    if commit:
        return ("diff-tree", "-r", "--find-renames", *shown, parent, commit)
    return (*STAGED, *shown, parent)


def read_change(root: Path, parent: str, commit: str = "") -> Change:
    """
    Without a commit: what is staged, which is the one that comes next.
    """
    before_ids: dict[str, str] = {}
    now_ids: dict[str, str] = {}
    origins: dict[str, set[str]] = defaultdict(set)
    old_files = set(split_names(git(root, "ls-tree", "-r", "-z", "--name-only", parent)))
    files = set(old_files)
    fields = iter(split_names(git(root, *compare_with(parent, commit, "--raw", "-z"))))
    for field in fields:
        _, _, old_id, new_id, status = field.split()
        path = next(fields)
        files.discard(path)
        if status.startswith("R"):
            old_path, path = path, next(fields)
            for new_path in with_folders({path}):
                origins[new_path].add(old_path)
        if status != "D":
            files.add(path)
        before_ids[path], now_ids[path] = old_id, new_id
    texts = read_blobs(root, sorted({*before_ids.values(), *now_ids.values()}), "")
    texts = {blob: text for blob, text in texts.items() if "\0" not in text}  # the others are not text
    found = read_hunks(root, parent, commit)
    return Change(
        before={path: texts[blob] for path, blob in before_ids.items() if blob in texts},
        now={path: texts[blob] for path, blob in now_ids.items() if blob in texts},
        hunks={
            path: [] if blob == now_ids[path] else found.get((blob, now_ids[path]), [WHOLE_FILE])
            for path, blob in before_ids.items()
        },
        came=with_folders(files) - with_folders(old_files),
        origins=origins,
    )


def read_hunks(root: Path, parent: str, commit: str) -> dict[tuple[str, str], list[Hunk]]:
    """
    Which lines changed, for each pair of the ids that git gives a file before and after.
    """
    shown = ("--patch", "--unified=0", "--full-index", "--no-ext-diff", "--no-textconv")
    patch = git(root, *compare_with(parent, commit, *shown))
    hunks: dict[tuple[str, str], list[Hunk]] = {}
    current: list[Hunk] = []
    for found in re.finditer(
        rb"^(?:index (\w+)\.\.(\w+)|@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@)", patch, re.MULTILINE
    ):
        if found[1]:
            current = hunks.setdefault((found[1].decode(), found[2].decode()), [])
            current.clear()
        else:
            ends: list[int] = []
            for start, length in ((int(found[3]), int(found[4] or 1)), (int(found[5]), int(found[6] or 1))):
                first = start if length else start + 1  # with no lines, git gives the line before
                ends += [first, first + length]
            current.append(Hunk(*ends))
    return {pair: found for pair, found in hunks.items() if found}


def with_folders(files: set[str]) -> set[str]:
    paths = set(files)
    for path in files:
        folder = posixpath.dirname(path)
        while folder and folder not in paths:
            paths.add(folder)
            folder = posixpath.dirname(folder)
    return paths


def read_changes(root: Path) -> list[Change]:
    return [read_change(root, parent) for parent in find_parents(root)]


def find_changed_files(root: Path) -> dict[str, str]:
    """
    Every file that isn't as in the last commit, with Git's two letters for what happened to it.
    """
    status = ("--no-optional-locks", "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all")
    return {entry[3:]: entry[:2] for entry in split_names(git(root, *status))}


def find_worktrees(root: Path) -> list[Path]:
    listed = git(root, "worktree", "list", "--porcelain").decode(errors="replace")
    return [Path(line[len("worktree ") :]).resolve() for line in listed.splitlines() if line.startswith("worktree ")]


def name_folder(root: Path) -> str:
    return Path(os.path.relpath(root.resolve(), find_main_folder(root))).as_posix()


def find_ignored(root: Path, paths: list[str]) -> list[str]:
    """
    Those that Git leaves out of each commit. One after the other, because Git gives no answer at all when it can't
    tell for one of them.
    """
    found = []
    for path in paths:
        with suppress(SetupError):  # which is how Git says no
            git(root, "check-ignore", "--quiet", "--", path)
            found.append(path)
    return found


def find_empty_tree(root: Path) -> str:
    return git(root, "hash-object", "-t", "tree", "--stdin", stdin=b"").decode().strip()


def find_commit(root: Path, name: str) -> str:
    with suppress(SetupError, ValueError):  # what isn't there, or can't be a name
        return git(root, "rev-parse", "--verify", "--quiet", "--end-of-options", f"{name}^{{commit}}").decode().strip()
    return ""
