"""
What home-keeper costs, in tokens: what each step used, next to everything else that was used in the project.

The records here have the layout that Claude Code 2.1.354 and Codex 0.180.0 write, with only the lines that count.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from conftest import SCRIPT, Repo
from stand_in import StandIn
from test_sweep import Session, switch_on
from windows import Window, add_worktree

RUNS = ".home-keeper/work/runs.jsonl"


@pytest.fixture
def home(repo: Repo, tmp_path: Path) -> Repo:
    """
    A repo of a person whose tools have written nothing down yet, and who has set nothing in them.
    """
    for name in list(repo.env):
        if name.startswith(("CLAUDE", "CODEX", "DISABLE_")):
            del repo.env[name]
    folders = {"HOME": "home", "CLAUDE_CONFIG_DIR": "claude", "CODEX_HOME": "codex"}
    repo.env.update({name: str(tmp_path / folder) for name, folder in folders.items()})
    repo.commit()
    return repo


def tell_time(minutes_ago: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)).isoformat(timespec="milliseconds")


def add_run(repo: Repo, minutes_ago: float = 60, **more: object) -> None:
    run = {"when": tell_time(minutes_ago), "step": "sweep", "tool": "claude", **more}
    path = repo.path / RUNS
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(run) + "\n")


def use(new: int, cached: int, out: int) -> dict[str, int]:
    return {"new": new, "cached": cached, "out": out}


def show_cost(repo: Repo, *args: str) -> str:
    done = repo.keeper("cost", *args)
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def read_row(shown: str, name: str) -> list[str]:
    """
    The numbers in one row of the table: times, new, cached, written, and its size next to a conversation.
    """
    rows = [[cell.strip() for cell in line.strip("| ").split("|")] for line in shown.splitlines() if "|" in line]
    return next(row[1:] for row in rows if row[0] == name)


# What the script starts itself


def test_the_runs_of_each_step_are_added_up_with_cached_tokens_apart(home: Repo) -> None:
    add_run(home, tokens=use(4000, 0, 100))
    add_run(home, tokens=use(3500, 1200, 60))
    add_run(home, step="review", tokens=use(20_000, 90_000, 2000))
    shown = show_cost(home)
    assert read_row(shown, "Sweep")[:4] == ["2", "7,500", "1,200", "160"]
    assert read_row(shown, "Review")[:4] == ["1", "20,000", "90,000", "2,000"]
    assert read_row(shown, "Total")[:4] == ["3", "27,500", "91,200", "2,160"]


@pytest.mark.parametrize(
    ("tool", "numbers"), [("claude", ["1", "1,153", "30", "8"]), ("codex", ["1", "1,226", "13,440", "9"])]
)
def test_a_real_sweep_is_counted_exactly(home: Repo, models: StandIn, tool: str, numbers: list[str]) -> None:
    switch_on(home)
    home.env["PATH"] = f"{models.folder}{os.pathsep}{home.env['PATH']}"
    session = Session(home, models, tool)
    session.ask()
    home.write("fix_dates.py", "import re\n")
    session.finish()
    assert read_row(show_cost(home), "Sweep")[:4] == numbers


def test_without_any_run_it_says_so(home: Repo) -> None:
    assert "nothing yet" in show_cost(home)


# Next to everything else that was used


class Talk:
    """
    The record that Claude Code keeps of a conversation in this project.
    """

    tool = "claude"

    def __init__(self, repo: Repo, session: str = "s1", place: Path | None = None, part: str = "") -> None:
        self.session, self.place = session, place or repo.path
        projects = Path(repo.env["CLAUDE_CONFIG_DIR"]) / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(self.place))
        self.file = projects / session / "subagents" / f"{part}.jsonl" if part else projects / f"{session}.jsonl"
        self.is_part = bool(part)
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.answers = 0

    def add(self, minutes_ago: float, **entry: object) -> None:
        about = {"cwd": str(self.place), "sessionId": self.session, "isSidechain": self.is_part}
        when = tell_time(minutes_ago).replace("+00:00", "Z")
        with self.file.open("a", encoding="utf-8") as file:
            file.write(json.dumps({**about, **entry, "timestamp": when}, separators=(",", ":")) + "\n")

    def hear(self, minutes_ago: float, text: str) -> None:
        """
        What the agent gets: a message, or what a command said.
        """
        self.add(minutes_ago, type="user", message={"role": "user", "content": text})

    def answer(self, minutes_ago: float, new: int, cached: int, out: int, *, ends: bool = True) -> None:
        self.answers += 1
        usage = {"input_tokens": 2, "cache_creation_input_tokens": new - 2, "cache_read_input_tokens": cached}
        message = {
            "id": f"msg_{self.session}_{self.file.stem}_{self.answers}",
            "model": "claude-haiku-5-5",
            "stop_reason": "end_turn" if ends else "tool_use",
            "usage": {**usage, "output_tokens": out},
        }
        for _ in range(2):  # it writes one answer over several lines, each with all of the usage
            self.add(minutes_ago, type="assistant", message=message, version="2.1.354")


class CodexTalk(Talk):
    """
    The same for Codex. It writes what an answer used before what the answer's command said, and how full it is after.
    """

    tool = "codex"

    def __init__(self, repo: Repo, session: str = "s1", place: Path | None = None) -> None:
        self.session, self.place = session, place or repo.path
        day = Path(repo.env["CODEX_HOME"]) / "sessions/2026/12/27"
        day.mkdir(parents=True, exist_ok=True)
        self.file = day / f"rollout-2026-12-27T10-00-00-{session}.jsonl"
        self.answers = 0
        self.put(600, "session_meta", id=session, cwd=str(self.place))

    def put(self, minutes_ago: float, kind: str, **payload: object) -> None:
        with self.file.open("a", encoding="utf-8") as file:
            when = tell_time(minutes_ago).replace("+00:00", "Z")
            file.write(json.dumps({"timestamp": when, "type": kind, "payload": payload}, separators=(",", ":")) + "\n")

    def hear(self, minutes_ago: float, text: str) -> None:
        self.put(minutes_ago, "response_item", type="function_call_output", output=text)

    def answer(self, minutes_ago: float, new: int, cached: int, out: int, *, ends: bool = True) -> None:
        self.answers += 1
        count = {"input_tokens": new + cached, "cached_input_tokens": cached, "output_tokens": out}
        self.put(minutes_ago, "token_usage_record", response_id=f"resp_{self.session}_{self.answers}", usage=count)
        info = {"last_token_usage": {**count, "total_tokens": new + cached + out}, "model_context_window": 258_400}
        self.put(minutes_ago - 0.001, "event_msg", type="token_count", info=info, rate_limits=None)


TALKS = [Talk, CodexTalk]
EVERYTHING = "Everything used here (about)"


@pytest.mark.parametrize("kind", TALKS)
def test_each_number_has_its_share_of_everything_used(home: Repo, kind: type[Talk]) -> None:
    add_run(home, tool=kind.tool, tokens=use(4000, 0, 100))
    talk = kind(home)
    talk.answer(50, 10_000, 0, 1000)
    talk.answer(40, 2000, 90_000, 900)
    shown = show_cost(home)
    # The look of the sweep isn't in the conversation's record, so it is added to it.
    assert read_row(shown, EVERYTHING)[:4] == ["", "16,000", "90,000", "2,000"]
    assert read_row(shown, "Sweep")[:4] == ["1", "4,000 (25%)", "0", "100 (5.0%)"]


def test_agents_and_worktrees_of_the_project_count_and_other_projects_dont(home: Repo, tmp_path: Path) -> None:
    add_run(home, tokens=use(1000, 0, 100))
    home.git("worktree", "add", "-q", str(tmp_path / "beside"))
    Talk(home).answer(50, 1000, 0, 0)
    Talk(home, part="agent-a1").answer(50, 1000, 0, 0)
    Talk(home, "s2", place=home.path / "docs").answer(50, 1000, 0, 0)
    Talk(home, "s3", place=(tmp_path / "beside").resolve()).answer(50, 1000, 0, 0)
    # Another project, with a name that starts the same way
    Talk(home, "s4", place=Path(f"{home.path}-other")).answer(50, 500_000, 0, 0)
    CodexTalk(home, "s5", place=Path(f"{home.path}-other")).answer(50, 500_000, 0, 0)
    assert read_row(show_cost(home), EVERYTHING)[1] == "5,000"


def test_only_what_was_used_since_the_first_run_counts(home: Repo) -> None:
    """
    Before that, home-keeper wasn't there, or wrote nothing down. It would make the share look small.
    """
    add_run(home, 60, tokens=use(1000, 0, 100))
    talk = Talk(home)
    talk.answer(120, 500_000, 0, 0)
    talk.answer(50, 1000, 0, 0)
    assert read_row(show_cost(home), EVERYTHING)[1] == "2,000"


def test_the_days_can_be_set(home: Repo) -> None:
    add_run(home, 3 * 24 * 60, tokens=use(1000, 0, 100))
    add_run(home, 60, tokens=use(500, 0, 100))
    assert read_row(show_cost(home), "Total")[1].startswith("1,500")
    assert read_row(show_cost(home, "--days", "2"), "Total")[1].startswith("500")


def test_without_a_record_the_share_is_left_out_and_it_says_so(home: Repo) -> None:
    add_run(home, tokens=use(4000, 0, 100))
    shown = show_cost(home)
    assert EVERYTHING not in shown
    assert "%" not in shown
    assert "No share of everything used" in shown


def test_no_share_when_claude_code_has_deleted_a_part(home: Repo) -> None:
    add_run(home, 40 * 24 * 60, tokens=use(4000, 0, 100))
    Talk(home).answer(50, 10_000, 0, 1000)
    shown = show_cost(home, "--days", "60")
    assert EVERYTHING not in shown
    assert "deletes its records after 30 days" in shown
    home.write(".claude/settings.json", json.dumps({"cleanupPeriodDays": 90}))
    assert EVERYTHING in show_cost(home, "--days", "60")


# The turns that home-keeper causes


def hold_text(repo: Repo, tool: str, session: str = "s1") -> str:
    """
    The agent is about to send a name, and is told why it can't.
    """
    turn = {"turn_id": "t1"} if tool == "codex" else {}
    command = {"command": "gh issue create --title 'Ask Blue Heron' --body x"}
    event = {"hook_event_name": "PreToolUse", "session_id": session, "cwd": str(repo.path), "tool_input": command}
    done = repo.keeper("hook", stdin=json.dumps({**event, **turn}))
    return json.loads(done.stdout)["hookSpecificOutput"]["permissionDecisionReason"]


@pytest.mark.parametrize("kind", TALKS)
def test_the_answer_that_reads_why_text_was_held_is_counted(home: Repo, names: Path, kind: type[Talk]) -> None:
    talk = kind(home)
    talk.answer(1, 100, 40_000, 50, ends=False)  # the one that wanted to send it
    talk.hear(-0.01, hold_text(home, kind.tool))
    talk.answer(-0.02, 700, 41_000, 80, ends=False)
    talk.answer(-0.03, 10, 42_000, 90)  # what the agent does next is its own work
    shown = show_cost(home)
    assert read_row(shown, "Held text (about)")[:4] == ["1", "700 (99%)", "41,000 (49%)", "80 (47%)"]
    assert read_row(shown, "Total (about)")[1:4] == ["700 (99%)", "41,000 (49%)", "80 (47%)"]
    assert read_row(shown, EVERYTHING)[1:4] == ["710", "83,000", "170"]


@pytest.mark.parametrize("kind", TALKS)
def test_the_answer_that_reads_why_a_commit_was_held_is_counted(home: Repo, names: Path, kind: type[Talk]) -> None:
    assert home.keeper("install", ".").returncode == 0
    home.write("notes.md", "Ask Blue Heron\n")
    home.git("add", "notes.md")
    window = Window(home, kind.tool)
    mark = "CODEX_THREAD_ID" if kind.tool == "codex" else "CLAUDE_CODE_SESSION_ID"
    held = window.run(f"{mark}=s1 git commit -qm x")
    window.close()
    assert held.returncode == 1
    talk = kind(home)
    talk.hear(-0.05, held.stdout + held.stderr)
    talk.answer(-0.06, 700, 41_000, 80)
    assert read_row(show_cost(home), "Held commit (about)")[:4] == ["1", "700 (100%)", "41,000 (100%)", "80 (100%)"]


def test_a_held_commit_of_the_person_costs_nothing(home: Repo, names: Path) -> None:
    home.write("notes.md", "Ask Blue Heron\n")
    home.git("add", "notes.md")
    assert home.apart("check", "--staged").returncode == 1
    assert "nothing yet" in show_cost(home)


def test_a_turn_that_was_started_is_counted_until_it_ends(home: Repo) -> None:
    """
    Claude Code can be woken when a look finds something private, and then a whole turn is home-keeper's.
    """
    add_run(home, 10, step="woken agent", session="s1", caused="turn")
    talk = Talk(home)
    talk.hear(9.9, "home-keeper: notes.md may hold something private")
    talk.answer(9.8, 500, 30_000, 40, ends=False)
    talk.answer(9.7, 600, 31_000, 50)
    talk.hear(5, "Now paint the door")
    talk.answer(4.9, 10, 32_000, 60)
    assert read_row(show_cost(home), "Woken agent (about)")[:4] == ["1", "1,100 (99%)", "61,000 (66%)", "90 (60%)"]


@pytest.mark.parametrize("kind", TALKS)
def test_a_step_that_the_agent_does_itself_is_counted_from_start_to_end(home: Repo, kind: type[Talk]) -> None:
    add_run(home, 10, tool=kind.tool, step="review", session="s1", since=tell_time(20))
    talk = kind(home)
    talk.answer(30, 10, 0, 1)
    talk.answer(15, 500, 0, 40)
    talk.answer(5, 10, 0, 1)
    assert read_row(show_cost(home), "Review (about)")[1:4] == ["500 (98%)", "0", "40 (98%)"]


def test_a_turn_that_isnt_in_the_record_is_named(home: Repo) -> None:
    add_run(home, 10, step="held text", session="s1", caused="answer")
    shown = show_cost(home)
    assert read_row(shown, "Held text (about)")[:4] == ["1", "0", "0", "0"]
    assert "Not in these numbers: 1 time" in shown


def test_a_run_that_didnt_say_what_it_used_is_named(home: Repo) -> None:
    add_run(home, tokens=use(4000, 0, 100))
    add_run(home, tokens=None, failed="it took too long")
    shown = show_cost(home)
    assert read_row(shown, "Sweep")[:2] == ["2", "4,000"]
    assert "Not in these numbers: 1 time" in shown


# Next to what fits in a conversation


@pytest.mark.parametrize(("kind", "point"), [(Talk, "367,000"), (CodexTalk, "244,800")])
def test_the_size_is_shown_next_to_a_full_conversation(home: Repo, kind: type[Talk], point: str) -> None:
    add_run(home, tool=kind.tool, tokens=use(30_000, 6700, 0))
    kind(home).answer(50, 10_000, 0, 1000)
    shown = show_cost(home)
    assert read_row(shown, "Sweep")[4] == {"367,000": "10%", "244,800": "15%"}[point]
    assert f"holds about {point} tokens before it gets shortened" in shown


def test_the_size_that_the_project_gives_goes_first(home: Repo) -> None:
    home.configure(handoff={"shortened_at": 100_000})
    add_run(home, tokens=use(30_000, 0, 0))
    assert read_row(show_cost(home), "Sweep")[4] == "30%"


def test_without_a_known_size_it_is_left_out_and_it_says_so(home: Repo) -> None:
    add_run(home, tokens=use(30_000, 0, 0))
    shown = show_cost(home)
    assert read_row(shown, "Sweep") == ["1", "30,000", "0", "0"]
    assert "Nobody can say how much a conversation holds here" in shown


# What the person can read


@pytest.mark.parametrize(("tool", "command"), [("claude", "/usage"), ("codex", "/status")])
def test_for_a_skill_you_type_it_names_the_tools_own_command(home: Repo, tool: str, command: str) -> None:
    add_run(home, tool=tool, tokens=use(4000, 0, 100))
    assert f"The skills that you type aren't in here. Type {command}," in show_cost(home)


def test_estimates_are_explained_only_when_there_are_any(home: Repo) -> None:
    add_run(home, tokens=use(4000, 0, 100))
    assert "(about)" not in show_cost(home)
    Talk(home).answer(50, 10_000, 0, 1000)
    assert "is an estimate" in show_cost(home)


@pytest.mark.parametrize("days", ["0", "-1", "x"])
def test_a_wrong_number_of_days_is_refused(home: Repo, days: str) -> None:
    done = home.keeper("cost", "--days", days)
    assert done.returncode == 2
    assert "--days" in done.stderr


# What is written down


def test_a_run_from_before_this_command_counts(home: Repo) -> None:
    now = datetime.now().astimezone().strftime("%Y-%m-%dT%H:%M:%S%z")
    old = {"when": now, "step": "sweep", "tool": "claude", "model": "sonnet", "seconds": 9.1, "files": 1}
    home.write(RUNS, json.dumps({**old, "findings": 0, "tokens": use(3700, 0, 60), "failed": ""}) + "\n")
    assert read_row(show_cost(home), "Sweep")[:4] == ["1", "3,700", "0", "60"]


def test_a_broken_line_is_skipped_and_named(home: Repo) -> None:
    add_run(home, tokens=use(4000, 0, 100))
    with (home.path / RUNS).open("ab") as file:
        file.write(b'{"when": "2026-12\n\xff\xfe\n[]\n"text"\n\n')
    add_run(home, tool="another", tokens=use(1, 1, 1))
    add_run(home, tokens={"new": "many"})
    add_run(home, tokens=use(1000, 0, 10))
    shown = show_cost(home)
    assert read_row(shown, "Sweep")[:2] == ["2", "5,000"]
    assert "6 lines of .home-keeper/work/runs.jsonl can't be read" in shown


def test_a_line_that_waits_for_something_else_is_left_alone(home: Repo) -> None:
    """
    A step can write down more than what it used, such as how long a commit waited.
    """
    add_run(home, tokens=use(4000, 0, 100), waited=12.5)
    assert read_row(show_cost(home), "Sweep")[:2] == ["1", "4,000"]


def test_how_long_a_commit_waited_is_no_cost(home: Repo) -> None:
    """
    It used nothing, and a person's own commit has no tool.
    """
    add_run(home, 90, step="commit", tool="", waited=2.7, held=0, unread="")
    assert "nothing yet" in show_cost(home)
    add_run(home, 60, tokens=use(4000, 0, 100))
    add_run(home, 50, step="before a commit", tool="codex", waited=6.4, held=0, unread="")
    shown = show_cost(home)
    assert read_row(shown, "Total")[:2] == ["1", "4,000"]
    assert [word for word in ("ommit", "Codex", "can't be read", "Not in these numbers") if word in shown] == []


def test_two_sessions_can_write_at_once(home: Repo, names: Path) -> None:
    command = [sys.executable, str(SCRIPT), "hook"]
    given = {"command": "gh issue create --title 'Ask Blue Heron' --body x"}
    event = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": str(home.path), "tool_input": given}
    started = [
        subprocess.Popen(command, cwd=home.path, env=home.env, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
        for _ in range(12)
    ]
    for one in started:
        assert one.stdin
        one.stdin.write(json.dumps(event).encode())
        one.stdin.close()
    assert [one.wait() for one in started] == [0] * 12
    lines = (home.path / RUNS).read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["step"] for line in lines] == ["held text"] * 12


def test_what_a_worktree_used_stays_when_it_goes(home: Repo, names: Path) -> None:
    place = add_worktree(home)
    event = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": str(place)}
    given = {"command": "gh issue create --title 'Ask Blue Heron' --body x"}
    home.keeper("hook", stdin=json.dumps({**event, "tool_input": given}))
    home.git("worktree", "remove", "--force", str(place))
    assert "Held text" in show_cost(home)


def test_a_commit_is_held_as_usual_when_nothing_can_be_written_down(home: Repo, names: Path) -> None:
    home.write(".home-keeper/work", "a file where the folder should be\n")
    assert "this wasn't sent" in hold_text(home, "claude")
    assert "nothing yet" in show_cost(home)
