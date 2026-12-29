"""
When a session gets shortened.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any, NamedTuple

from keeper.agent import find_settings_folders, read_claude_settings
from keeper.records import pick

# Where Claude Code shortens a session, from its manual: code.claude.com/docs/en/model-config
BUFFER = 33_000  # tokens below its auto-compact window
SMALLEST_WINDOW = 100_000
SMALL_WINDOW = 200_000  # that every model has
LARGE_WINDOW = 1_000_000
USUAL_WINDOW = 400_000  # that it uses of a large one, unless the person set another
USUAL_SINCE = (2, 1, 334)  # the version of Claude Code. Before that it used a large one whole
MODEL = re.compile(r"claude-([a-z]+)-(\d+)(?:-(\d{1,2}))?(?!\d)")
LARGE_SINCE = {"fable": (0, 0), "sonnet": (5, 0), "haiku": (5, 5), "opus": (4, 7)}
# With one of these it isn't shortened by itself, or at a point that the manual doesn't give.
NO_POINT = ("DISABLE_AUTO_COMPACT", "DISABLE_COMPACT", "CLAUDE_AUTOCOMPACT_PCT_OVERRIDE", "CLAUDE_CODE_REMOTE")
NOT_SET = ("", "0", "false", "no", "off")


# What the person can set in Codex, from its manual: developers.openai.com/codex/config-reference
CODEX_LIMIT = re.compile(r"^\s*(model_(?:auto|post_turn)_compact_\w+)\s*=\s*([^#\n]*?)\s*(?:#.*)?$", re.MULTILINE)


class Reply(NamedTuple):
    tokens: int  # in the session, once this was said
    model: str = ""  # these two only from Claude Code
    version: str = ""
    window: int = 0  # only from Codex: the part of its window that it uses, which is 95%


def find_shortening_point(root: Path, reply: Reply, in_codex: bool, environment: Mapping[str, str]) -> int:
    """
    In tokens, or 0 when nobody can say.
    """
    try:
        return (find_codex_point if in_codex else find_claude_point)(root, reply, environment)
    except (OSError, ValueError):  # the tool's own settings can't be read, or have a form that isn't known here
        return 0


def read_claude_reply(entry: dict[str, Any]) -> Reply | None:
    use = pick(entry, dict, "message", "usage")
    parts = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
    tokens = sum(pick(use, int, part) for part in parts)
    # An error that Claude Code wrote down as an answer has none.
    return Reply(tokens, pick(entry, str, "message", "model"), str(entry.get("version"))) if tokens else None


def read_codex_reply(entry: dict[str, Any]) -> Reply | None:
    use = pick(entry, dict, "payload", "info", "last_token_usage")
    window = pick(entry, int, "payload", "info", "model_context_window")
    # Without input it is Codex's own guess, right after it shortened the session.
    return Reply(pick(use, int, "total_tokens"), window=window) if pick(use, int, "input_tokens") else None


def find_claude_point(root: Path, reply: Reply, environment: Mapping[str, str]) -> int:
    """
    How many tokens a session of Claude Code has when it gets shortened, or 0 when nobody can say. What was given on its
    command line, or by a company, isn't seen.
    """

    def is_set(name: str) -> bool:
        return environment.get(name, "").strip().lower() not in NOT_SET

    settings = read_claude_settings(root, environment)
    enabled = next((one["autoCompactEnabled"] for one in settings if "autoCompactEnabled" in one), True)
    if not enabled or any(map(is_set, NO_POINT)):
        return 0
    model = name_model(reply.model)
    window = read_size(environment.get("CLAUDE_CODE_AUTO_COMPACT_WINDOW", "").strip())
    if not window:
        window = next((given for one in settings if (given := find_window(one, model)) is not None), 0)
    if not model or model.version < LARGE_SINCE.get(model.family, (sys.maxsize, 0)):
        # Some of these have a large window too, but only in some sessions.
        return window - BUFFER if 0 < window <= SMALL_WINDOW else 0
    if is_set("CLAUDE_CODE_DISABLE_1M_CONTEXT"):
        return min(window or SMALL_WINDOW, SMALL_WINDOW) - BUFFER
    is_new = tuple(map(int, reply.version.split("."))) >= USUAL_SINCE
    return min(window or (USUAL_WINDOW if is_new else LARGE_WINDOW), LARGE_WINDOW) - BUFFER


class Model(NamedTuple):
    family: str
    version: tuple[int, int]


def name_model(model: str) -> Model | None:
    """
    The same for each way to write it: "claude-haiku-4-5-20251001" is haiku, 4.5.
    """
    found = MODEL.search(model)
    return Model(found[1], (int(found[2]), int(found[3] or 0))) if found else None


def read_size(given: str) -> int:
    """
    A number of tokens, such as 200000, 200k or 1M. Claude Code uses at least the smallest window.
    """
    if not given:
        return 0
    found = re.fullmatch(r"(\d+)([km]?)", given.lower())
    if not found:
        raise ValueError(f"{given} is no size")
    return max(int(found[1]) * {"": 1, "k": 1000, "m": 1_000_000}[found[2]], SMALLEST_WINDOW)


def find_window(settings: dict[str, Any], model: Model | None) -> int | None:
    """
    The one for this model goes first. It is 0 for "auto", the usual one, and None when these settings don't say.
    """
    models = settings.get("modelSettings") or {}
    own = [one for name, one in pick(models, dict).items() if model and name_model(name) == model]
    for place in (*own, settings):
        given = pick(place, dict).get("autoCompactWindow")
        if given == "auto":
            return 0
        if isinstance(given, int) and given >= SMALLEST_WINDOW:
            return given
    return None


def find_codex_point(root: Path, reply: Reply, environment: Mapping[str, str]) -> int:
    """
    The same for Codex: 90% of the whole window, or the limit that was set when that is lower. A profile, and what was
    given on its command line, aren't seen.
    """
    _, person = find_settings_folders(environment)
    settings: dict[str, str] = {}
    for file in (person / "config.toml", root / ".codex" / "config.toml"):  # the project's own goes before
        if file.is_file():
            top = re.split(r"^\s*\[", file.read_text(encoding="utf-8"), maxsplit=1, flags=re.MULTILINE)[0]
            settings.update(CODEX_LIMIT.findall(top))
    if "body_after_prefix" in settings.get("model_auto_compact_token_limit_scope", ""):
        return 0  # the limit counts only a part of the session, and nothing says which
    limit, percent = (
        int(settings.get(name, "0"))
        for name in ("model_auto_compact_token_limit", "model_post_turn_compact_threshold_percent")
    )
    points = (reply.window * 90 // 95, limit, reply.window * percent // 100)
    return min(point for point in points if point > 0)
