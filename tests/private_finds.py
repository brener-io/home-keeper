"""
A project in which a model finds something that may be private, and what an agent does there.
"""

from __future__ import annotations

import json
import shlex
from typing import Any

import pytest
from conftest import Repo
from stand_in import StandIn

ADDRESS = "Jo Example lives at Canal 1."
# What each tool puts in the environment of a command that its agent runs.
RUN_BY = {
    "claude": {"CLAUDECODE": "1", "CLAUDE_CODE_SESSION_ID": "s1"},
    "codex": {"CODEX_THREAD_ID": "s1"},
}


def find(words: str = "Jo Example", kind: str = "private", file: str = "docs/club.md") -> tuple[str, dict[str, str]]:
    return words, {"file": file, "kind": kind, "words": words, "why": "Because."}


@pytest.fixture
def shop(repo: Repo, models: StandIn) -> Repo:
    """
    A project with the sweep at a commit, in which Claude Code is at work.
    """
    models.put_first(repo.env)
    switch_on(repo)
    repo.write("README.md", "# Kiln Club\n\nMembers book a wheel in the [club](docs/club.md).\n")
    repo.write("kiln.py", "FIRST = 1\n")
    repo.commit()
    assert repo.keeper("install", ".").returncode == 0
    repo.commit()
    repo.env.update(RUN_BY["claude"])
    models.behave(find())
    return repo


def switch_on(repo: Repo, **more: object) -> None:
    repo.configure(mode="warn", sweep={"at_commit": True, **more})


def is_held(repo: Repo) -> bool:
    return repo.try_commit().returncode != 0


def tell(repo: Repo, event: str, *flags: str, tool: str = "claude", **more: object) -> tuple[int, str, str]:
    """
    What a hook answers: how it ends, what it says, and what it says as an error.
    """
    done = repo.keeper("hook", *flags, stdin=json.dumps(describe(repo, event, tool, **more)))
    return done.returncode, done.stdout, done.stderr


def describe(repo: Repo, event: str, tool: str = "claude", **more: object) -> dict[str, Any]:
    turn = "prompt_id" if tool == "claude" else "turn_id"
    return {"hook_event_name": event, "session_id": "s1", "cwd": str(repo.path), turn: "t1", **more}


def commit_docs(repo: Repo, text: str = f"{ADDRESS}\n") -> tuple[int, str]:
    repo.write("docs/club.md", text)
    done = repo.try_commit()
    return done.returncode, done.stdout + done.stderr


def send(repo: Repo, command: str, tool: str = "claude") -> dict[str, Any]:
    code, said, _ = tell(repo, "PreToolUse", tool=tool, tool_name="Bash", tool_input={"command": command})
    assert code == 0
    return json.loads(said) if said else {}


def comment(repo: Repo, text: str = ADDRESS) -> str:
    """
    Why a comment with this text wasn't sent, or nothing when it was.
    """
    answer = send(repo, f"gh pr comment 3 --body {shlex.quote(text)}")
    return str(answer["hookSpecificOutput"]["permissionDecisionReason"]) if answer else ""
