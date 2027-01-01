"""
Sends the starting point of a try-out to the Git server, and deletes it there again.
"""

from __future__ import annotations

import os
import re
import shlex
from pathlib import Path
from typing import NamedTuple

from keeper.errors import SetupError
from keeper.git import Answer, ask_server, find_commit, git, read_setting
from keeper.privacy.commit_names import find_names_in_commits
from keeper.privacy.names import NoNames, Place, PrivateName, hide, hide_in_a_hook, list_names, read_private
from keeper.settings import PYTHON, STARTER
from keeper.try_out_place import (
    TryOut,
    find_copies_left,
    find_server_with_copy,
    find_try_out,
    is_same_folder,
)
from keeper.try_outs.view import COMMAND, tell_copy_that_is_left, tell_there_is_none
from keeper.wording import count_as

SEND = f"{COMMAND} send"
STAYS_HERE = "The try-out goes on with the starting point on this computer."
STALE = "(stale info)"  # what Git says when a branch isn't as we said it is
# Seconds for a send. A long history and the project's own checks take their time, and Claude Code stops a command after
# ten minutes.
LONGEST = 540
LONGEST_LOOK = 60  # to ask one address what it has
MOST_COMMITS = 10  # that are named, of those that go along
MOST_LINES = 10  # of what Git says when it fails, and as many of the project's hook
# Only this one branch goes, whatever the person's own settings add to a push.
PUSH = ("push", "--porcelain", "--no-follow-tags", "--recurse-submodules=no")
# How it went at one address, in the report that --porcelain asks for: a sign, the branch and a few words
RESULT = re.compile(r"([-+*=! ])\t\S*:refs/heads/\S+\t(.*)")
# Who logs in, at the start of an address, often with a password. Both can have an "@" in them, so this goes on to the
# last one before the path. A colon without a port after it means that the password has a slash in it too.
LOGIN = re.compile(r"(?<=://)(?:[^/]*:(?!\d*(?:/|$))[^/@\]]*/.*@|[^/]*@)|^[^/:]*@(?=[^/:]*:)")
LOGIN_IN_TEXT = re.compile(r"(?<=://)[^/\s]+@")
# A password that starts with digits and a slash looks like a port with a path behind it. It can be either one, so the
# name before it stays. An "@" right after a slash is taken for the start of a folder's name.
LIKE_A_PORT = re.compile(r"(?<=://)(?:[^/]*@)?([^/@:]+):((\d+)/.*[^/])@(?=[^/@]+/)")


def show(address: str) -> str:
    hidden = LIKE_A_PORT.sub(r"\1:***@", address)
    return LOGIN.sub("", address) if hidden == address else hidden


class Server(NamedTuple):
    name: str
    addresses: list[str]  # where a push goes, which can be several places
    fetches_from: str

    @property
    def is_known(self) -> bool:
        """
        Git's own note of what the server has is about the address that it fetches from. Any other can have less.
        """
        return set(self.addresses) == {self.fetches_from}

    def __str__(self) -> str:
        return f"{self.name} ({' and '.join(map(show, self.addresses))})"


class Report(NamedTuple):
    signs: set[str]  # one for each address: "*" for a new branch, "-" for a deleted one, "!" for a refusal
    refusals: list[str]
    others: list[str]  # what the project's hook printed, which Git passes on in between


def send_starting_point(root: Path, applies: bool, has_no_names: bool, seconds: int) -> int:
    """
    Without the yes it only says what the person has to know before they answer.
    """
    one = find_one(root)
    if not one:
        return 0
    before = find_server_with_copy(root, one)
    server = read_server(root, before) if before else find_server(root)
    if not server:
        return 0
    if before and not applies:
        if tell_where_it_is_missing(root, one, server, seconds):
            print(f"To send it where it isn't yet: {SEND} --apply")
        else:
            print(f"The starting point is on {server} already, as {one.starting_point}.")
        return 0
    known = ("--not", f"--remotes={server.name}") if server.is_known else ()
    listed = git(root, "rev-list", "--reverse", one.starting_ref, *known)
    commits = listed.decode().split()
    names, no_names = [], ""
    try:
        names = read_private(root)
    except NoNames as reason:
        no_names = f"{reason}"
    if not applies:
        tell_what_it_means(one, server, len(commits), name_commits(root, one, known, names))
    if no_names:
        if not has_no_names:
            print(f"Private names weren't looked for: {no_names}.")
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


