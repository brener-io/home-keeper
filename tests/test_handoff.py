"""
One session saves a handoff, and the next one gets it.

Each window here is a real, running program with the name of an agent, because that is how the script knows which
session came before.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

import pytest
from conftest import MARKS, SCRIPT, Repo

ON = {"pick_up": True}
SESSION_OF_A_COMMAND = {"claude": "CLAUDE_CODE_SESSION_ID", "codex": "CODEX_THREAD_ID"}
# Runs one file after another, all from the same program.
WINDOW = 'while read -r file; do sh "$file" <"$file.in" >"$file.out" 2>"$file.err"; echo $? >"$file.code"; done'


class Told(NamedTuple):
    agent: str
    person: str


NOTHING = Told("", "")


class Window:
    """
    A window in which an agent runs, one session after another.
    """

    def __init__(self, repo: Repo, tool: str = "claude", stubs: Path | None = None) -> None:
        self.repo, self.tool, self.session = repo, tool, ""
        env = {name: value for name, value in repo.env.items() if name not in MARKS}
        if stubs:
            env["PATH"] = f"{stubs}:{env['PATH']}"
        self.folder = repo.path.parent / f"window-{time.time_ns()}"
        self.folder.mkdir()
        (self.folder / tool).symlink_to("/bin/sh")
        self.ran = 0
        self.program = subprocess.Popen(
            [str(self.folder / tool), "-c", WINDOW, tool],
            cwd=repo.path,
            env=env,
            stdin=subprocess.PIPE,
            text=True,
        )

    def close(self) -> None:
        assert self.program.stdin
        self.program.stdin.close()
        self.program.wait()

    def run(self, command: str, stdin: str = "") -> subprocess.CompletedProcess[str]:
        assert self.program.stdin
        self.ran += 1
        file = self.folder / str(self.ran)
        file.write_text(command, encoding="utf-8")
        Path(f"{file}.in").write_text(stdin, encoding="utf-8")
        self.program.stdin.write(f"{file}\n")
        self.program.stdin.flush()
        code = Path(f"{file}.code")
        for _ in range(1000):
            if code.is_file() and code.read_text(encoding="utf-8").endswith("\n"):
                break
            time.sleep(0.01)
        said, wrong = (Path(f"{file}.{end}").read_text(encoding="utf-8") for end in ("out", "err"))
        return subprocess.CompletedProcess(command, int(code.read_text(encoding="utf-8")), said, wrong)

    def tell(self, event: str, **more: str) -> Told:
        """
        What the tool tells the hook, and what the hook answers.
        """
        told = {"hook_event_name": event, "session_id": self.session, "cwd": str(self.repo.path), **more}
        done = self.run(f"'{sys.executable}' '{SCRIPT}' hook", json.dumps(told))
        assert (done.returncode, done.stderr) == (0, "")
        answer = json.loads(done.stdout) if done.stdout else {}
        output = answer.get("hookSpecificOutput", {})
        assert output.get("hookEventName", event) == event
        return Told(output.get("additionalContext", ""), answer.get("systemMessage", ""))

    def start(self, session: str, source: str = "startup") -> Told:
        self.session = session
        return self.tell("SessionStart", source=source)

    def clear(self, session: str) -> Told:
        return self.start(session, "clear")

    def say(self, message: str = "go on") -> Told:
        return self.tell("UserPromptSubmit", prompt=message)

    def handoff(self, *args: str, stdin: str = "") -> subprocess.CompletedProcess[str]:
        """
        The agent runs the command, with the session's number in its environment as the tool puts it there.
        """
        words = " ".join(f"'{word}'" for word in args)
        mark = f"{SESSION_OF_A_COMMAND[self.tool]}='{self.session}'"
        return self.run(f"{mark} '{sys.executable}' '{SCRIPT}' handoff {words}", stdin)

    def save(self, subject: str, text: str = "Next: paint the door.") -> str:
        done = self.handoff("save", stdin=f"{subject}\n\n{text}\n")
        assert (done.returncode, done.stderr) == (0, "")
        return done.stdout


def stub_ps(folder: Path, script: str) -> Path:
    """
    A folder with a ps of its own, for what can't be had for real in a test.
    """
    folder.mkdir()
    (folder / "ps").write_text(f"#!/bin/sh\n{script}\n", encoding="utf-8")
    (folder / "ps").chmod(0o755)
    return folder


@pytest.fixture
def on(repo: Repo) -> Repo:
    """
    A repo where the pick-up is switched on.
    """
    repo.configure(handoff=ON)
    repo.commit()
    return repo


@pytest.fixture
def window(on: Repo) -> Iterator[Window]:
    opened = Window(on)
    yield opened
    opened.close()


@pytest.fixture
def other(on: Repo) -> Iterator[Window]:
    opened = Window(on)
    yield opened
    opened.close()


def test_after_a_clear_the_new_session_has_the_handoff(window: Window) -> None:
    window.start("s1")
    window.say("paint the shed")
    window.save("The shed", "Next: paint the door.")
    told = window.clear("s2")
    first, second = told.agent.splitlines()[:2]
    assert first == "Handoff: The shed"
    assert second.startswith(time.strftime("Written %Y-%m-%d "))
    assert "on branch main" in second
    assert "Next: paint the door." in told.agent
    assert "The shed" in told.person


def test_a_second_clear_before_any_message_gives_it_again(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    window.clear("s2")
    assert window.clear("s3").agent.startswith("Handoff: The shed\n")
    assert window.clear("s4").agent.startswith("Handoff: The shed\n")


def test_it_is_used_at_the_first_message(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    window.clear("s2")
    window.say()
    assert window.clear("s3") == NOTHING


def test_a_used_one_stays_for_when_the_new_session_crashes(window: Window) -> None:
    window.start("s1")
    window.save("The shed", "Next: paint the door.")
    window.clear("s2")
    window.say()
    window.start("s3")
    assert "s1" in (listed := window.handoff("list").stdout)
    assert "The shed" in listed
    assert "used" in listed
    assert "Next: paint the door." in window.handoff("take", "s1").stdout


def test_a_message_in_the_session_that_saved_it_does_not_use_it(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    window.say("thanks")
    assert window.clear("s2").agent.startswith("Handoff: The shed\n")


def test_nothing_saved_gives_nothing_after_a_clear(window: Window, other: Window) -> None:
    other.start("o1")
    other.save("The roof")
    window.start("s1")
    assert window.clear("s2") == NOTHING


def test_two_sessions_cleared_at_once_each_get_their_own(window: Window, other: Window) -> None:
    window.start("s1")
    other.start("o1")
    window.save("The shed")
    other.save("The roof")
    assert window.clear("s2").agent.startswith("Handoff: The shed\n")
    assert other.clear("o2").agent.startswith("Handoff: The roof\n")
    window.say()
    assert window.clear("s3") == NOTHING
    assert other.clear("o3").agent.startswith("Handoff: The roof\n")


def test_a_second_handoff_replaces_the_first_and_starts_unused(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    window.clear("s2")
    window.say()
    window.start("s1", "resume")
    window.save("The gate")
    assert window.handoff("list").stdout.count("s1") == 1
    assert window.clear("s3").agent.startswith("Handoff: The gate\n")


def test_a_new_one_after_a_used_one(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    window.clear("s2")
    window.say()
    window.save("The gate")
    assert window.clear("s3").agent.startswith("Handoff: The gate\n")


def test_a_shortened_session_gets_its_own_back_each_time(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    for _ in range(2):
        assert window.start("s1", "compact").agent.startswith("Handoff: The shed\n")
        window.say()
    assert window.clear("s2").agent.startswith("Handoff: The shed\n")


def test_a_shortened_session_does_not_get_one_of_another_session(window: Window, other: Window) -> None:
    other.start("o1")
    other.save("The roof")
    window.start("s1")
    window.save("The shed")
    window.clear("s2")
    window.say()
    assert window.start("s2", "compact") == NOTHING


def test_a_new_session_hears_which_ones_wait(window: Window, other: Window) -> None:
    window.start("s1")
    window.save("The shed", "Next: paint the door.")
    other.start("o1")
    other.save("The roof")
    told = window.start("s2")
    assert "2 handoffs are waiting" in told.agent
    assert "\n" not in told.agent
    today = time.strftime("%Y-%m-%d ")
    for subject, session in (("The shed", "s1"), ("The roof", "o1")):
        assert f'"{subject}" of {today}' in told.agent
        assert f'"{subject}" of {today}' in told.person
        assert f"handoff take {session}" in told.agent or f"({session})" in told.agent
    assert "Ask" in told.agent
    assert "paint the door" not in told.agent


def test_a_new_session_hears_nothing_when_none_wait(window: Window) -> None:
    assert window.start("s1") == NOTHING
    window.save("The shed")
    window.clear("s2")
    window.say()
    assert window.start("s3") == NOTHING


def test_one_that_was_taken_no_longer_waits(window: Window) -> None:
    window.start("s1")
    window.save("The shed", "Next: paint the door.")
    window.start("s2")
    taken = window.handoff("take", "s1")
    assert taken.returncode == 0
    assert taken.stdout.startswith("Handoff: The shed\n")
    assert "Next: paint the door." in taken.stdout
    assert window.start("s3") == NOTHING


@pytest.mark.parametrize("source", ["resume", "fork"])
def test_an_old_session_and_a_copy_get_nothing(window: Window, source: str) -> None:
    window.start("s1")
    window.save("The shed")
    assert window.start("s1" if source == "resume" else "s2", source) == NOTHING


def test_after_going_back_a_clear_gives_the_one_of_that_session(window: Window, other: Window) -> None:
    window.start("s1")
    window.save("The shed")
    other.start("o1")
    other.start("s1", "resume")
    assert other.clear("o2").agent.startswith("Handoff: The shed\n")


def test_the_new_agent_hears_how_far_to_trust_it(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    for told in (window.start("s1", "compact").agent, window.clear("s2").agent, window.handoff("take", "s1").stdout):
        assert "branches, pull requests and tickets" in told
        assert "only for exactly what it names" in told


def test_a_process_number_that_is_used_again_is_another_program(on: Repo) -> None:
    started = on.path.parent / "started"
    started.write_text("2026", encoding="utf-8")
    # The real programs, but they started in the year that the test says.
    ps = f'/bin/ps "$@" | sed "s/ 20[0-9][0-9] / $(cat \'{started}\') /"'
    window = Window(on, stubs=stub_ps(on.path.parent / "stubs", ps))
    window.start("s1")
    window.save("The shed")
    assert window.clear("s2").agent.startswith("Handoff: The shed\n")
    started.write_text("2027", encoding="utf-8")
    assert "1 handoff is waiting" in window.clear("s3").agent
    window.close()


def test_a_clear_that_cannot_be_followed_is_like_a_new_session(on: Repo) -> None:
    window = Window(on, stubs=stub_ps(on.path.parent / "stubs", "echo 'not permitted' >&2; exit 1"))
    window.start("s1")
    assert "doesn't get it by itself" in window.save("The shed")
    assert "1 handoff is waiting" in window.clear("s2").agent
    window.close()


def test_a_program_with_two_sessions_open_is_like_a_new_session(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    window.start("s2")
    window.session = "s1"
    window.say()
    assert "1 handoff is waiting" in window.clear("s3").agent


def test_codex_gets_it_with_the_first_message(on: Repo) -> None:
    window = Window(on, "codex")
    window.start("s1")
    window.say()
    window.save("The shed")
    # Codex tells of the clear only when the person types, and tells of the message right after it.
    assert window.clear("s2").agent.startswith("Handoff: The shed\n")
    window.say()
    assert window.clear("s3") == NOTHING
    window.close()


def test_a_helper_of_the_agent_gets_and_uses_nothing(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    window.clear("s2")
    assert window.tell("SessionStart", source="startup", agent_id="h1") == NOTHING
    window.tell("UserPromptSubmit", prompt="look around", agent_id="h1")
    assert window.clear("s3").agent.startswith("Handoff: The shed\n")


@pytest.mark.parametrize("settings", [{}, {"handoff": {}}, {"handoff": {"pick_up": False}}, {"mode": "off"}])
def test_the_pick_up_is_off_unless_the_settings_say_so(repo: Repo, settings: dict[str, object]) -> None:
    repo.configure(**({"handoff": ON} if "mode" in settings else {}), **settings)
    window = Window(repo)
    window.start("s1")
    assert "handoff take s1" in window.save("The shed")
    assert window.clear("s2") == NOTHING
    assert window.start("s3") == NOTHING
    assert window.handoff("take", "s1").stdout.startswith("Handoff: The shed\n")
    window.close()


def test_saving_says_if_the_next_session_gets_it_by_itself(window: Window) -> None:
    window.session = "s1"
    assert "handoff take s1" in window.save("The shed")  # no hook told of this session
    window.start("s1")
    assert "gets it by itself" in window.save("The shed")


def test_a_text_that_is_too_long_is_not_saved(window: Window) -> None:
    window.start("s1")
    refused = window.handoff("save", stdin="The shed\n\n" + "\u00e9" * 5000)
    assert refused.returncode == 2
    assert "Nothing was saved" in refused.stderr
    too_many = int(refused.stderr.split("at least ")[1].split()[0])
    assert window.clear("s2") == NOTHING
    fits = "x" + "\u00e9" * ((10_000 - too_many - 1) // 2)
    window.save("The shed", fits)
    told = window.start("s2", "compact").agent
    assert fits in told
    assert 9_900 < len(window.clear("s3").agent.encode()) <= 10_000


@pytest.mark.parametrize("given", ["", "\n\n", "Only a subject\n", "x" * 101 + "\n\ntext"])
def test_a_handoff_needs_a_short_subject_and_a_text(window: Window, given: str) -> None:
    window.start("s1")
    refused = window.handoff("save", stdin=given)
    assert refused.returncode == 2
    assert "first line" in refused.stderr
    assert window.handoff("list").stdout == "No handoffs here.\n"


def test_only_an_agent_saves_one(on: Repo) -> None:
    refused = on.apart("handoff", "save", stdin="The shed\n\nNext: paint the door.\n")
    assert refused.returncode == 2
    assert "Only an agent" in refused.stderr


def test_git_does_not_see_it(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    window.clear("s2")
    assert window.repo.run("git", "status", "--porcelain", "-uall").stdout == ""


def test_the_newest_ten_are_named(window: Window) -> None:
    for number in range(12):
        window.session = f"s{number}"
        window.save(f"Job {number}")
    told = window.start("new")
    assert "12 handoffs are waiting" in told.agent
    assert told.agent.count("Job") == told.person.count("Job") == 10
    assert "and 2 older" in told.person


def test_a_damaged_handoff_does_not_stop_the_others(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    window.repo.write(".home-keeper/work/handoffs/s0.json", '{"subject": ')
    window.repo.write(".home-keeper/work/handoffs/s9.json", "[1]")
    assert window.clear("s2").agent.startswith("Handoff: The shed\n")


def test_wrong_settings_are_told_and_stop_nothing(window: Window) -> None:
    window.start("s1")
    window.repo.write(".home-keeper/config.json", '{"handoff": {"pick_up": "yes"}}')
    told = window.clear("s2")
    assert told.agent == ""
    assert "handoff.pick_up must be true or false" in told.person


def test_taking_one_that_is_not_there(window: Window) -> None:
    refused = window.handoff("take", "../sessions/s1")
    assert refused.returncode == 2
    assert "handoff list" in refused.stderr


def test_saving_is_not_sending(names: Path, repo: Repo) -> None:
    """
    A handoff may say what was sent and to whom. It stays on this computer.
    """
    command = (
        "python3 .home-keeper/home_keeper.py handoff save <<'EOF'\nThe shed\n\n"
        "Blue Heron waits for gh issue comment 3 --body-file notes.md, and git push is done.\nEOF"
    )
    event = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}}
    done = repo.keeper("hook", stdin=json.dumps({**event, "cwd": str(repo.path)}))
    assert (done.returncode, done.stdout) == (0, "")


def test_a_clear_is_followed_in_another_language_and_time_zone(window: Window) -> None:
    window.start("s1")
    window.save("The shed")
    window.session = "s2"
    told = {"hook_event_name": "SessionStart", "session_id": "s2", "source": "clear", "cwd": str(window.repo.path)}
    # The person changed the settings of the computer, and the tool goes on with the old ones.
    done = window.run(f"TZ=Asia/Tokyo LC_ALL=nl_NL.UTF-8 '{sys.executable}' '{SCRIPT}' hook", json.dumps(told))
    assert "Handoff: The shed" in done.stdout


def test_an_agent_that_another_one_started_saves_its_own(window: Window) -> None:
    window.start("s1")
    # Claude Code started by Codex has the number of both.
    marks = "CODEX_THREAD_ID=c1 CLAUDE_CODE_SESSION_ID=s1"
    done = window.run(f"{marks} '{sys.executable}' '{SCRIPT}' handoff save", "The shed\n\nNext: paint the door.\n")
    assert done.returncode == 0
    assert "handoff take s1" in window.handoff("list").stdout


def test_the_newest_comes_first(window: Window) -> None:
    for session, subject in (("s2", "Middle"), ("s3", "Last"), ("s1", "First")):
        window.session = session
        window.save(subject)
    for session, saved in (("s1", 1_000_000), ("s2", 2_000_000), ("s3", 3_000_000)):
        file = window.repo.path / f".home-keeper/work/handoffs/{session}.json"
        file.write_text(json.dumps({**json.loads(file.read_text(encoding="utf-8")), "saved": saved}), encoding="utf-8")
    listed = window.handoff("list").stdout
    assert listed.index("Last") < listed.index("Middle") < listed.index("First")
