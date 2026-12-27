"""
Only the person can say that a private name is fine, and an agent hears that no sooner than their next message.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from conftest import Repo

SEND = "gh issue comment 3 -b 'Ask Blue Heron'"
FINE = "python3 .home-keeper/home_keeper.py fine 2"


class Agent:
    """
    An agent at work, whose tool tells the hook which message of the person it is answering.
    """

    def __init__(self, repo: Repo, turn_key: str, session: str = "s1") -> None:
        self.repo = repo
        self.turn_key = turn_key
        self.session = session
        self.message = 1

    def hears_from_the_person(self) -> None:
        self.message += 1

    def tries(self, command: str, **changes: object) -> str:
        """
        Why the command isn't run. Empty when it is.
        """
        event = {
            "hook_event_name": "PreToolUse",
            "session_id": self.session,
            self.turn_key: f"{self.session}-message-{self.message}",
            "cwd": str(self.repo.path),
            "tool_input": {"command": command},
            **changes,
        }
        done = self.repo.keeper("hook", stdin=json.dumps(event))
        assert (done.returncode, done.stderr) == (0, "")
        output = json.loads(done.stdout)["hookSpecificOutput"] if done.stdout else {}
        return output["permissionDecisionReason"] if output.get("permissionDecision") == "deny" else ""

    def commits(self, text: str) -> int:
        """
        The tool asks the hook first, and then Git runs its own hooks.
        """
        self.repo.write("app.py", text)
        assert self.tries("git add -A && git commit -m x") == ""
        return self.repo.try_commit().returncode


@pytest.fixture
def installed(repo: Repo, names: Path) -> Repo:
    assert repo.keeper("install", ".").returncode == 0
    repo.commit()
    return repo


@pytest.fixture(params=["prompt_id", "turn_id"], ids=["claude", "codex"])
def agent(request: pytest.FixtureRequest, installed: Repo) -> Agent:
    return Agent(installed, request.param)


def test_an_agent_can_not_say_yes_for_the_person(agent: Agent) -> None:
    assert agent.tries(SEND)
    reason = agent.tries(FINE)
    assert "the name on line 2" in reason
    assert "Ask them in your reply, and end it there" in reason
    agent.hears_from_the_person()
    assert agent.tries(FINE) == ""


@pytest.mark.parametrize(
    "command",
    [
        "./.home-keeper/home_keeper.py fine 2",
        "python3 -B .home-keeper/home_keeper.py fine 3 2",
        "python3 .home-keeper/home_keeper.py \\\n  fine 2",
        "cd . && python3 .home-keeper/home_keeper.py fine 2 && gh issue comment 3 -b x",
        "bash -lc 'python3 .home-keeper/home_keeper.py fine 2'",
        "echo 2 | xargs python3 .home-keeper/home_keeper.py fine",
        'python3 .home-keeper/home_keeper.py fine "$(cut -d: -f1 numbers.txt)"',
    ],
)
def test_it_does_not_matter_how_the_yes_is_written(agent: Agent, command: str) -> None:
    assert agent.tries(SEND)
    assert "hasn't said yes" in agent.tries(command)


@pytest.mark.parametrize(
    "command",
    [
        "grep -rn 'home_keeper.py fine 2' README.md",
        "grep -n home_keeper.py fine 2",
        "echo python3 .home-keeper/home_keeper.py fine 2",
        "python3 .home-keeper/home_keeper.py check",
    ],
)
def test_only_the_yes_itself_is_turned_back(agent: Agent, command: str) -> None:
    assert agent.tries(SEND)
    assert agent.tries(command) == ""


def test_a_commit_that_was_stopped_needs_the_person_too(agent: Agent) -> None:
    assert agent.commits("# Blue Heron\n") == 1
    assert "the name on line 2" in agent.tries(FINE)
    agent.hears_from_the_person()
    assert agent.tries(FINE) == ""


def test_a_commit_message_that_was_stopped_needs_the_person_too(agent: Agent) -> None:
    agent.repo.write("app.py", "a = 1\n")
    agent.repo.git("add", "-A")
    assert agent.tries("git commit -m 'For Blue Heron'") == ""
    assert agent.repo.run("git", "commit", "-m", "For Blue Heron").returncode == 1
    assert "the name on line 2" in agent.tries(FINE)


def test_what_the_person_said_before_a_new_stop_is_no_yes_to_it(agent: Agent) -> None:
    """
    They may have said to leave the name out.
    """
    assert agent.tries(SEND)
    agent.hears_from_the_person()
    assert agent.tries(SEND)
    assert "hasn't said yes" in agent.tries(FINE)
    agent.hears_from_the_person()
    assert agent.tries(FINE) == ""


@pytest.mark.parametrize("messages", [1, 2])
def test_a_yes_and_the_text_in_one_command_have_to_go_one_by_one(agent: Agent, messages: int) -> None:
    assert agent.tries(SEND)
    for _ in range(messages):
        agent.hears_from_the_person()
    reason = agent.tries(f"{FINE} && {SEND}")
    assert "If the person said yes, run the fine command by itself first" in reason
    assert "ask the person" not in reason
    assert agent.tries(FINE) == ""


def test_a_yes_does_not_slip_along_with_a_command_that_takes_the_name_out(agent: Agent) -> None:
    """
    The person may just have said to leave the name out.
    """
    agent.repo.write("plan.md", "For Blue Heron, on Tuesdays\n")
    assert agent.tries("gh issue comment 3 -F plan.md")
    agent.hears_from_the_person()
    reason = agent.tries(f"{FINE} && sed 's/^For .*,/For a client,/' plan.md | gh issue comment 3 -F -")
    assert "don't run fine" in reason
    assert "Text without the name goes through" in reason


def test_a_yes_for_one_name_does_not_hide_that_another_waits(agent: Agent) -> None:
    assert agent.tries(SEND)
    agent.hears_from_the_person()
    reason = agent.tries(f"{FINE} && gh issue comment 3 -b 'Ask Blue Heron and Ana'")
    assert "fine 3" in reason
    assert "hasn't said yes" in agent.tries("python3 .home-keeper/home_keeper.py fine 3")


def test_a_first_try_with_the_yes_in_it_counts_as_a_stop(agent: Agent) -> None:
    assert "ask the person" in agent.tries(f"{FINE} && {SEND}")
    assert "hasn't said yes" in agent.tries(FINE)


def test_a_name_that_stopped_nothing_can_be_fine_at_once(agent: Agent) -> None:
    assert agent.tries("gh issue comment 3 -b 'Ask Ana'")
    assert agent.tries(FINE) == ""


def test_what_another_conversation_was_stopped_for_does_not_count(agent: Agent) -> None:
    other = Agent(agent.repo, agent.turn_key, session="s2")
    assert agent.tries("ls") == ""
    assert other.tries(SEND)
    assert agent.tries(FINE) == ""


def test_the_project_is_the_same_in_every_worktree(agent: Agent) -> None:
    agent.repo.git("worktree", "add", "-q", "../other")
    assert agent.tries(SEND)
    assert "hasn't said yes" in agent.tries(FINE, cwd=str(agent.repo.path.parent / "other"))


def test_a_person_in_their_own_terminal_is_never_held_up(agent: Agent) -> None:
    assert agent.tries(SEND)
    assert agent.commits("# Blue Heron\n") == 1
    assert agent.repo.keeper("fine", "2").returncode == 0
    assert agent.tries(SEND) == ""


def test_a_tool_that_does_not_name_the_message_is_let_through(installed: Repo) -> None:
    agent = Agent(installed, "something_else")
    assert agent.tries(SEND)
    assert agent.tries(FINE) == ""


@pytest.mark.parametrize("damage", ["{", "[]", "7", '["s1", "two"]', '[["x"]]', "[[1, 2, 3]]", '[["x", "y"]]'])
def test_damaged_records_break_nothing(agent: Agent, damage: str) -> None:
    assert agent.tries(SEND)
    for file in (agent.repo.path / ".git" / "home-keeper").rglob("*.json"):
        file.write_text(damage, encoding="utf-8")
    agent.tries(FINE)
    assert agent.tries(SEND)
    assert agent.commits("# Blue Heron\n") == 1


def test_a_project_where_nothing_can_be_kept_still_stops_the_name(agent: Agent) -> None:
    folder = agent.repo.path / ".git" / "home-keeper"
    assert not folder.exists()
    folder.write_text("in the way", encoding="utf-8")
    assert "the name on line 2" in agent.tries(SEND)
    assert agent.tries(FINE) == ""
    assert agent.commits("# Blue Heron\n") == 1


@pytest.mark.parametrize("settings", [{"mode": "off", "rules": {"names": True}}, {"rules": {"names": False}}])
def test_nothing_is_kept_when_names_are_not_checked(agent: Agent, settings: dict[str, object]) -> None:
    agent.repo.configure(**settings)
    assert agent.tries(SEND) == ""
    assert agent.tries("ls") == ""
    assert not (agent.repo.path / ".git" / "home-keeper").exists()


def test_what_is_kept_holds_no_name_and_goes_after_a_month(agent: Agent) -> None:
    assert agent.tries(SEND)
    kept = [file for file in (agent.repo.path / ".git" / "home-keeper").rglob("*") if file.is_file()]
    assert len(kept) == 2
    for file in kept:
        assert "heron" not in file.read_text(encoding="utf-8").lower()
        os.utime(file, (0, 0))
    agent.session = "s2"
    assert agent.tries("ls") == ""
    assert not any(file.exists() for file in kept)


def test_the_message_tells_the_agent_to_ask_and_stop(agent: Agent) -> None:
    agent.repo.write("app.py", "# Blue Heron\n")
    for reason in (agent.tries(SEND), agent.repo.check_staged().stdout):
        assert "Agents: what the person asked for so far is not that yes" in reason
        assert "Ask them in your reply, and end it there" in reason
        assert "If they say to leave it out, don't run fine" in reason
        assert "Text without the name goes through" in reason
