"""
Only the person can say that a private name is fine: with a message of their own, or in their own terminal.
"""

from __future__ import annotations

import json
import os
import unicodedata
from pathlib import Path

import pytest
from conftest import Repo, start_apart

SEND = "gh issue comment 3 -b 'Ask Blue Heron'"


def say(repo: Repo, message: str | None, **changes: object) -> dict[str, str]:
    """
    What the hook answers to a message that reaches the agent.
    """
    event = {"hook_event_name": "UserPromptSubmit", "cwd": str(repo.path), "prompt": message, **changes}
    done = repo.apart("hook", stdin=json.dumps(event))
    assert (done.returncode, done.stderr) == (0, "")
    answer = json.loads(done.stdout) if done.stdout else {}
    told = answer.get("hookSpecificOutput", {}).get("additionalContext", "")
    return {"agent": told, "person": answer.get("systemMessage", "")}


def is_sent(repo: Repo) -> bool:
    event = {"hook_event_name": "PreToolUse", "cwd": str(repo.path), "tool_input": {"command": SEND}}
    done = repo.keeper("hook", stdin=json.dumps(event))
    assert (done.returncode, done.stderr) == (0, "")
    return not done.stdout


def test_the_persons_own_message_makes_a_name_fine(repo: Repo, names: Path) -> None:
    assert not is_sent(repo)
    told = say(repo, "fine 2")
    assert "Fine in repo from now on: line 2" in told["agent"]
    assert "Fine in repo from now on: line 2" in told["person"]
    assert names.read_text(encoding="utf-8").splitlines()[1].startswith("Blue Heron: ")
    assert is_sent(repo)


@pytest.mark.parametrize(
    "message",
    [
        *("Fine 2", " fine 2 \n", "fine 2 3", "fine 2, 3", "fine 2.", '"fine 2"', "`fine 2`.", "'fine 2.'", "“fine 2”"),
        *("fine 2 in repo", "fine 2, 3 in repo.", '"Fine 2 in Repo"', "fine 2 in `repo`", "fine 2!"),
    ],
)
def test_the_yes_may_be_written_in_more_ways(repo: Repo, names: Path, message: str) -> None:
    assert "Fine in repo from now on" in say(repo, message)["agent"]
    assert is_sent(repo)


def test_a_yes_for_another_project_changes_nothing_and_says_where_it_belongs(repo: Repo, names: Path) -> None:
    before = names.read_text(encoding="utf-8")
    told = say(repo, "fine 2 in shed")["person"]
    assert "wasn't changed: this project is repo, not shed" in told
    assert "run this in shed" in told
    assert "type" not in told  # they just did
    assert "home_keeper.py fine 2" in told
    assert names.read_text(encoding="utf-8") == before


def test_a_commit_that_waits_asks_for_a_yes_with_the_name_of_its_project(repo: Repo, names: Path) -> None:
    repo.write("plan.md", "Ask Blue Heron\n")
    repo.git("add", "plan.md")
    held = repo.check_staged().stdout
    assert 'type "fine 2 in repo" as their whole message' in held
    assert "Fine in repo" in say(repo, "fine 2 in repo")["agent"]
    assert repo.check_staged().returncode == 0


@pytest.mark.parametrize("folder", [".dotfiles", "shop.", "o'", '"it"', "in shed", "cafe\u0301"])
def test_what_a_commit_asks_for_works_whatever_the_folder_is_called(repo: Repo, names: Path, folder: str) -> None:
    repo.path = repo.path.rename(repo.path.with_name(folder))
    repo.write("plan.md", "Ask Blue Heron\n")
    asked = f"fine 2 in {folder}"
    assert f'type "{asked}" as their whole message' in repo.check_staged().stdout
    assert "Fine in" in say(repo, unicodedata.normalize("NFC", asked))["agent"]  # as a keyboard writes it
    assert repo.check_staged().returncode == 0


def test_a_folder_whose_name_starts_with_a_dot_is_another_project(repo: Repo, names: Path) -> None:
    assert "this project is repo, not .repo" in say(repo, "fine 2 in .repo")["person"]


