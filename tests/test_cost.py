"""
What home-keeper costs, in tokens: what each step used, next to everything else that was used in the project.

The records here have the layout that Claude Code 2.1.354 and Codex 0.180.0 write, with only the lines that count.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from conftest import Repo
from stand_in import StandIn
from test_sweep import Session, switch_on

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


@pytest.mark.parametrize(("tool", "numbers"), [("claude", ["1", "1,153", "30", "8"]), ("codex", ["1", "1,226", "13,440", "9"])])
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
