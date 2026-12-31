"""
Who says something to home-keeper: a message that reaches the agent, and a command that certain programs started.
"""

from __future__ import annotations

from conftest import Repo, start_apart
from programs import put_under


def say(repo: Repo, message: str | None, **changes: object) -> dict[str, str]:
    """
    What the hook answers to a message that reaches the agent.
    """
    answer = repo.tell_apart("UserPromptSubmit", prompt=message, **changes)
    told = answer.get("hookSpecificOutput", {}).get("additionalContext", "")
    return {"agent": told, "person": answer.get("systemMessage", "")}


def run_under(repo: Repo, programs: list[str], *args: str, stdin: str = "") -> tuple[int, str, str]:
    """
    Run a command that was started by these programs, the nearest one last. Only their names are made up.
    """
    folder = repo.path.parent / "programs"
    folder.mkdir(exist_ok=True)
    done = start_apart(put_under(folder, programs, *args), repo.path, repo.env, stdin)
    return done.returncode, done.stdout, done.stderr
