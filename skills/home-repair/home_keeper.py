#!/usr/bin/env python3
"""
home-keeper: stops a repo's markdown and agent files from bloating.

  home_keeper.py check             everything on disk, old problems included
  home_keeper.py list              every note: size, last change, links to it, rules it breaks
  home_keeper.py check --staged    only what this commit makes worse, and new exceptions (git pre-commit)
  home_keeper.py hook              the file an agent just saved (Claude Code PostToolUse)
  home_keeper.py install REPO      copy into REPO, in warn mode; run again to update

Every rule compares with the last commit: a problem that was already there is
listed but never refused, unless it gets worse. Needs Python 3.9 and git.
"""

from __future__ import annotations

import argparse
import json
import os
import posixpath
import re
import shlex
import shutil
import subprocess
import sys
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any
from urllib.parse import unquote

HOME = ".home-keeper"
CONFIG = f"{HOME}/config.json"
DEFAULTS: dict[str, Any] = {
    "mode": "warn",
    "limits": {"AGENTS.md": 800, "CLAUDE.md": 800, "STATUS.md": 700},
    "root_allow": ["AGENTS.md", "CLAUDE.md", "STATUS.md", "README.md", "ARCHITECTURE.md", "GLOSSARY.md"],
    "ignore": [".claude/*", ".agents/*", ".github/*", "node_modules/*"],
    "working_files": [],  # where the agent may take finished entries out by itself, once the person agreed
    "rules": {"on_save": True, "on_commit": True},
    "setup": {"done": False, "skill_sets": []},
}
GROUPS = ("rules", "setup")  # a setting left out of one of these keeps its default
MODES = ("off", "warn", "block")  # loosest first
LOADED_WITHOUT_A_LINK = ("AGENTS.md", "CLAUDE.md")  # agents read these in any folder
PRE_COMMIT = f"""#!/bin/sh
# home-keeper
[ -f {HOME}/home_keeper.py ] || exit 0
exec python3 {HOME}/home_keeper.py check --staged
"""
# For a hook somebody else wrote. A branch without home-keeper can still commit.
ADD_TO_HOOK = f"[ ! -f {HOME}/home_keeper.py ] || python3 {HOME}/home_keeper.py check --staged || exit 1"
KEEP_OUT = "Only write down what this project needs. Leave out personal details and other projects, and ask if unsure."

Notes = dict[str, str]  # path -> text
Problems = dict[tuple[str, str], tuple[int, str]]  # (rule, path) -> (size, message)


class SetupError(Exception):
    """
    Something is wrong with the setup, not with the notes.
    """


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


def find_root(folder: Path | str) -> Path:
    return Path(git(folder, "rev-parse", "--show-toplevel").decode().rstrip("\n"))


def load_config(root: Path) -> dict[str, Any]:
    path = root / CONFIG
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise SetupError(f"No {CONFIG} here. Set it up with: home_keeper.py install {root}") from None
    except ValueError as error:
        raise SetupError(f"{path} is not valid text: {error}") from None
    return parse_config(text, path)


def parse_config(text: str, path: Path) -> dict[str, Any]:
    try:
        config = json.loads(text)
    except ValueError as error:
        raise SetupError(f"{path} is not valid JSON: {error}") from None
    if not isinstance(config, dict):
        raise SetupError(f"{path} must hold one JSON object")
    unknown = set(config) - set(DEFAULTS)
    if unknown:
        raise SetupError(f"{path}: unknown setting {', '.join(sorted(unknown))}")
    config = {**DEFAULTS, **config}
    for group in GROUPS:
        config[group] = read_group(path, group, config[group])
    if config["mode"] not in MODES:
        raise SetupError(f"{path}: mode must be one of {', '.join(MODES)}")
    limits = config["limits"]
    if not isinstance(limits, dict) or not all(type(limit) is int for limit in limits.values()):
        raise SetupError(f"{path}: limits must give each file a whole number of words")
    for name in ("root_allow", "ignore", "working_files"):
        if not isinstance(config[name], list):
            raise SetupError(f"{path}: {name} must be a list")
    rules_files = [name for name in config["working_files"] if posixpath.basename(str(name)) in LOADED_WITHOUT_A_LINK]
    if rules_files:
        raise SetupError(f"{path}: working_files can't hold rules for agents: {', '.join(rules_files)}")
    return config