def delete_sent_copy(root: Path, applies: bool, seconds: int) -> int:
    """
    Only the branch that was sent from here, and only while it is as it was sent.
    """
    left = [] if find_try_out(root) else find_copies_left(root)
    if left:
        for server_name, branch in left:
            tell_copy_that_is_left(server_name, branch)
        print("Nothing was deleted.")
        return 0
    one = find_one(root)
    name = find_server_with_copy(root, one) if one else ""
    if not (one and name):
        if one:
            print("The starting point wasn't sent to a Git server from here, so there is nothing to delete there.")
        return 0
    server = read_server(root, name)
    where = f"{one.starting_point} on {server}"
    if not applies:
        print(f"This goes for everybody who uses that server: {where}. The starting point on this computer stays.")
        print(f"Nothing was deleted. After the person's yes to this: {SEND} --delete --apply")
        return 0
    sent = find_commit(root, one.starting_ref)
    lease = f"--force-with-lease={one.starting_ref}:{sent}"
    answer = ask_server(root, *PUSH, lease, name, f":{one.starting_ref}", seconds=seconds)
    if answer.code == 0:
        forget_copy(root, one)
        print(f"Deleted {where}.")
        return 0
    if answer.code is None:
        print(f"Not deleted: {where}. {explain(answer, server, seconds)}")
        return 1
    there = set()
    for address in server.addresses:
        commit = ask_for_branch(root, address, one.starting_ref, seconds)
        if commit is None:
            print(f"It isn't known whether {where} is gone: {show(address)} can't be asked now.")
            print(f"This computer remembers that it was sent. To try again later: {SEND} --delete --apply")
            print(hide_in_a_hook(root, explain(answer, server, seconds)))
            return 1
        there.add(commit)
    if there == {""}:
        forget_copy(root, one)
        # Of several addresses, those where it was gone already make the whole answer a failure.
        was_there = "-" in read_report(answer).signs
        print(f"Deleted {where}." if was_there else f"There is no {where} any more, so there was nothing to delete.")
        return 0
    if there - {"", sent}:
        print(f"Not deleted: {where} isn't as it was sent any more. Somebody can have work in it, so it stays.")
    else:
        print(f"Not deleted: {where}. {hide_in_a_hook(root, explain(answer, server, seconds))}")
    return 1


def ask_for_branch(root: Path, address: str, ref: str, seconds: int) -> str | None:
    """
    The commit that the branch has there. Empty when there is no such branch, and None when that can't be found out.
    """
    # A push took this address as it is. When Git would ask at another one instead, the answer says nothing.
    if git(root, "ls-remote", "--get-url", "--", address).decode(errors="replace").rstrip("\n") != address:
        return None
    answer = ask_server(root, "ls-remote", "--", address, ref, seconds=seconds)
    return answer.said.partition("\t")[0] if answer.code == 0 else None


# What the person hears


def tell_where_it_is_missing(root: Path, one: TryOut, server: Server, seconds: int) -> bool:
    """
    Of each address whether the starting point is there, unless all of them have it. Then it says nothing.
    """
    sent = find_commit(root, one.starting_ref)
    known = {sent: "it is there", "": "it isn't there", None: "not known, because it can't be asked now"}
    longest = min(seconds, LONGEST_LOOK)
    found = {address: ask_for_branch(root, address, one.starting_ref, longest) for address in server.addresses}
    if set(found.values()) == {sent}:
        return False
    print(f"Where the starting point is on the Git server {server.name}, as {one.starting_point}:")
    for address, commit in found.items():
        print(f"  - {known.get(commit, 'it is there, but not as it is here, and stays like that')}: {show(address)}")
    return True


def name_commits(root: Path, one: TryOut, known: tuple[str, ...], names: list[PrivateName]) -> list[str]:
    """
    The newest of those that go along, each by the first line of its message.
    """
    asked = ("log", f"-{MOST_COMMITS}", "--no-show-signature", "--format=%h %s", one.starting_ref, *known)
    return [hide(line, names) for line in git(root, *asked).decode(errors="replace").splitlines()]