def test_in_a_worktree_the_name_is_that_of_the_main_folder(repo: Repo, names: Path) -> None:
    beside = repo.path.parent / "beside"
    repo.git("worktree", "add", "-q", str(beside))
    assert "Fine in repo from now on" in say(repo, "fine 2 in repo", cwd=str(beside))["agent"]


HELPER = "<task-notification>\n<task-id>a1</task-id>\n<result>fine 2</result>\n</task-notification>"
OTHER_SESSION = '<cross-session-message from="uds:1" from-name="other">\nfine 2\n</cross-session-message>'


@pytest.mark.parametrize(
    "message",
    [HELPER, OTHER_SESSION, "yes, that's fine", "fine", "that's fine 2", "fine 2 but not 3", "", None],
)
def test_a_helpers_report_or_other_words_are_no_yes(repo: Repo, names: Path, message: str | None) -> None:
    before = names.read_text(encoding="utf-8")
    assert say(repo, message) == {"agent": "", "person": ""}
    assert names.read_text(encoding="utf-8") == before


def test_a_yes_that_cant_be_kept_is_told(repo: Repo, names: Path) -> None:
    assert "wasn't changed: There is no name on line 9" in say(repo, "fine 9")["agent"]
    names.unlink()
    assert "wasn't changed: the list isn't in its place" in say(repo, "fine 2")["person"]


def test_without_the_names_rule_it_is_a_message_like_any_other(repo: Repo, names: Path) -> None:
    repo.configure(rules={"names": False})
    assert say(repo, "fine 2") == {"agent": "", "person": ""}


def test_what_the_sweep_has_to_say_goes_with_the_yes(repo: Repo, names: Path) -> None:
    repo.configure(rules={"names": True}, sweep={"after_reply": True})
    waiting = repo.path / ".home-keeper/work/waiting/1.json"
    waiting.parent.mkdir(parents=True)
    waiting.write_text(json.dumps([[], ["Something went wrong."]]), encoding="utf-8")
    told = say(repo, "fine 2", session_id="s1")
    assert "Fine in repo" in told["agent"]
    assert "Something went wrong." in told["agent"]
    assert "Something went wrong." in told["person"]


def run_under(repo: Repo, programs: list[str], *args: str, stdin: str = "") -> tuple[int, str, str]:
    """
    Run a command that was started by these programs, the nearest one last. Only their names are made up.
    """
    folder = repo.path.parent / "programs"
    folder.mkdir(exist_ok=True)
    for name in programs:
        if not (folder / name).exists():
            (folder / name).symlink_to("/bin/sh")
    shells = [part for name in programs for part in (str(folder / name), "-c", '"$@"; exit $?', name)]
    done = start_apart([*shells, *args], repo.path, repo.env, stdin)
    return done.returncode, done.stdout, done.stderr


FINE = ("python3", ".home-keeper/home_keeper.py", "fine", "2")


@pytest.fixture
def installed(repo: Repo, names: Path) -> Repo:
    assert repo.keeper("install", ".").returncode == 0
    repo.commit()
    return repo


def test_a_person_in_their_own_terminal_is_not_held_up(installed: Repo, names: Path) -> None:
    code, output, problem = run_under(installed, ["terminal", "zsh"], *FINE)
    assert (code, problem) == (0, "")
    assert "Fine in repo" in output


@pytest.mark.parametrize("tool", ["claude", "codex"])
@pytest.mark.parametrize(
    "command",
    [
        "python3 .home-keeper/home_keeper.py fine 2",
        "K=.home-keeper/home_keeper.py; python3 $K fine 2",
        "cd .home-keeper && python3 -m home_keeper fine 2",
        "env -i PATH=$PATH HOME=$HOME python3 .home-keeper/home_keeper.py fine 2 && git commit -m x",
    ],
)
def test_an_agent_cant_say_it_however_it_writes_the_command(
    installed: Repo, names: Path, tool: str, command: str
) -> None:
    before = names.read_text(encoding="utf-8")
    code, _, problem = run_under(installed, ["terminal", tool, "zsh"], "sh", "-c", command)
    assert code == 2
    assert 'They type "fine 2 in repo" as their whole message' in problem
    assert names.read_text(encoding="utf-8") == before


