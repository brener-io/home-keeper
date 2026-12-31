"""
What a push sends, by its command or by what Git tells its hook.
"""

from __future__ import annotations

import re
import shlex
from collections import deque
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import NamedTuple

from keeper.git import find_commit, find_root, git, read_setting
from keeper.paths import join_path
from keeper.shell import Shell, Text, find_program_name

RUNS_GIT = re.compile(r"\b(?:git|gh|glab)\b")  # most commands stop here
# Before the name of what git does, these take the word after them. -C is the folder that it works in.
GIT_FLAGS_WITH_A_WORD = ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env")
PUSH_FLAGS_WITH_A_WORD = ("-o", "--push-option", "--repo", "--receive-pack", "--exec")
PUSHES_NO_CODE = re.compile(r"--(?:delete|dry-run|help)|-[A-Za-z0-9]*[dnh][A-Za-z0-9]*")
PUSHES_EVERY_BRANCH = ("--all", "--branches", "--mirror")
ALIASES_DEEP = 5  # one may stand for another
SHELL_WORDS = ("if", "then", "elif", "else", "while", "until", "do", "!", "{", "(", "time")
SETS = re.compile(r"[A-Za-z_]\w*=")
STARTS_ANOTHER = (
    *("env", "sudo", "doas", "command", "exec", "nohup", "nice", "timeout", "gtimeout", "xargs", "caffeinate"),
    *("stdbuf", "setsid", "ssh-agent"),
)


class Push(NamedTuple):
    root: Path
    tips: list[str]  # of what goes out
    commits: bool  # the same command commits first


def find_pushes(shell: Shell, environment: Mapping[str, str], deep: int = 0) -> list[Push]:
    """
    The pushes among the commands that a shell runs. A script that isn't written in the command can hold more.
    """
    pushes: list[Push] = []
    commits = False
    for folder, words in shell.ran:
        name, given = find_program(words)
        if not name:
            continue
        if name == "git":
            folder, given = read_git(folder, given)
        root = find_root(folder if Path(folder).is_dir() else shell.start)  # a folder that is still to come
        act, rest = (given[0].written, given[1:]) if given else ("", [])
        alias = read_setting(root, "--get", f"alias.{act}") if name == "git" and act not in ("push", "commit") else ""
        if alias and deep < ALIASES_DEEP:
            line = alias[1:] if alias.startswith("!") else f"git {alias}"
            line = f"{line} {shlex.join(name_word(word) for word in rest)}"
            inner = Shell(line, str(root), environment)
            inner.read_commands()
            pushes += [
                push._replace(commits=push.commits or commits) for push in find_pushes(inner, environment, deep + 1)
            ]
        commits = commits or (name == "git" and act == "commit")
        if (name, act) == ("git", "push"):
            tips = find_tips(root, rest)
            pushes += [Push(root, tips, commits)] if tips else []
        elif name != "git" and pushes_too(name, given):
            pushes.append(Push(root, ["HEAD"], commits))
    return pushes


def find_program(words: list[Text]) -> tuple[str, list[Text]]:
    """
    Git, or a program that pushes with it, and the words after it. Nothing when the command is another one.
    """
    names = [find_program_name(word.written) for word in words]
    first = next((at for at, name in enumerate(names) if name not in SHELL_WORDS and not SETS.match(name)), 0)
    is_wrapped = names[first] in STARTS_ANOTHER
    for at, name in enumerate(names[first:], first):
        if name in ("git", "gh", "glab"):
            return name, words[at + 1 :]
        if not is_wrapped:
            break
    return "", []


def pushes_too(name: str, words: list[Text]) -> bool:
    """
    The current branch goes out with these.
    """
    given = [word.written for word in words]
    flags = {flag.partition("=")[0] for flag in given if flag.startswith("-")}
    if name == "gh":
        makes_a_request = given[:2] in (["pr", "create"], ["pr", "new"]) and not flags & {"--head", "-H", "--help"}
        return makes_a_request or (given[:2] in (["repo", "create"], ["repo", "new"]) and "--push" in flags)
    return given[:2] in (["mr", "create"], ["mr", "new"]) and bool(flags & {"--push", "--fill", "-f"})


def read_git(folder: str, words: list[Text]) -> tuple[str, list[Text]]:
    """
    The folder that git works in, and its words from what it does on.
    """
    rest = deque(words)
    while rest and rest[0].written.startswith("-"):
        flag = rest.popleft().written
        value = rest.popleft().written if flag in GIT_FLAGS_WITH_A_WORD and rest else ""
        folder = join_path(folder, value) if flag == "-C" else folder
    return folder, list(rest)


def find_tips(root: Path, words: list[Text]) -> list[str]:
    """
    The branches and commits that a push sends. None when it sends only tags, takes a branch away or tries it out.
    """
    flags: list[str] = []
    others: list[str] = []
    rest = deque(name_word(word) for word in words)
    while rest:
        word = rest.popleft()
        if not word.startswith("-"):
            others.append(word)
            continue
        flags.append(word)
        if word in PUSH_FLAGS_WITH_A_WORD and rest:
            rest.popleft()
    if any(PUSHES_NO_CODE.fullmatch(flag) for flag in flags):
        return []
    if set(flags) & set(PUSHES_EVERY_BRANCH):
        return git(root, "for-each-ref", "--format=%(refname)", "refs/heads").decode().split() or ["HEAD"]
    named = others[1:]  # the first is the server
    if not named:
        return [] if "--tags" in flags else ["HEAD"]
    tips = []
    for before, name in zip(["", *named], named):
        source = name.lstrip("+").partition(":")[0]
        if source and name != "tag" and before != "tag" and not is_tag(root, source):
            tips.append(source if find_commit(root, source) else "HEAD")
    return list(dict.fromkeys(tips))


def read_pushed(lines: Iterable[str]) -> list[str]:
    """
    The commits that go out, from what Git tells its hook on each line: a name and a commit here, and a name and a
    commit there. Somebody else's hook gives only a name.
    """
    tips = []
    for words in (line.split() for line in lines if line.strip()):
        commit, there = words[1:3] if len(words) > 2 else (words[0], "")
        if not there.startswith("refs/tags/") and set(commit) != {"0"}:
            tips.append(commit)
    return tips


def name_word(word: Text) -> str:
    """
    A word that only the shell knows, such as "$(git branch --show-current)", most often names the current branch.
    """
    return "HEAD" if word.missing or word.files else word.written


def is_tag(root: Path, name: str) -> bool:
    if name.startswith("refs/"):
        return name.startswith("refs/tags/")
    return not find_commit(root, f"refs/heads/{name}") and bool(find_commit(root, f"refs/tags/{name}"))