def read_group(path: Path, group: str, given: object) -> dict[str, Any]:
    defaults = DEFAULTS[group]
    if not isinstance(given, dict):
        raise SetupError(f"{path}: {group} must hold {' and '.join(defaults)}")
    unknown = set(given) - set(defaults)
    if unknown:
        raise SetupError(f"{path}: unknown setting {', '.join(f'{group}.{name}' for name in sorted(unknown))}")
    for name, value in given.items():
        if type(value) is not type(defaults[name]):
            kind = "a list" if isinstance(defaults[name], list) else "true or false"
            raise SetupError(f"{path}: {group}.{name} must be {kind}")
    return {**defaults, **given}


# Reading the notes


def is_note(path: str) -> bool:
    return path.lower().endswith((".md", ".mdx"))


def note_names(output: bytes) -> list[str]:
    names = output.decode(errors="surrogateescape").split("\0")
    return [name for name in names if is_note(name)]


def read_blobs(root: Path, paths: list[str], prefix: str) -> Notes:
    """
    Read many files from git in one go. The prefix is "HEAD:", or ":" for what is staged.
    """
    if not paths:
        return {}
    asked = "".join(f"{prefix}{path}\n" for path in paths).encode(errors="surrogateescape")
    data = git(root, "cat-file", "--batch", stdin=asked)
    notes: Notes = {}
    at = 0
    for path in paths:
        end = data.index(b"\n", at)
        header = data[at:end].split()
        at = end + 1
        if header[-1] == b"missing":
            continue
        size = int(header[-1])
        notes[path] = data[at : at + size].decode(errors="replace")
        at += size + 1
    return notes


def has_a_commit(root: Path) -> bool:
    try:
        git(root, "rev-parse", "--verify", "--quiet", "HEAD")
    except SetupError:
        return False
    return True


def notes_in_last_commit(root: Path) -> Notes:
    if not has_a_commit(root):
        return {}
    return read_blobs(root, note_names(git(root, "ls-tree", "-r", "-z", "--name-only", "HEAD")), "HEAD:")


def notes_staged(root: Path) -> Notes:
    return read_blobs(root, note_names(git(root, "ls-files", "-z", "--cached")), ":")


def notes_on_disk(root: Path) -> Notes:
    listed = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    return {name: read_as_git_does(root / name) for name in set(note_names(listed)) if (root / name).is_file()}


def read_as_git_does(path: Path) -> str:
    """
    For a symbolic link, git holds only the name of the file it points to.
    """
    if path.is_symlink():
        return os.readlink(path)
    return path.read_text(encoding="utf-8", errors="replace")


def last_changes(root: Path) -> dict[str, str]:
    """
    The day each note last changed. A note with changes git does not hold is left out.
    """
    if not has_a_commit(root):
        return {}
    days: dict[str, str] = {}
    day = ""
    # Asking for notes only means every other word git prints is a day.
    log = git(root, "log", "-z", "--format=%cs", "--name-only", "--", ":(icase)*.md", ":(icase)*.mdx")
    for word in log.decode(errors="surrogateescape").split("\0"):
        word = word.strip("\n")
        if is_note(word):
            days.setdefault(word, day)
        elif word:
            day = word
    unsaved = git(root, "diff", "-z", "--name-only", "HEAD")
    return {path: day for path, day in days.items() if path not in note_names(unsaved)}


# The three rules

# A link's target, or a path in backticks, may hold any letters. A plain path ends at the first unusual one.
MARKED_PATH = re.compile(r"\]\(<([^>\n]+)>|\]\(([^)\s]+)|`([^`\n]+)`")
PLAIN_PATH = re.compile(r"[\w./%-]+")


def is_ignored(path: str, config: dict[str, Any]) -> bool:
    return any(fnmatchcase(path, pattern) for pattern in config["ignore"])


def without_ignored(notes: Notes, config: dict[str, Any]) -> Notes:
    return {path: text for path, text in notes.items() if not is_ignored(path, config)}


