"""
What a commit lets through that the settings didn't before.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from keeper.abilities.unsaid import find_unsaid_answers
from keeper.errors import SetupError
from keeper.git import read_blobs
from keeper.note_files.open_work import find_agreed_lists
from keeper.note_files.rules import find_limit
from keeper.privacy.names import PrivateName, hide
from keeper.privacy.yes import find_unsaid
from keeper.settings import (
    CONFIG,
    MODES,
    is_ignored,
    is_on,
    is_pick_up_on,
    is_review_on,
    is_sweep_on,
    parse_config,
    read_committed_config,
)
from keeper.wording import count_as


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
            found.append(f"{path} may have {count_as(limit, 'word')}, was {was}")
    if MODES.index(now["mode"]) < MODES.index(before["mode"]):
        found.append(f"mode is {now['mode']}, was {before['mode']}")
    found += [f"rules.{name} is off" for name, on in now["rules"].items() if before["rules"][name] and not on]
    was, sweep = before["sweep"], now["sweep"]
    found += [f"sweep.{name} is off" for name in ("after_reply", "at_commit") if was[name] and not sweep[name]]
    if was["at_commit"] and sweep["commit_seconds"] < was["commit_seconds"]:
        waits = count_as(sweep["commit_seconds"], "second")
        found.append(f"a commit waits {waits} for the sweep, was {was['commit_seconds']}")
    for switch in ("notice_skills", "notice_new"):
        if before["setup"][switch] and not now["setup"][switch]:
            found.append(f"setup.{switch} is off")
    if is_sweep_on(before):  # nothing else looks at them
        agreed = find_agreed_lists(before)
        kept = [path for path in now["setup"]["kept_lists"] if path not in agreed]
        found += [f"{path} may hold open work beside the tickets" for path in kept]
    if now["setup"]["renew_copy"] and not before["setup"]["renew_copy"]:
        found.append("setup.renew_copy is on, so a newer home-keeper takes the place of the copy here by itself")
    if before["review"]["before_push"] and not now["review"]["before_push"]:
        found.append("review.before_push is off")
    if sweep["ask_again_at_percent"] > was["ask_again_at_percent"]:
        percent = "a file that the person called fine may change by {}%, was {}%"
        found.append(percent.format(sweep["ask_again_at_percent"], was["ask_again_at_percent"]))
    return found + find_looser_numbers(before, now)


def find_looser_numbers(before: dict[str, Any], now: dict[str, Any]) -> list[str]:
    """
    The settings with which a part that is on does less, or keeps something for less long.
    """
    less = [("sweep", "keep_cleaned_days", "a copy of a cleaned-up file is kept {}", "day")]
    if is_sweep_on(before):
        less += [
            ("sweep", "words", "the sweep reads {} at a time", "word"),
            ("sweep", "seconds", "the sweep waits {} for the model", "second"),
        ]
    if is_pick_up_on(before):
        less += [
            ("handoff", "old_after_days", "a used handoff is deleted after {}", "day"),
            ("handoff", "delete_after_days", "a handoff that was never used is deleted after {}", "day"),
        ]
    found = [
        f"{text.format(count_as(now[group][name], unit))}, was {before[group][name]}"
        for group, name, text, unit in less
        if now[group][name] < before[group][name]
    ]
    models = [config["sweep"]["model"] or "the usual one" for config in (now, before)]
    if is_sweep_on(before) and models[0] != models[1]:
        found.append(f"sweep.model is {models[0]}, was {models[1]}")
    if not is_review_on(before):
        return found
    for name, unit, when, why in (("after_days", "day", "after", "age"), ("after_lines", "line", "at", "size")):
        was, number = before["review"][name], now["review"][name]
        if was and not number:
            found.append(
                f"code that isn't pushed is never reviewed because of its {why}, was {when} {count_as(was, unit)}"
            )
        elif was and number > was:
            found.append(f"code that isn't pushed is reviewed {when} {count_as(number, unit)}, was {was}")
    return found


def show_new_exceptions(root: Path, on_disk: dict[str, Any], hidden: list[PrivateName]) -> None:
    """
    Name them, so that an agent can't quietly excuse itself. The rules use the settings on disk, so both count.
    """
    configs, found = [on_disk], []
    staged = read_blobs(root, [CONFIG], ":").get(CONFIG)
    if staged is None:
        found.append(f"{CONFIG} is no longer in git")
    else:
        try:
            configs.append(parse_config(staged))
        except SetupError:
            found.append(f"{CONFIG} can't be read as it is staged")
    before = read_committed_config(root)
    if before is None or not has_a_part_on(before, on_disk):
        found = []  # nothing to compare with, or nothing that an exception is from
    else:
        found += [exception for config in configs for exception in find_exceptions(before, config)]
        if not is_sweep_on(on_disk):  # or the commit waits for the person's yes
            found += [f"{file} is called fine, and the person didn't say so here" for file in find_unsaid(root)]
    found += find_unsaid_answers(root, configs)
    if found:
        named = hide(", ".join(dict.fromkeys(found)), hidden)
        print(f"home-keeper: new exceptions in the settings, tell the person: {named}")


def has_a_part_on(before: dict[str, Any], on_disk: dict[str, Any]) -> bool:
    has_rules = any(is_on(config, rule) for config in (before, on_disk) for rule in config["rules"])
    return has_rules or is_sweep_on(before) or is_review_on(before) or is_pick_up_on(before)
