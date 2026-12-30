"""
Adds up what a script does with a handoff, and what else it does, from each thing that was read in it.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from typing import NamedTuple

from keeper.paths import join_path
from keeper.shell import SHELLS, find_program_name

SAVES, GIVES, REMINDS = "saves one", "gives one back", "reminds of one"
DELETES, WRITES, PROGRAMS = "deletes other files", "writes other files", "runs other programs"
GIT, NETWORK = "changes something in Git", "uses the internet"
SHOWS, TOOLS_FOR_CODE, AI = "plays a sound or shows a message", "runs tests or other tools for code", "starts an AI"

OF_A_SESSION = "(?:session|conversation|chat|context|compact)"
SUMMARY = "(?:summar(?:y|ies)|recap)"
HANDOFF = re.compile(
    r"hand[-_ ]?(?:off|over)|resume[-_ ]?prompt"
    r"|(?:last|previous|earlier|next)[-_ ]?(?:session|conversation)"
    rf"|{OF_A_SESSION}s?[-_ /]?{SUMMARY}|{SUMMARY}[-_ /]?(?:of[-_ ])?(?:(?:the|this)[-_ ])?{OF_A_SESSION}",
    re.IGNORECASE,
)
# What a file is that only says that something was done: "handoff-asked-12", "handoff.log".
MARK = re.compile(
    r"(?:^|[-_.])(?:asked|remind\w*|warn\w*|shown|seen|nudg\w*|notif\w*|stamp|flag|lock|count\w*|state|done|pid|log"
    r"|tmp|temp|part)(?![a-z])",
    re.IGNORECASE,
)
FOR_A_WHILE = re.compile(r"^(?:/private)?/(?:tmp|var/folders)/|^/new file ")  # the last one is what mktemp makes
ASKS = re.compile(
    r"\b(?:run|type|write|make|create|save|prepare|update|generate|consider|remember|suggest|time (?:for|to))\b"
    rf".{{0,60}}?(?:{HANDOFF.pattern})",
    re.IGNORECASE,
)
FAILS = re.compile(r"\b(?:fail\w*|could ?n[o']?t|could not|can ?not|can't|unable|errors?|no)\b", re.IGNORECASE)
END_OF_SENTENCE = re.compile(r"[.!?;]\s|\n")

OF_THE_COMPUTER = ("/bin/", "/usr/", "/sbin/", "/dev/", "/opt/")  # programs and devices that nobody wrote for a hook
PYTHON = re.compile(r"(?:python|pypy)[\d.]*|py")
OTHER_LANGUAGES = ("node", "deno", "bun", "tsx", "ts-node", "ruby", "perl", "php", "pwsh", "powershell")
# They start the program that is named after them.
BEFORE_A_PROGRAM = (
    "env",
    "exec",
    "command",
    "builtin",
    "nohup",
    "setsid",
    "nice",
    "sudo",
    "timeout",
    "gtimeout",
    "time",
)
NO_PROGRAM = re.compile(r"-.*|\w+=.*|\d+[smhd]?", re.DOTALL)  # what can stand between those two
HARMLESS = {
    *("true", "false", ":", "test", "[", "exit", "return", "break", "continue", "set", "shopt", "unset", "wait"),
    *("export", "local", "declare", "readonly", "typeset", "shift", "read", "umask", "ulimit", "type", "which", "hash"),
    *("echo", "printf", "cat", "head", "tail", "sed", "awk", "gawk", "grep", "egrep", "rg", "jq", "cut", "tr", "sort"),
    *("uniq", "tac", "rev", "nl", "fold", "fmt", "wc", "tee", "xargs", "seq", "diff", "cmp", "comm", "paste", "column"),
    *("ls", "find", "stat", "file", "du", "basename", "dirname", "realpath", "readlink", "pwd", "cd", "pushd", "popd"),
    *(
        "date",
        "sleep",
        "mktemp",
        "mkdir",
        "touch",
        "chmod",
        "hostname",
        "whoami",
        "id",
        "uname",
        "ps",
        "tty",
        "getopts",
    ),
    *("md5", "md5sum", "shasum", "sha1sum", "sha256sum", "base64", "tput"),
}
KINDS = {
    **dict.fromkeys(("curl", "wget", "ssh", "scp", "sftp", "nc", "rsync", "http", "gh", "glab", "aws"), NETWORK),
    **dict.fromkeys(("afplay", "say", "osascript", "notify-send", "terminal-notifier", "paplay", "aplay"), SHOWS),
    **dict.fromkeys(("claude", "codex", "gemini", "ollama", "llm", "aider"), AI),
    **dict.fromkeys(("npm", "npx", "pnpm", "yarn", "make", "just", "cargo", "go", "tsc", "eslint"), TOOLS_FOR_CODE),
    **dict.fromkeys(("prettier", "biome", "pytest", "ruff", "black", "mypy", "pyright", "uv", "uvx"), TOOLS_FOR_CODE),
    **dict.fromkeys(("pre-commit", "tox", "mvn", "gradle", "dotnet", "swift", "xcodebuild"), TOOLS_FOR_CODE),
}
GIT_ONLY_READS = {
    *("status", "log", "diff", "show", "rev-parse", "rev-list", "describe", "ls-files", "ls-tree", "symbolic-ref"),
    *("merge-base", "name-rev", "for-each-ref", "cat-file", "blame", "shortlog", "grep", "version"),
}
# These read only with one of these words, or with none at all.
GIT_READS_WITH = {
    "branch": ("--show-current", "--list", "-a", "-v", "-vv"),
    "remote": ("-v", "get-url", "show"),
    "config": ("--get", "--list", "-l", "get", "list"),
    "worktree": ("list",),
    "stash": ("list", "show"),
}


class Part(NamedTuple):
    """
    A script that is still to be read: a file, or a text inside another script.
    """

    language: str = ""  # "sh" or "python". Empty when the file has to say it
    place: str = ""
    text: str = ""


class Seen:
    """
    All that was seen in a script and in what it starts.
    """

    def __init__(self, root: str, folders: Iterable[str]) -> None:
        self.root = root
        self.folders = sorted({root, *folders}, key=len, reverse=True)  # their own names say nothing about a file
        self.does: set[str] = set()
        self.besides: set[str] = set()
        self.is_all_read = True
        self.parts: list[Part] = []

    def is_handoff(self, place: str) -> bool:
        return bool(HANDOFF.search(self.shorten(place))) and not is_mark(place)

    def shorten(self, place: str) -> str:
        return next((place[len(folder) :] for folder in self.folders if place.startswith(f"{folder}/")), place)

    def is_for_a_while(self, place: str) -> bool:
        """
        Whether it is in a folder of the computer for temporary files. A project can be in there too.
        """
        return self.shorten(place) == place and bool(FOR_A_WHILE.match(place))

    def add_file(self, place: str, text: str | None = None) -> None:
        """
        It writes a file. The place is empty, and the text None, when they can't be known.
        """
        if place.startswith("/dev/"):
            return
        if HANDOFF.search(self.shorten(place)):
            is_only_a_mark = is_mark(place) or (text is not None and re.fullmatch(r"[\d\s.]*", text))
            self.does |= set() if is_only_a_mark else {SAVES}
        elif not place:
            self.is_all_read = False
        elif not self.is_for_a_while(place):
            self.besides.add(WRITES)

    def add_move(self, before: str, after: str) -> None:
        """
        It copies or moves a file. An old handoff that gets another place is part of keeping handoffs.
        """
        if not (self.is_handoff(before) and self.is_handoff(after)):
            self.add_file(after)

    def add_deleted(self, place: str) -> None:
        if not place:
            self.is_all_read = False
        elif not (HANDOFF.search(self.shorten(place)) or self.is_for_a_while(place)):
            self.besides.add(DELETES)

    def add_output(self, text: str, holds_a_handoff: bool = False) -> None:
        """
        What the tool, the agent or the person gets from it.
        """
        if holds_a_handoff:
            self.does.add(GIVES)
        if any(ASKS.search(said) and not FAILS.search(said) for said in END_OF_SENTENCE.split(text)):
            self.does.add(REMINDS)

    def add_program(self, words: list[str], given: str = "", locate: Callable[[str], str] | None = None) -> None:
        """
        It starts a program, with this on its standard input.
        """
        locate = locate or (lambda path: join_path(self.root, path))
        while words and (find_program_name(words[0]) in BEFORE_A_PROGRAM or NO_PROGRAM.fullmatch(words[0])):
            words = words[1:]
        if not words:
            return
        first, *rest = words
        name = find_program_name(first).lower()
        if name == "uv" and rest[:1] == ["run"]:
            self.add_program(["python3", *rest[1:]] if find_scripts(rest, ".py") else rest[1:], given, locate)
        elif PYTHON.fullmatch(name) or name in SHELLS:
            self.parts.append(self.find_part("sh" if name in SHELLS else "python", rest, given, locate))
        elif name in OTHER_LANGUAGES or not first:  # not even its name can be known, as in "$program" keep.py
            found = find_scripts(rest)
            self.parts += [Part("", locate(script)) for script in found]
            self.is_all_read = self.is_all_read and bool(found)
        elif name == "git":
            self.besides |= set() if only_reads(rest) else {GIT}
        elif name in KINDS:
            self.add_kind(KINDS[name], " ".join([*rest, given]))
        elif name in HARMLESS:
            return
        elif re.search(r"[\\/]", first) and not first.startswith(OF_THE_COMPUTER):
            self.parts.append(Part("", locate(first)))
        else:
            self.besides.add(PROGRAMS)

    def add_kind(self, kind: str, said: str) -> None:
        if kind not in (SHOWS, AI) or not HANDOFF.search(said):
            self.besides.add(kind)
        elif kind == SHOWS:
            self.add_output(said)

    def find_part(self, language: str, words: list[str], given: str, locate: Callable[[str], str]) -> Part:
        """
        The script that a shell or Python is started with.
        """
        while words and words[0].startswith("-"):
            flag, *words = words
            if re.fullmatch(r"-[a-zA-Z]*c", flag):
                return Part(language, text=words[0] if words else "")
            if flag in ("-m", "-"):
                return Part(language, text=given if flag == "-" else "")
        return Part(language, place=locate(words[0])) if words and words[0] else Part(language, text=given)


def is_mark(place: str) -> bool:
    return bool(MARK.search(re.split(r"[\\/]", place)[-1]))


def find_scripts(
    words: list[str], ends: str | tuple[str, ...] = (".py", ".sh", ".bash", ".js", ".mjs", ".ts", ".rb")
) -> list[str]:
    return [word for word in words if word.endswith(ends)][:1]


def only_reads(words: list[str]) -> bool:
    """
    Whether Git changes nothing with these words.
    """
    while words and words[0].startswith("-"):
        words = words[2:] if words[0] in ("-C", "-c") else words[1:]
    act, *rest = words or ["version"]
    return act in GIT_ONLY_READS or (act in GIT_READS_WITH and (not rest or rest[0] in GIT_READS_WITH[act]))