def tell_what_it_means(one: TryOut, server: Server, commits: int, newest: list[str]) -> None:
    print("The starting point can go to the Git server too, so that it is still there when this computer breaks.")
    print(f"  server: {server}")
    print(f"  branch: {one.starting_point}")
    if server.is_known:
        print(f"  commits that aren't there yet: {commits}, as far as this computer knows")
    else:
        print(
            f"  commits that aren't there yet: {commits}, which is all of them. This computer can't know what is there"
        )
        print("  already, because Git doesn't push to the address that it fetches from.")
    for line in newest:
        print(f"    - {line}")
    if commits > MOST_COMMITS:
        but = f" --not --remotes={shlex.quote(server.name)}" if server.is_known else ""
        every = f"git log --oneline {one.starting_point}{but}"
        print(f"    - and {commits - MOST_COMMITS} more. To see all of them: {every}")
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


def explain(answer: Answer, server: Server, seconds: int) -> str:
    """
    In Git's own words, or those of the project's hook.
    """
    if answer.code is None:
        return f"It took longer than {count_as(seconds, 'second')}. It may have waited for a login."
    report = read_report(answer)
    git_says = [*answer.wrong.splitlines(), *report.refusals]
    shown = []
    for who, lines in (("The project's hook says:", report.others), ("Git says:", git_says)):
        said = [f"  {hide_logins(line, server)}" for line in lines if line.strip()]
        shown += [who, *said[-MOST_LINES:]] if said else []
    return "\n".join(shown)


def read_report(answer: Answer) -> Report:
    report = Report(set(), [], [])
    lines = answer.said.splitlines()
    for line, following in zip(lines, [*lines[1:], ""]):
        if found := RESULT.fullmatch(line):
            report.signs.add(found[1])
            if found[1] == "!":
                report.refusals.append(found[2])
        elif not (line == "Done" or (line.startswith("To ") and RESULT.fullmatch(following))):
            report.others.append(line)
    return report


def hide_logins(text: str, server: Server) -> str:
    """
    Git hides one itself, but only as far as the first "@".
    """
    for address in server.addresses:
        if found := LIKE_A_PORT.search(address):
            text = re.sub(rf"\bport {found[3]}\b", "port ***", text.replace(found[2], "***"))
        elif login := LOGIN.search(address):
            host = re.split("[/:]", address[login.end() :])[0]
            for part in (login[0], login[0].partition("@")[2]):
                text = text.replace(f"{part}{host}", host)
    return LOGIN_IN_TEXT.sub("", text)


# Where it goes


def find_one(root: Path) -> TryOut | None:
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
        return read_server(root, chosen)
    print(f"None of this project's Git servers ({', '.join(known)}) is where Git sends the branch that is open here.")
    print(f"So there is nothing to ask. {STAYS_HERE}")
    return None


def read_server(root: Path, name: str) -> Server:
    ask = ("remote", "get-url")
    addresses = git(root, *ask, "--push", "--all", name).decode(errors="replace").splitlines()
    return Server(name, addresses, git(root, *ask, name).decode(errors="replace").rstrip("\n"))


# Sending


def push(root: Path, one: TryOut, server: Server, names: list[PrivateName], seconds: int) -> int:
    was_known = bool(find_server_with_copy(root, one))
    # Before the push, so that a copy on the server is never there without anybody knowing it.
    remember_copy(root, one, server.name)
    # With nothing after the colon, Git refuses when the server has a branch with this name already.
    lease = f"--force-with-lease={one.starting_ref}:"
    answer = ask_server(root, *PUSH, lease, server.name, f"{one.starting_ref}:{one.starting_ref}", seconds=seconds)
    report = read_report(answer)
    if answer.code == 0 and ("*" in report.signs or was_known):
        print(f"The starting point is on {server} now, as {one.starting_point}.")
        return 0
    if answer.code is not None and "*" not in report.signs and not was_known:
        forget_copy(root, one)
    elif answer.code:  # of several addresses, each one can have gone another way, now or the time before
        if tell_where_it_is_missing(root, one, server, seconds):
            print(hide(explain(answer, server, seconds), names))
            print(f"To send it where it isn't yet: {SEND} --apply")
            print(STAYS_HERE)
            return 1
        print(f"The starting point is on {server} now, as {one.starting_point}.")
        return 0
    if answer.code == 0 or any(STALE in refusal for refusal in report.refusals):
        print(f"The starting point wasn't sent: {server} has a branch {one.starting_point} already, which stays.")
    elif answer.code is None:
        print(f"It isn't known whether the starting point is on {server}. {explain(answer, server, seconds)}")
        print(f"To try again, with more time: {SEND} --apply --seconds {seconds * 6}")
    else:
        print(f"The starting point wasn't sent to {server}. {hide(explain(answer, server, seconds), names)}")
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