def find_paths(text: str) -> set[str]:
    """
    Every note or folder the text names.
    """
    marked = {name.split("#")[0] for groups in MARKED_PATH.findall(text) for name in groups}
    paths = {unquote(found.rstrip(".")) for found in marked.union(PLAIN_PATH.findall(text))}
    return {path for path in paths if is_note(path) or (path.endswith("/") and path.strip("./"))}


def find_links(notes: Notes) -> dict[str, set[str]]:
    """
    Map every note or folder that is mentioned to the notes that mention it.
    """
    links: dict[str, set[str]] = {}
    for source, text in notes.items():
        for word in find_paths(text):
            for base in (posixpath.dirname(source), ""):
                target = posixpath.normpath(posixpath.join(base, word.lstrip("/")))
                links.setdefault(target, set()).add(source)
    return links


def find_sources(path: str, links: dict[str, set[str]]) -> set[str]:
    """
    The other notes that link to this one, or to its folder.
    """
    return (links.get(path, set()) | links.get(posixpath.dirname(path), set())) - {path}


def find_limit(path: str, config: dict[str, Any]) -> int | None:
    return next((limit for pattern, limit in config["limits"].items() if fnmatchcase(path, pattern)), None)


def find_problems(notes: Notes, config: dict[str, Any]) -> Problems:
    notes = without_ignored(notes, config)
    links = find_links(notes)
    problems: Problems = {}
    for path, text in sorted(notes.items()):
        size = len(text.split())
        limit = find_limit(path, config)
        if limit is not None and size > limit:
            problems["size", path] = (
                size,
                f"{path} is {size} words, limit {limit}. Cut what is finished or no longer true.",
            )

        folder, name = posixpath.split(path)
        if not folder:
            if name not in config["root_allow"]:
                problems["root", path] = (0, f"{path} is not on the list of notes allowed in the root folder.")
        elif name not in LOADED_WITHOUT_A_LINK and not find_sources(path, links):
            problems["unlinked", path] = (
                0,
                f"{path}: no other note links to it, so nobody will read it. Link it or delete it.",
            )
    return problems


def split_new_from_old(now: Problems, before: Problems) -> tuple[list[str], list[str]]:
    """
    Separate problems that are new or worse from those that were already there.
    """
    new: list[str] = []
    old: list[str] = []
    for key, (size, message) in now.items():
        worse = key not in before or size > before[key][0]
        (new if worse else old).append(message)
    return new, old


def find_refused(now: Problems, new: list[str], config: dict[str, Any]) -> list[str]:
    """
    The new problems that stop a commit. A full working file never does: making room can need a commit and a push first.
    """
    if config["mode"] != "block":
        return []
    full = [now["size", path][1] for path in config["working_files"] if ("size", path) in now]
    return [message for message in new if message not in full]


def is_on(config: dict[str, Any], moment: str) -> bool:
    return config["mode"] != "off" and config["rules"][moment]


# Working files


def explain_working_files(root: Path, problems: Problems, config: dict[str, Any]) -> Problems:
    """
    Tell the agent how to make room in a file it may tidy, in place of only saying that it is too long.
    """
    explained = dict(problems)
    for path in config["working_files"]:
        if ("size", path) in problems:
            size, _ = problems["size", path]
            limit = find_limit(path, config)
            explained["size", path] = (size, f"{path} is {size} words, limit {limit}. {how_to_make_room(root, path)}")
    return explained


def how_to_make_room(root: Path, path: str) -> str:
    online = bool(git(root, "remote"))
    copy = find_main_on_server(root) if online else find_commit_on_a_branch(root)
    if copy is None or path not in read_blobs(root, [path], f"{copy}:"):
        place = "on the main branch of the Git server" if online else "committed on a branch"
        return f"Its finished entries stay until they are {place}. Tell the person."
    name = shlex.quote(path)
    newest = (
        f" First run `git fetch {copy.split('/')[0]}`. If that fails, take nothing out."
        f" If `git log --oneline HEAD..{copy} -- {name}` shows anything, bring that in before you go on."
    )
    return (
        "The person agreed that you take finished entries out of it to make room."
        f" Run these commands in {root}.{newest if online else ''}"
        f" Take out only what `git show {shlex.quote(f'{copy}:{path}')}` holds too, because that copy is kept."
        " Leave an entry and ask the person if it is open, unclear or private,"
        " or says something that still matters and is written nowhere else."
        f" Another session may write here too: run `git hash-object {name}` before you read the file,"
        " and again just before you write. Stop if the two differ."
        " Then tell the person in one line what you took out and which command shows it,"
        " with the number of the commit in it, because a branch moves on."
    )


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


