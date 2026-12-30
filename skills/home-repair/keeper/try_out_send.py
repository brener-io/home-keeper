"""
Sends the starting point of a try-out to the Git server, and deletes it there again.
"""

from __future__ import annotations

import os
import re
import shlex
from collections.abc import Mapping
from pathlib import Path
from typing import NamedTuple

from keeper.commit_names import find_names_in_commits
from keeper.errors import SetupError
from keeper.git import Answer, ask_server, find_commit, git, read_setting
from keeper.names import NoNames, Place, PrivateName, hide, list_names, read_private
from keeper.settings import PYTHON, STARTER
from keeper.try_out_place import (
    TryOut,
    find_server_with_copy,
    find_try_out,
    is_same_folder,
    refuse_when_sent_elsewhere,
)
from keeper.try_out_view import COMMAND, tell_there_is_none
from keeper.wording import count_as

SEND = f"{COMMAND} send"
STAYS_HERE = "The try-out goes on with the starting point on this computer."
STALE = "(stale info)"  # what Git says when a branch isn't as we said it is
# Seconds for a send. A long history and the project's own checks take their time, and Claude Code stops a command after
# ten minutes.
LONGEST = 540
MOST_LINES = 10  # of what Git says when it fails
# Only this one branch goes, whatever the person's own settings add to a push.
PUSH = ("push", "--porcelain", "--no-follow-tags", "--recurse-submodules=no")
LOGIN = re.compile(r"(?<=://)[^/@\s]+@")  # in an address, where it can hold a password


class Server(NamedTuple):
    name: str
    addresses: list[str]

    def __str__(self) -> str:
        return f"{self.name} ({' and '.join(LOGIN.sub('', address) for address in self.addresses)})"


def send_starting_point(root: Path, applies: bool, has_no_names: bool, seconds: int, env: Mapping[str, str]) -> int:
    """
    Without the yes it only says what the person has to know before they answer.
    """
    one = find_one(root, env)
    if not one:
        return 0
    before = find_server_with_copy(root, one)
    server = Server(before, find_addresses(root, before)) if before else find_server(root)
    if not server:
        return 0
    if before and not applies:
        print(f"The starting point was sent to {server} already, as {one.starting_point}.")
        print(f"If that was stopped halfway, this sends it when it isn't there yet: {SEND} --apply")
        return 0
    listed = git(root, "rev-list", "--reverse", one.starting_ref, "--not", f"--remotes={server.name}")
    commits = listed.decode().split()
    if not applies:
        tell_what_it_means(one, server, len(commits))
    try:
        names = read_private(root)
    except NoNames as reason:
        names = []
        if not has_no_names:
            print(f"Private names weren't looked for: {reason}.")
            print("Nothing was sent. Agents: ask the person first which names must stay out of this project.")
            print(f"Only when they say that there are none: {SEND} --without-names")
            return 1 if applies else 0
    found = find_names_in_commits(root, names, commits)
    if found:
        tell_names(root, names, found)
        return 1 if applies else 0
    if applies:
        return push(root, one, server, names, seconds)
    if names:
        print("No private name is in those commits or in their messages.")
    print(f"Nothing was sent. After the person's yes to this: {SEND} --apply{'' if names else ' --without-names'}")
    return 0


def delete_sent_copy(root: Path, applies: bool, seconds: int, env: Mapping[str, str]) -> int:
    """
    Only the branch that was sent from here, and only while it is as it was sent.
    """
    one = find_one(root, env)
    name = find_server_with_copy(root, one) if one else ""
    if not (one and name):
        if one:
            print("The starting point wasn't sent to a Git server from here, so there is nothing to delete there.")
        return 0
    where = f"{one.starting_point} on {Server(name, find_addresses(root, name))}"
    if not applies:
        print(f"This goes for everybody who uses that server: {where}. The starting point on this computer stays.")
        print(f"Nothing was deleted. After the person's yes to this: {SEND} --delete --apply")
        return 0
    lease = f"--force-with-lease={one.starting_ref}:{find_commit(root, one.starting_ref)}"
    answer = ask_server(root, *PUSH, lease, name, f":{one.starting_ref}", seconds=seconds)
    if answer.code:
        left = ask_server(root, "ls-remote", name, one.starting_ref, seconds=seconds)
        if left.code == 0 and not left.said.strip():
            forget_copy(root, one)
            print(f"There is no {where} any more, so there was nothing to delete.")
            return 0
    if answer.code == 0:
        forget_copy(root, one)
        print(f"Deleted {where}.")
        return 0
    if STALE in answer.said:
        print(f"Not deleted: {where} isn't as it was sent any more. Somebody can have work in it, so it stays.")
    else:
        print(f"Not deleted: {where}. {explain(answer, seconds)}")
    return 1


# What the person hears


def tell_what_it_means(one: TryOut, server: Server, commits: int) -> None:
    print("The starting point can go to the Git server too, so that it is still there when this computer breaks.")
    print(f"  server: {server}")
    print(f"  branch: {one.starting_point}")
    print(f"  commits that aren't there yet: {commits}, as far as this computer knows")
    print("Others who can read that server can then read those commits, also those that nobody has seen yet.")
    print("A new branch there can start the project's own automatic builds.")
    print("Work that isn't committed isn't in it.")


