"""
Puts home-keeper's line into a Git hook that somebody else wrote, and takes it out so that the hook still runs.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from keeper.agent_hooks.git_hooks import HOOKS, GitHook

SHELLS = ("sh", "bash", "dash", "ksh", "zsh")  # that understand the line
OWN_LINES = {line for hook in HOOKS for line in hook.lines}

# A shell refuses the whole hook when nothing is left between two of these.
OPENS = re.compile(r"(^|[\s;&|(])(then|else|do|if|elif|while|until|!)$|[{(]$")
CLOSES = re.compile(r"(fi|else|elif|done|then|do)\b|[})]")
GOES_ON = ("&&", "|")  # at the end of a line: the command on the next one belongs to it
NOTHING = ":"  # the command of a shell that does nothing


class WithLine(NamedTuple):
    text: bytes
    said: str
    is_older: bool  # a line of home-keeper was there already
    reason: str  # why it can't be done, or nothing


class WithoutLine(NamedTuple):
    text: str
    has_nothing: bool  # a command that does nothing came in the place of a line
    is_left: bool  # a line is still there, because the hook may not run without it


def put_line_in(text: bytes, hook: GitHook) -> WithLine:
    """
    Somebody else's hook with today's line in it: in place of an older one, or else before anything that can stop the
    hook. Nothing else changes, so that `take_out` gives back the same hook.
    """
    lines = text.splitlines(keepends=True)
    new = hook.lines[0].encode()
    if f"home_keeper.py {hook.command}".encode() in text:
        older = {line.encode() for line in hook.lines[1:]}
        if not any(line.strip() in older for line in lines):
            return WithLine(text, "", True, "somebody changed home-keeper's line in it")
        now = b"".join(line.replace(line.strip(), new) if line.strip() in older else line for line in lines)
        return WithLine(now, f"Renewed the {hook.name} check in the hook that was there", True, "")
    has_first = text.startswith(b"#!")
    words = lines[0][2:].decode(errors="replace").split() if has_first else ["sh"]  # Git starts such a hook with sh
    if b"\0" in text or not any(word.rpartition("/")[2] in SHELLS for word in words):
        return WithLine(text, "", False, "it isn't a shell script")
    at = 1 if has_first else 0
    first = [line if line.endswith(b"\n") else line + b"\n" for line in lines[:at]]
    where = "second" if has_first else "first"
    said = f"Added the {hook.name} check to the hook that was there, as its {where} line"
    return WithLine(b"".join([*first, new + b"\n", *lines[at:]]), said, False, "")


def take_out(text: str) -> str:
    """
    A hook without what home-keeper put in it, which is nothing at all when home-keeper made it.
    """
    if any(text.replace("\r\n", "\n") in hook.scripts for hook in HOOKS):
        return ""
    return take_lines_out(text).text


def take_lines_out(text: str) -> WithoutLine:
    """
    Somebody can have moved a line to where the shell needs a command, such as alone between `then` and `fi`.
    """
    lines = text.splitlines(keepends=True)
    kept: list[str] = []
    has_nothing = is_left = False
    for number, line in enumerate(lines):
        if line.strip() not in OWN_LINES:
            kept.append(line)
            continue
        before = next((one for one in reversed(kept) if is_command(one)), "").strip()
        after = next((one for one in lines[number + 1 :] if is_command(one) and one.strip() not in OWN_LINES), "")
        if needs_command(before, after.strip()):
            kept.append(line.replace(line.strip(), NOTHING))
            has_nothing = True
        elif kept and goes_on_with_backslash(kept[-1]):
            kept.append(line)
            is_left = True
    return WithoutLine("".join(kept), has_nothing, is_left)


def is_command(line: str) -> bool:
    return bool(line.strip()) and not line.lstrip().startswith("#")


def needs_command(before: str, after: str) -> bool:
    """
    Whether the shell wants a command between these two. A yes too many only leaves a command that does nothing.
    """
    before = before.rstrip("\\").rstrip()
    ends = (before, re.sub(r"\s#.*$", "", before).rstrip())  # as it is, and without a remark at its end
    if any(end.endswith(GOES_ON) for end in ends):
        return True
    return any(OPENS.search(end) for end in ends) and (not after or bool(CLOSES.match(after)))


def goes_on_with_backslash(line: str) -> bool:
    line = line.rstrip("\r\n")
    return is_command(line) and (len(line) - len(line.rstrip("\\"))) % 2 == 1