def find_commit_on_a_branch(root: Path) -> str | None:
    if not has_a_commit(root) or not git(root, "for-each-ref", "--contains", "HEAD", "refs/heads"):
        return None
    return git(root, "rev-parse", "--short=12", "HEAD").decode().strip()


# Exceptions


def find_exceptions(before: dict[str, Any], now: dict[str, Any]) -> list[str]:
    """
    What the settings let through, or let an agent do, now that they did not before.
    """
    found = [f"{name} may sit in the root folder" for name in now["root_allow"] if name not in before["root_allow"]]
    found += [f"{pattern} is ignored" for pattern in now["ignore"] if not is_ignored(pattern, before)]
    found += [
        f"finished entries may be taken out of {name}"
        for name in now["working_files"]
        if name not in before["working_files"]
    ]
    for path in {**before["limits"], **now["limits"]}:
        was, limit = find_limit(path, before), find_limit(path, now)
        if was is None:
            continue
        if limit is None:
            found.append(f"{path} has no limit, was {was}")
        elif limit > was:
            found.append(f"{path} may have {limit} words, was {was}")
    if MODES.index(now["mode"]) < MODES.index(before["mode"]):
        found.append(f"mode is {now['mode']}, was {before['mode']}")
    found += [f"rules.{name} is off" for name, on in now["rules"].items() if before["rules"][name] and not on]
    return found


def show_new_exceptions(root: Path, on_disk: dict[str, Any]) -> None:
    """
    Name them, so that an agent can't quietly excuse itself. The rules use the settings on disk, so both count.
    """
    committed = read_blobs(root, [CONFIG], "HEAD:").get(CONFIG)
    if committed is None:
        return
    try:
        before = parse_config(committed, root / CONFIG)
    except SetupError:
        return  # nothing to compare with
    if not any(is_on(config, moment) for config in (before, on_disk) for moment in config["rules"]):
        return
    found = find_exceptions(before, on_disk)
    staged = read_blobs(root, [CONFIG], ":").get(CONFIG)
    if staged is None:
        found.append(f"{CONFIG} is no longer in git")
    else:
        try:
            found += find_exceptions(before, parse_config(staged, root / CONFIG))
        except SetupError:
            found.append(f"{CONFIG} can't be read as it is staged")
    if found:
        print(f"home-keeper: new exceptions in the settings, tell the person: {', '.join(dict.fromkeys(found))}")


# Commands


def show(title: str, messages: list[str]) -> None:
    if messages:
        print(f"home-keeper: {title}")
        for message in messages:
            print(f"  - {message}")


def check(root: Path, staged: bool) -> int:
    config = load_config(root)
    if staged:
        show_new_exceptions(root, config)
    if config["mode"] == "off" or (staged and not is_on(config, "on_commit")):
        return 0
    notes = notes_staged(root) if staged else notes_on_disk(root)
    now = explain_working_files(root, find_problems(notes, config), config)
    new, old = split_new_from_old(now, find_problems(notes_in_last_commit(root), config))
    refused = find_refused(now, new, config)
    show("refused", refused)
    show("warning only", [message for message in new if message not in refused])
    if not staged:
        show("already there (these may only get better)", old)
        if not now:
            print(f"home-keeper: all clear, {len(notes)} files read")
    return 1 if refused else 0


def list_notes(root: Path) -> int:
    config = load_config(root) if (root / CONFIG).exists() else DEFAULTS
    notes = without_ignored(notes_on_disk(root), config)
    links = find_links(notes)
    problems = find_problems(notes, config)
    days = last_changes(root)
    print("| Note | Words | Last changed | Links to it | Breaks |")
    print("| --- | --- | --- | --- | --- |")
    for path, text in sorted(notes.items()):
        broken = ", ".join(rule for rule, where in problems if where == path)
        day = days.get(path, "not committed")
        print(f"| {path} | {len(text.split())} | {day} | {len(find_sources(path, links))} | {broken} |")
    words = sum(len(text.split()) for text in notes.values())
    print(f"\n{len(notes)} note{'' if len(notes) == 1 else 's'}, {words} words")
    return 0


