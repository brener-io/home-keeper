"""
The settings of a project in config.json, and which switches are on.
"""

from __future__ import annotations

import json
import posixpath
import re
import shutil
import sys
from contextlib import suppress
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any, NamedTuple

from keeper.errors import SetupError
from keeper.git import read_blobs

MODULES = Path(__file__).resolve().parent
STARTER = MODULES.parent / "home_keeper.py"  # what hooks and people run, and what starts the modules
HOME = ".home-keeper"
CONFIG = f"{HOME}/config.json"
WORK = f"{HOME}/work"  # Git ignores it, and a full Git clean-up empties it
DEFAULTS: dict[str, Any] = {
    "mode": "warn",
    "limits": {"AGENTS.md": 800, "CLAUDE.md": 800, "STATUS.md": 700},
    "root_allow": ["AGENTS.md", "CLAUDE.md", "STATUS.md", "README.md", "ARCHITECTURE.md", "GLOSSARY.md"],
    "ignore": [".claude/*", ".agents/*", ".github/*", "node_modules/*"],
    "working_files": [],  # where the agent may take finished entries out by itself, once the person agreed
    "fine_files": {},  # what the person said may stay: a path, and Git's id of the text that they said it about
    "rules": {"on_save": True, "on_commit": True, "names": False},
    # Both off, because a model reads the files. "seconds" is for the model, "commit_seconds" for who waits for it. Once
    # so much of a file changed, the person's "this file is fine" is over.
    "sweep": {
        "after_reply": False,
        "at_commit": False,
        "words": 8000,
        "seconds": 60,
        "commit_seconds": 20,
        "model": "",  # the usual one of the tool at work
        "ask_again_at_percent": 25,
        "keep_cleaned_days": 30,
    },
    # All three off, because they need hooks of their own. An old one that was used goes, and the person is asked about
    # the others. The reminder looks up where a session gets shortened, unless this gives it, in tokens.
    "handoff": {
        "pick_up": False,
        "remind": False,
        "save_by_itself": False,  # the agent saves one at that same point, and it is given back too
        "remind_at_percent": 75,
        "shortened_at": 0,
        "old_after_days": 14,
        "delete_after_days": 30,
    },
    # kept_lists has the lists of open work that the person keeps beside the tickets, so nobody asks about them again.
    # renew_copy lets a newer version take the place of this one without asking each time, so it needs a yes.
    # asked_up_to is the version up to which setup asked about everything that HomeKeeper can do. turned_down has the
    # names of the newer abilities that the person said no to.
    "setup": {
        "done": False,
        "skill_sets": [],
        "notice_skills": True,
        "notice_new": True,
        "asked_up_to": 0,
        "turned_down": [],
        "kept_lists": [],
        "renew_copy": False,
    },
    # Written when a try-out is kept: the commit that the person's notes can come back from, Git's id of each note that
    # the clean-up changed as it left it, or "" where it left none, the path that a note had before it moved, and the
    # new notes of each one that was split.
    "try_out": {"starting_commit": "", "notes": {}, "moved": {}, "split": {}},
    # Off, because it uses the most tokens. The numbers are for code that isn't pushed, and 0 switches one off.
    "review": {"before_push": False, "after_days": 1, "after_lines": 500},
}
# A setting that is left out of one of these keeps its default
GROUPS = ("rules", "sweep", "handoff", "setup", "try_out", "review")
MODES = ("off", "warn", "block")  # loosest first
GIT_ID = re.compile(r"[0-9a-f]{40,64}")
LOADED_WITHOUT_A_LINK = ("AGENTS.md", "CLAUDE.md")  # agents read these in any folder
# What to type before the script, in the texts for the person and the agent. Windows often has no python3.
PYTHON = "python3" if sys.platform != "win32" else "py -3" if shutil.which("py") else "python"
OWN_COMMAND = f"{PYTHON} {HOME}/home_keeper.py"  # as an agent or a person types it in the project


def load_config(root: Path) -> dict[str, Any]:
    """
    What is wrong comes before the name of the file, because a hook cuts a long line at its end, and a path can be long.
    """
    path = root / CONFIG
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise SetupError(f"No {CONFIG} here. Set it up with: home_keeper.py install {root}") from None
    except ValueError as error:
        raise SetupError(f"the settings are not valid text: {error}, in {path}") from None
    try:
        return parse_config(text)
    except SetupError as wrong:
        raise SetupError(f"{wrong}, in {path}") from None


def load_config_or_defaults(root: Path | None) -> dict[str, Any]:
    """
    For what also works in a project without settings, or outside of any.
    """
    return load_config(root) if root and (root / CONFIG).is_file() else DEFAULTS


