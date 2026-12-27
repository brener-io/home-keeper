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
