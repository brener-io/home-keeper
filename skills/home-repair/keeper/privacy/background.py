"""
Having a model read text in a program of its own, for as long as somebody waits.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from keeper.agent import is_run_by_an_agent
from keeper.git import Notes, find_root, git, has_a_commit, read_blobs
from keeper.model_use.ask import MODELS
from keeper.paths import is_note
from keeper.privacy.findings import Fresh, Reading, Waiting, keep_for_next_message, read_point, say_are_new
from keeper.privacy.sweep import read_in_turn
from keeper.privacy.written import read_project
from keeper.settings import STARTER, WORK, load_config
from keeper.wording import count_as, count_words, name_files

IN_A_SANDBOX = "CODEX_SANDBOX_NETWORK_DISABLED"  # Codex tells its commands so


def read_in_time(root: Path, config: dict[str, Any], tool: str, step: str, texts: Notes, session: str) -> Reading:
    """
    A program of its own asks the model, and goes on when nobody waits for it any more. The person at a commit by hand
    gets what it found. For an agent it is kept for the next message.
    """
    limits = config["sweep"]
    if IN_A_SANDBOX in os.environ:
        return Reading([], find_reason_in_sandbox(root))
    if tool not in MODELS and not limits["model"]:
        return Reading([], "no agent worked here before, so it isn't known which model to ask")
    left = limits["words"]
    asked: Notes = {}
    for path in sorted(texts, key=lambda path: (not is_note(path), count_words(texts[path]))):
        if count_words(texts[path]) <= left:
            left -= count_words(texts[path])
            asked[path] = texts[path]
    over = f"more than {say_are_new(limits['words'])}, so nobody read {name_files(texts.keys() - asked.keys())}"
    if not asked:
        return Reading([], over)
    # Without what Git tells its hooks. Some of it is about this commit only, which may be over before the reader is.
    about_this_commit = git(root, "rev-parse", "--local-env-vars").decode().split()
    reader = subprocess.Popen(
        [sys.executable, str(STARTER), "read"],
        cwd=root,
        env={name: value for name, value in os.environ.items() if name not in about_this_commit},
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    by_hand = not is_run_by_an_agent(os.environ)
    given = {"texts": asked, "tool": tool, "step": step, "session": session, "by_hand": by_hand}
    try:
        said, _ = reader.communicate(json.dumps(given).encode(), timeout=limits["commit_seconds"])
        points, failed = json.loads(said)
    except subprocess.TimeoutExpired:
        if reader.stdout:
            reader.stdout.close()  # so that the reader knows that nobody waits
        late = (
            f"the model needs more than {count_as(limits['commit_seconds'], 'second')}, and goes on in the background"
        )
        return Reading([], late)
    except ValueError:
        return Reading([], "the reading broke off")
    return Reading([read_point(point) for point in points], failed or (over if len(asked) < len(texts) else ""))


def find_reason_in_sandbox(root: Path) -> str:
    note = root / WORK / "ahead"
    try:
        reason = note.read_text(encoding="utf-8")
        note.unlink()
    except (OSError, ValueError):
        return "no hook read it before the command, and Codex's sandbox lets the commit reach no model"
    return reason or "some of it wasn't there yet when the hook read it, right before the command"


def read_for_a_commit() -> int:
    """
    The program that asks the model. Who started it may have stopped waiting by the time it is done.
    """
    given = json.load(sys.stdin)
    texts, by_hand, session = given["texts"], given["by_hand"], given["session"]
    root = find_root(".")
    config = load_config(root)
    old = read_blobs(root, list(texts), "HEAD:") if has_a_commit(root) else {}
    fresh = Fresh(texts, [], read_project(root, config, texts, old), {}, session)
    points, failed = read_in_turn(root, config, given["tool"], given["step"], fresh)
    if not by_hand:
        keep_for_next_message(root / WORK, Waiting(points, []), session)
    try:
        print(json.dumps([points if by_hand else [], failed]), flush=True)
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())  # or Python tries again when it ends
        notes = [f"No model read what is new in {name_files(texts)}: {failed}."] if failed else []
        keep_for_next_message(root / WORK, Waiting(points if by_hand else [], notes), session)
    return 0