def hook() -> int:
    saved = Path(json.load(sys.stdin).get("tool_input", {}).get("file_path") or "")
    if not is_note(saved.name) or not saved.is_file():
        return 0
    try:
        root = find_root(saved.parent)
    except SetupError:
        return 0  # not in a git repo
    if not (root / CONFIG).is_file():
        return 0
    config = load_config(root)
    if not is_on(config, "on_save"):
        return 0
    path = (saved.parent.resolve() / saved.name).relative_to(root.resolve()).as_posix()
    now = {key: problem for key, problem in find_problems(notes_on_disk(root), config).items() if key[1] == path}
    now = explain_working_files(root, now, config)
    new, _ = split_new_from_old(now, find_problems(notes_in_last_commit(root), config))
    if new:
        output = {
            "hookEventName": "PostToolUse",
            "additionalContext": "home-keeper: " + " ".join(new),
        }
        print(json.dumps({"hookSpecificOutput": output}))
    return 0


def ask_agents_to_keep_private_things_out(root: Path) -> None:
    rules = next((root / name for name in LOADED_WITHOUT_A_LINK if (root / name).is_file()), root / "AGENTS.md")
    if add_keep_out(rules, root):
        print(f"Added a line to {rules}, asking agents to leave out private details. Read it before you commit.")
    else:
        print(f"I didn't change {rules.name}. Make sure it has this line:")
        print(f"  {KEEP_OUT}")


def add_keep_out(rules: Path, root: Path) -> bool:
    """
    Add the line, unless it is there already, it doesn't fit the limit or the file isn't this repo's to change.
    """
    if not rules.is_file() or root.resolve() not in rules.resolve().parents:
        return False
    text = rules.read_text(encoding="utf-8", errors="replace")
    if KEEP_OUT in text or len(f"{text} {KEEP_OUT}".split()) > DEFAULTS["limits"][rules.name]:
        return False
    try:
        with rules.open("a", encoding="utf-8") as file:
            file.write(f"\n{KEEP_OUT}\n" if text.endswith("\n") else f"\n\n{KEEP_OUT}\n")
    except OSError:
        return False
    return True


def install(folder: str) -> int:
    root = find_root(folder)
    copy = root / HOME / "home_keeper.py"
    copy.parent.mkdir(exist_ok=True)
    if Path(__file__).resolve() != copy.resolve():
        shutil.copyfile(__file__, copy)
    print(f"Copied into {copy.parent}. Settings: {root / CONFIG}")
    if not (root / CONFIG).exists():
        (root / CONFIG).write_text(json.dumps(DEFAULTS, indent=2) + "\n", encoding="utf-8")
        ask_agents_to_keep_private_things_out(root)

    commit_hook = root / git(root, "rev-parse", "--git-path", "hooks/pre-commit").decode().rstrip("\n")
    hook_now = commit_hook.read_text(errors="replace") if commit_hook.exists() else ""
    if "home_keeper.py check --staged" in hook_now:
        print(f"The commit check is already in {commit_hook}")
    elif hook_now:
        print("This repo already has a pre-commit hook, so I left it alone.")
        print(f"Add this line near the top of {commit_hook}, above any line that starts with exec:")
        print(f"  {ADD_TO_HOOK}")
    else:
        commit_hook.parent.mkdir(parents=True, exist_ok=True)
        commit_hook.write_text(PRE_COMMIT)
        commit_hook.chmod(0o755)
        print(f"Commit check added: {commit_hook}")
    print("For a warning when an agent saves a file, see 'Warn on save' in home-keeper's README.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check").add_argument("--staged", action="store_true")
    commands.add_parser("list")
    commands.add_parser("hook")
    commands.add_parser("install").add_argument("repo")
    args = parser.parse_args()
    try:
        if args.command == "check":
            return check(find_root("."), args.staged)
        if args.command == "list":
            return list_notes(find_root("."))
        if args.command == "hook":
            return hook()
        return install(args.repo)
    except SetupError as problem:
        print(f"home-keeper: {problem}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