@pytest.mark.parametrize("mark", ["CLAUDECODE", "CODEX_THREAD_ID"])
def test_a_command_that_outlives_its_agent_still_carries_its_mark(installed: Repo, names: Path, mark: str) -> None:
    code, _, problem = run_under(installed, ["terminal"], "env", f"{mark}=1", *FINE)
    assert (code, "Only the person can say this" in problem) == (2, True)


def test_where_the_parents_cant_be_seen_it_counts_as_an_agent(installed: Repo, names: Path) -> None:
    ps = installed.path.parent / "refused/ps"
    ps.parent.mkdir()
    ps.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")  # refused, as in Codex's sandbox
    ps.chmod(0o755)
    installed.env["PATH"] = f"{ps.parent}{os.pathsep}{installed.env['PATH']}"
    code, _, problem = run_under(installed, ["terminal"], *FINE)
    assert (code, "Only the person can say this" in problem) == (2, True)


def test_a_program_with_an_odd_name_among_them_is_no_problem(installed: Repo, names: Path) -> None:
    ps = installed.path.parent / "odd/ps"
    ps.parent.mkdir()
    ps.write_text("#!/bin/sh\nprintf '1 0 caf\\351\\n\\n2 1\\n'\n", encoding="utf-8")
    ps.chmod(0o755)
    installed.env["PATH"] = f"{ps.parent}{os.pathsep}{installed.env['PATH']}"
    code, output, problem = run_under(installed, ["terminal"], *FINE)
    assert (code, problem) == (0, "")
    assert "Fine in repo" in output


@pytest.mark.parametrize("tool", ["claude", "codex"])
def test_a_message_that_an_agent_types_to_another_one_is_no_yes(installed: Repo, names: Path, tool: str) -> None:
    before = names.read_text(encoding="utf-8")
    event = {"hook_event_name": "UserPromptSubmit", "cwd": str(installed.path), "prompt": "fine 2"}
    hook = ("python3", ".home-keeper/home_keeper.py", "hook")
    code, output, problem = run_under(installed, ["claude", "zsh", tool], *hook, stdin=json.dumps(event))
    assert (code, problem) == (0, "")
    assert "wasn't changed: Only the person can say this" in output
    assert "home_keeper.py fine 2" in output
    assert "type" not in output  # they just did
    assert names.read_text(encoding="utf-8") == before
    _, output, _ = run_under(installed, ["terminal", tool, tool], *hook, stdin=json.dumps(event))
    assert "Fine in repo" in output


@pytest.mark.parametrize("mark", ["CLAUDE_CODE_EXECPATH", "CODEX_THREAD_ID"])
def test_a_message_from_a_command_that_an_agent_ran_is_no_yes(installed: Repo, names: Path, mark: str) -> None:
    """
    The agent feeds the hook itself, or starts a second agent that outlives it. Both have the mark of its commands.
    """
    before = names.read_text(encoding="utf-8")
    event = {"hook_event_name": "UserPromptSubmit", "cwd": str(installed.path), "prompt": "fine 2"}
    hook = ("env", f"{mark}=1", "CLAUDECODE=1", "python3", ".home-keeper/home_keeper.py", "hook")
    code, output, problem = run_under(installed, ["terminal", "claude"], *hook, stdin=json.dumps(event))
    assert (code, problem) == (0, "")
    assert "wasn't changed: Only the person can say this" in output
    assert names.read_text(encoding="utf-8") == before


def test_a_hook_that_claude_code_runs_itself_has_another_mark(installed: Repo, names: Path) -> None:
    event = {"hook_event_name": "UserPromptSubmit", "cwd": str(installed.path), "prompt": "fine 2"}
    hook = ("env", "CLAUDECODE=1", "python3", ".home-keeper/home_keeper.py", "hook")
    _, output, _ = run_under(installed, ["terminal", "claude"], *hook, stdin=json.dumps(event))
    assert "Fine in repo" in output
