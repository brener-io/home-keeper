"""
The review: finished code is looked at before an agent pushes it, and code that isn't pushed after a while.

Every push here goes to a bare repo in the test's own folder.
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from conftest import Repo

REVIEWS = ".home-keeper/work/reviews"
AGENT = {"CLAUDECODE": "1", "CLAUDE_CODE_SESSION_ID": "s1"}


def write_code(repo: Repo, path: str, lines: int, start: int = 0) -> None:
    repo.write(path, "".join(f"step_{number} = {number}\n" for number in range(start, start + lines)))


def switch_on(repo: Repo, **changes: object) -> None:
    repo.configure(mode="warn", review={"before_push": True, **changes})


@pytest.fixture
def shed(repo: Repo) -> Repo:
    """
    A project with the review on, a server that has all of it, and a new branch without anything on it.
    """
    server = repo.path.parent / "server.git"
    repo.run("git", "init", "-q", "--bare", str(server))
    switch_on(repo)
    repo.write("AGENTS.md", "# Shed\n")
    write_code(repo, "shed.py", 3)
    repo.commit()
    repo.git("remote", "add", "origin", str(server))
    repo.git("push", "-q", "-u", "origin", "main")
    repo.git("checkout", "-q", "-b", "shelf")
    return repo


def tell(repo: Repo, event: dict[str, Any]) -> dict[str, Any]:
    done = repo.keeper("hook", stdin=json.dumps({"cwd": str(repo.path), "session_id": "s1", **event}))
    assert (done.returncode, done.stderr) == (0, "")
    return json.loads(done.stdout) if done.stdout else {}


def ask(repo: Repo, command: str = "git push -u origin HEAD", **more: object) -> dict[str, Any]:
    """
    What the hook answers when an agent is about to run this command. Empty when it has nothing to say.
    """
    return tell(
        repo, {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}, **more}
    )


def why_not(answer: dict[str, Any]) -> str:
    assert answer, "it was let through without a word"
    output = answer["hookSpecificOutput"]
    assert output["permissionDecision"] == "deny"
    return output["permissionDecisionReason"]


def what_it_says(answer: dict[str, Any]) -> str:
    """
    The line that goes with a push that is let through.
    """
    assert "permissionDecision" not in answer["hookSpecificOutput"]
    assert answer["systemMessage"] in answer["hookSpecificOutput"]["additionalContext"]
    return answer["systemMessage"]


# An agent pushes


def test_an_agents_push_with_new_code_is_turned_back_once(shed: Repo) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    reason = why_not(ask(shed))
    assert "12 changed lines of code" in reason
    assert "home_keeper.py review done" in reason
    said = what_it_says(ask(shed))
    assert "12 changed lines of code" in said
    assert "\n" not in said
    assert ask(shed) == {}


def test_without_a_yes_nothing_is_reviewed(shed: Repo) -> None:
    shed.configure(mode="warn")
    write_code(shed, "shelf.py", 12)
    shed.commit()
    assert ask(shed) == {}


@pytest.mark.parametrize(
    "command",
    [
        "git push",
        "git push origin shelf",
        "git push --force-with-lease origin +shelf:main",
        "git push origin HEAD:refs/heads/other",
        "git push --follow-tags",
        "git push --all origin",
        "git push origin not-there-yet",
        'git push origin "$(git branch --show-current)"',
        "git -c core.pager=cat push",
        "cd .. && git -C repo push",
        "GIT_SSH_COMMAND=ssh git push 2>&1 | tail -5",
        "if true; then git push; fi",
        "timeout 60 git push",
        "env -u A git push",
        "npm test && git push",
        'bash -c "git push"',
        "git send",
        "git shipit",
        "gh pr create --title Shelf --body Done",
        "gh repo create shed --private --source=. --push",
        "glab mr create --fill",
    ],
)
def test_a_push_is_known_in_many_forms(shed: Repo, command: str) -> None:
    shed.git("config", "alias.send", "push -u")
    shed.git("config", "alias.shipit", '!git fetch && git push origin "$@"')
    write_code(shed, "shelf.py", 12)
    shed.commit()
    why_not(ask(shed, command))


@pytest.mark.parametrize(
    "command",
    [
        "git status",
        "git push --dry-run",
        "git push -n origin shelf",
        "git push --tags",
        "git push origin --tags",
        "git push origin v1",
        "git push origin tag v1",
        "git push origin refs/tags/v1",
        "git push origin --delete old",
        "git push -d origin old",
        "git push origin :old",
        "git push origin main",  # another branch, without anything new
        "git stash push",
        "git push --help",
        "git log --grep push",
        'git commit --allow-empty -m "Explain git push"',
        "echo git push",
        "grep -rn git push docs",
        "gh pr create --head shelf --title Shelf",
        "gh pr view",
        "glab mr create --title Shelf",
    ],
)
def test_a_command_that_sends_no_new_code_is_no_push(shed: Repo, command: str) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    shed.git("tag", "v1")
    assert ask(shed, command) == {}


def test_code_that_the_same_command_commits_counts_too(shed: Repo) -> None:
    write_code(shed, "shelf.py", 12)
    write_code(shed, "shed.py", 5)
    assert ask(shed) == {}  # nothing of it is in a commit
    assert "14 changed lines" in why_not(ask(shed, 'git add -A && git commit -m "Add a shelf" && git push'))


def test_another_branch_that_is_pushed_is_the_one_that_counts(shed: Repo) -> None:
    write_code(shed, "shelf.py", 12)
    shed.commit()
    shed.git("checkout", "-q", "-b", "door", "main")
    assert ask(shed) == {}
    assert "12 changed lines" in why_not(ask(shed, "git push origin shelf"))


def test_the_settings_of_the_repo_that_is_pushed_count(shed: Repo) -> None:
    other = shed.path.parent / "other"
    shed.run("git", "init", "-q", str(other))
    assert ask(shed, f"git -C {other} push") == {}