def tell_names(root: Path, names: list[PrivateName], found: dict[int, list[Place]]) -> None:
    print(list_names("the starting point wasn't sent, because its commits have private names", names, found))
    print("  Those commits are made already, so nothing can be taken out of them here.")
    lines = [str(line) for line in found if line]
    if 0 in found:
        print(f"  Where the list is kept can't be called fine. {STAYS_HERE}")
        return
    # Not as a message to the agent, because no hook of a try-out hears it. And the person's own folder has no copy yet.
    print("  Agents: ask the person whether this project may have each of them. After a no, it isn't sent, and the")
    print("  try-out goes on. For a yes, they run this in a new terminal window that no agent started:")
    print(f"    cd {shlex.quote(str(root))} && {PYTHON} {shlex.quote(str(STARTER))} fine {' '.join(lines)}")
    print(f"  Then ask about the sending itself, with what this says now: {SEND}")


def explain(answer: Answer, seconds: int) -> str:
    """
    In Git's own words, or those of the project's hook.
    """
    if answer.code is None:
        return f"It took longer than {count_as(seconds, 'second')}. It may have waited for a login."
    refused = [line.split("\t")[-1] for line in answer.said.splitlines() if line.startswith("!")]
    said = [LOGIN.sub("", line) for line in (*answer.wrong.splitlines(), *refused) if line.strip()]
    return "\n".join(["Git says:", *(f"  {line}" for line in said[-MOST_LINES:])])


# Where it goes


def find_one(root: Path, env: Mapping[str, str]) -> TryOut | None:
    refuse_when_sent_elsewhere(env)
    one = find_try_out(root)
    if not one:
        tell_there_is_none()
        return None
    if is_same_folder(root, one.folder):
        raise SetupError("this is the folder of the try-out itself. Run this from your own folder.")
    if not (one.setup and find_commit(root, one.starting_ref)):
        raise SetupError("this try-out has no starting point, or was stopped while it was being made. Remove it first.")
    return one


def find_server(root: Path) -> Server | None:
    """
    Where Git pushes the branch that the person is on. Says it when there is no such place.
    """
    known = git(root, "remote").decode().split()
    if not known:
        print(f"This project has no Git server, so there is nothing to ask. {STAYS_HERE}")
        return None
    branch = os.fsdecode(git(root, "rev-parse", "--symbolic-full-name", "HEAD")).strip()
    chosen = git(root, "for-each-ref", "--format=%(push:remotename)", branch).decode().strip()
    if chosen in ("", "."):  # nobody chose for this branch, or it follows another one on this computer
        usual = known[0] if len(known) == 1 else "origin"
        chosen = read_setting(root, "--get", "remote.pushDefault") or usual
    if chosen in known:
        return Server(chosen, find_addresses(root, chosen))
    print(f"None of this project's Git servers ({', '.join(known)}) is where Git sends the branch that is open here.")
    print(f"So there is nothing to ask. {STAYS_HERE}")
    return None


def find_addresses(root: Path, name: str) -> list[str]:
    """
    One server can have several, and a push goes to all of them.
    """
    return git(root, "remote", "get-url", "--push", "--all", name).decode(errors="replace").splitlines()


# Sending


def push(root: Path, one: TryOut, server: Server, names: list[PrivateName], seconds: int) -> int:
    was_known = bool(find_server_with_copy(root, one))
    # Before the push, so that a copy on the server is never there without anybody knowing it.
    remember_copy(root, one, server.name)
    # With nothing after the colon, Git refuses when the server has a branch with this name already.
    lease = f"--force-with-lease={one.starting_ref}:"
    answer = ask_server(root, *PUSH, lease, server.name, f"{one.starting_ref}:{one.starting_ref}", seconds=seconds)
    results = {line[0] for line in answer.said.splitlines() if "\t" in line}
    if answer.code == 0 and ("*" in results or was_known):
        print(f"The starting point is on {server} now, as {one.starting_point}.")
        return 0
    if answer.code is not None and "*" not in results and not was_known:
        forget_copy(root, one)
    if answer.code == 0 or STALE in answer.said:
        print(f"The starting point wasn't sent: {server} has a branch {one.starting_point} already, which stays.")
    elif "*" in results:
        print(f"The starting point is only on a part of {server}. {hide(explain(answer, seconds), names)}")
    elif answer.code is None:
        print(f"It isn't known whether the starting point is on {server}. {explain(answer, seconds)}")
        print(f"To try again, with more time: {SEND} --apply --seconds {seconds * 6}")
    else:
        print(f"The starting point wasn't sent to {server}. {hide(explain(answer, seconds), names)}")
    print(STAYS_HERE)
    return 1


def remember_copy(root: Path, one: TryOut, server: str) -> None:
    """
    The way Git itself does for a branch that has one on a server. It goes away together with the branch.
    """
    git(root, "config", f"branch.{one.starting_point}.remote", server)
    git(root, "config", f"branch.{one.starting_point}.merge", one.starting_ref)


def forget_copy(root: Path, one: TryOut) -> None:
    git(root, "config", "--remove-section", f"branch.{one.starting_point}")