def parse_config(text: str) -> dict[str, Any]:
    try:
        config = json.loads(text)
    except ValueError as error:
        raise SetupError(f"the settings are not valid JSON: {error}") from None
    if not isinstance(config, dict):
        raise SetupError("the settings must be one JSON object")
    unknown = set(config) - set(DEFAULTS)
    if unknown:
        raise SetupError(f"unknown setting {', '.join(sorted(unknown))}")
    config = {**DEFAULTS, **config}
    for group in GROUPS:
        config[group] = read_group(group, config[group])
    if config["mode"] not in MODES:
        raise SetupError(f"mode must be one of {', '.join(MODES)}")
    model = config["sweep"]["model"]
    if model and not read_choice(model):
        example = 'such as "claude haiku" or "codex gpt-6-luna"'
        raise SetupError(f"sweep.model must name the tool and then the model, {example}")
    limits = config["limits"]
    if not isinstance(limits, dict) or not all(type(limit) is int for limit in limits.values()):
        raise SetupError("limits must give each file a whole number of words")
    for name in ("root_allow", "ignore", "working_files"):
        if not isinstance(config[name], list):
            raise SetupError(f"{name} must be a list")
    fine, tried = config["fine_files"], config["try_out"]
    if not isinstance(fine, dict) or not all(GIT_ID.fullmatch(str(text)) for text in fine.values()):
        raise SetupError("fine_files must give each file Git's id of its text")
    ids = (tried["starting_commit"], *tried["notes"].values())
    if not all(text == "" or GIT_ID.fullmatch(str(text)) for text in ids):
        raise SetupError("try_out must hold Git's ids of the starting commit and of each note")
    if not all(isinstance(to, list) and all(isinstance(path, str) for path in to) for to in tried["split"].values()):
        raise SetupError("try_out.split must give each note a list of its new notes")
    rules_files = [name for name in config["working_files"] if posixpath.basename(str(name)) in LOADED_WITHOUT_A_LINK]
    if rules_files:
        raise SetupError(f"working_files can't hold rules for agents ({', '.join(rules_files)})")
    return config


def read_group(group: str, given: object) -> dict[str, Any]:
    defaults = DEFAULTS[group]
    if not isinstance(given, dict):
        raise SetupError(f"{group} must hold {' and '.join(defaults)}")
    unknown = set(given) - set(defaults)
    if unknown:
        raise SetupError(f"unknown setting {', '.join(f'{group}.{name}' for name in sorted(unknown))}")
    for name, value in given.items():
        if type(value) is not type(defaults[name]):
            kinds = {list: "a list", dict: "an object", bool: "true or false", int: "a whole number", str: "text"}
            kind = kinds[type(defaults[name])]
            raise SetupError(f"{group}.{name} must be {kind}")
        if type(value) is int and value < 0:
            raise SetupError(f"{group}.{name} must be 0 or more")
    return {**defaults, **given}


def find_unwritten(root: Path, switches: list[str]) -> list[str]:
    """
    Those, such as sweep.at_commit, that the settings of this project don't have, so nobody decided about them.
    """
    written = json.loads((root / CONFIG).read_text(encoding="utf-8"))
    return [switch for switch in switches if switch.partition(".")[2] not in written.get(switch.partition(".")[0], {})]


def is_switch(name: str) -> bool:
    group, _, setting = name.partition(".")
    return group in GROUPS and type(DEFAULTS[group].get(setting)) is bool


def is_ignored(path: str, config: dict[str, Any]) -> bool:
    return any(fnmatchcase(path, pattern) for pattern in config["ignore"])


def is_on(config: dict[str, Any], rule: str) -> bool:
    return config["mode"] != "off" and config["rules"][rule]


def read_committed_config(root: Path, commit: str = "HEAD") -> dict[str, Any] | None:
    """
    The settings of the last commit, or of another one, when it has any that can be read.
    """
    committed = read_blobs(root, [CONFIG], f"{commit}:").get(CONFIG)
    with suppress(SetupError):
        return None if committed is None else parse_config(committed)
    return None


# "claude haiku" or "codex gpt-6-luna". The name goes to the tool as a word of a command, so it can't start with a dash.
CHOICE = re.compile(r"(claude|codex) ([A-Za-z0-9][\w.:/@\[\]-]*)")


class Choice(NamedTuple):
    tool: str
    model: str

    def __str__(self) -> str:
        return f"{self.tool} {self.model}"


def read_choice(named: str) -> Choice | None:
    found = CHOICE.fullmatch(named)
    return Choice(found[1], found[2]) if found else None


def is_sweep_on(config: dict[str, Any]) -> bool:
    return config["mode"] != "off" and (config["sweep"]["after_reply"] or config["sweep"]["at_commit"])


def is_hold_on(root: Path, config: dict[str, Any]) -> bool:
    """
    Whether what the sweep found waits for the person. Settings that switch it off count from the commit after them, so
    that none can let a finding through that is in the same commit.
    """
    return is_sweep_on(config) or is_sweep_on(read_committed_config(root) or DEFAULTS)


def is_pick_up_on(config: dict[str, Any]) -> bool:
    """
    What the agent saves by itself is given back too.
    """
    return config["mode"] != "off" and (config["handoff"]["pick_up"] or is_saving_on(config))


def is_in_use(config: dict[str, Any]) -> bool:
    return config["mode"] != "off"


def is_reminder_on(config: dict[str, Any]) -> bool:
    return config["mode"] != "off" and config["handoff"]["remind"]


def is_saving_on(config: dict[str, Any]) -> bool:
    return config["mode"] != "off" and config["handoff"]["save_by_itself"]


def is_review_on(config: dict[str, Any]) -> bool:
    return config["mode"] != "off" and config["review"]["before_push"]
