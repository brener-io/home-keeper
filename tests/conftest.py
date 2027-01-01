from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from functools import partial
from pathlib import Path
from typing import Any

import pytest
from programs import LIMIT, find_sh, run_apart
from stand_in import StandIn
from with_try_outs import HOW, PLAN, STEPS, Tried, commit, find_folder

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills/home-repair/home_keeper.py"  # not a link to it, which is a text file on some computers
MODULES = SCRIPT.parent / "keeper"
CONFIG = {
    "mode": "block",
    "limits": {"AGENTS.md": 10, "STATUS.md": 10},
    "root_allow": ["AGENTS.md", "STATUS.md", "README.md"],
    "ignore": ["vendor/*"],
}


# What the tools put in the environment of an agent's commands. An agent may be running these tests.
MARKS = ("CLAUDECODE", "CLAUDE_CODE_EXECPATH", "CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID")
# How the names start of what a person, an agent or home-keeper itself may have set for Git and the tools.
SET_OUTSIDE = ("GIT_", "XDG_", "CLAUDE", "CODEX_", "DISABLE_", "FORCE_AUTOUPDATE_", "HOME_KEEPER_")


def start_apart(
    args: list[str], folder: Path, env: dict[str, str], stdin: str = ""
) -> subprocess.CompletedProcess[str]:
    """
    Run it as in the person's own terminal, where no agent started it.
    """
    return run_apart(args, folder, {name: value for name, value in env.items() if name not in MARKS}, stdin)


def pytest_configure(config: pytest.Config) -> None:
    """
    Each copy of the script that a test installs gets a cache of its own, so those go away together after the tests.
    """
    tempfile.gettempdir()  # which remembers it, so that pytest's own folders stay where they were
    os.environ["TMPDIR"] = tempfile.mkdtemp(prefix="home-keeper-tests-")
    config.add_cleanup(partial(shutil.rmtree, os.environ["TMPDIR"], ignore_errors=True))


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--part", metavar="1/4", help="only this part of the tests, so that parts can run side by side")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if not config.getoption("--part"):
        return
    number, parts = map(int, config.getoption("--part").split("/"))
    if not 1 <= number <= parts:
        raise pytest.UsageError(f"--part {number}/{parts}: there is no such part")
    left_out = list(items)
    items[:] = items[number - 1 :: parts]  # by turns, because some files take far longer than others
    del left_out[number - 1 :: parts]
    config.hook.pytest_deselected(items=left_out)


def read_answer(done: subprocess.CompletedProcess[str]) -> dict[str, Any]:
    assert (done.returncode, done.stderr) == (0, "")
    return json.loads(done.stdout) if done.stdout else {}


def why_not(answer: dict[str, Any]) -> str:
    """
    What the agent reads when the command isn't run.
    """
    assert answer, "it was let through without a word"
    output = answer["hookSpecificOutput"]
    assert output["hookEventName"] == "PreToolUse"
    assert output["permissionDecision"] == "deny"
    return output["permissionDecisionReason"]


class Repo:
    """
    A real, throwaway git repo that the real script runs against, of a person with an empty home folder who has set
    nothing. No agent has put its marks there: a test that needs one sets it.
    """

    def __init__(self, path: Path) -> None:
        self.path = path
        self.env = {name: value for name, value in os.environ.items() if not name.startswith(SET_OUTSIDE)}
        self.set_home(Path(tempfile.mkdtemp(prefix="home-", dir=os.environ["TMPDIR"])))  # which goes after the tests
        self.env.update(
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_CONFIG_SYSTEM=os.devnull,
            GIT_AUTHOR_NAME="t",
            GIT_AUTHOR_EMAIL="t@example.com",
            GIT_COMMITTER_NAME="t",
            GIT_COMMITTER_EMAIL="t@example.com",
        )

    def set_home(self, folder: Path) -> None:
        self.env.update(HOME=str(folder), USERPROFILE=str(folder))

    def at(self, folder: Path) -> Repo:
        """
        Another folder with the same surroundings, such as a worktree of this repo.
        """
        other = Repo(folder)
        other.env = self.env
        return other

    def run(
        self, *args: str, stdin: str | None = None, env: Mapping[str, str] | None = None
    ) -> subprocess.CompletedProcess[str]:
        """
        Run it in this repo. What env holds counts for this one command.
        """
        return subprocess.run(
            args,
            cwd=self.path,
            env={**self.env, **(env or {})},
            input=stdin,
            encoding="utf-8",
            capture_output=True,
            check=False,
            timeout=LIMIT,
        )

    def run_line(self, line: str) -> subprocess.CompletedProcess[str]:
        """
        Run a line of a shell, as an agent does.
        """
        return self.run(find_sh(), "-c", line)

    def git(self, *args: str) -> None:
        done = self.run("git", *args)
        assert done.returncode == 0, done.stderr

    def keeper(
        self, *args: str, stdin: str | None = None, env: Mapping[str, str] | None = None
    ) -> subprocess.CompletedProcess[str]:
        return self.run(sys.executable, str(SCRIPT), *args, stdin=stdin, env=env)

    def apart(self, *args: str, stdin: str = "") -> subprocess.CompletedProcess[str]:
        """
        The same, where no agent started it.
        """
        return start_apart([sys.executable, str(SCRIPT), *args], self.path, self.env, stdin)

    def tell(self, event: str, **more: object) -> dict[str, Any]:
        """
        What the hook answers to an event of a tool. Empty when it has nothing to say.
        """
        return read_answer(self.keeper("hook", stdin=self.describe(event, more)))

    def tell_apart(self, event: str, **more: object) -> dict[str, Any]:
        """
        The same, where no agent started it.
        """
        return read_answer(self.apart("hook", stdin=self.describe(event, more)))

    def describe(self, event: str, more: Mapping[str, object]) -> str:
        return json.dumps({"hook_event_name": event, "cwd": str(self.path), **more})

    def read_runs(self, step: str = "") -> list[dict[str, Any]]:
        """
        What home-keeper wrote down about its own use of tokens, of one step or of all.
        """
        lines = (self.path / ".home-keeper/work/runs.jsonl").read_text(encoding="utf-8").splitlines()
        return [run for run in map(json.loads, lines) if step in ("", run["step"])]

    def configure(self, **changes: object) -> None:
        self.write(".home-keeper/config.json", json.dumps({**CONFIG, **changes}))

    def write(self, path: str, text: str) -> None:
        target = self.path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text.encode())  # with the same line ends on Windows

    def commit(self) -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "--no-verify", "-m", "x")

    def try_commit(self) -> subprocess.CompletedProcess[str]:
        """
        Commit with the hooks on, the way a person would.
        """
        self.git("add", "-A")
        return self.run("git", "commit", "-q", "-m", "x")

    def check_staged(self) -> subprocess.CompletedProcess[str]:
        self.git("add", "-A")
        return self.keeper("check", "--staged")

    def save_event(self, path: str) -> subprocess.CompletedProcess[str]:
        """
        What Claude Code sends the hook after an agent writes a file.
        """
        event = {"tool_name": "Write", "tool_input": {"file_path": str(self.path / path)}}
        return self.keeper("hook", stdin=json.dumps(event))


def write_code(repo: Repo, path: str, lines: int, start: int = 0) -> None:
    repo.write(path, "".join(f"step_{number} = {number}\n" for number in range(start, start + lines)))


@pytest.fixture
def bare_repo(tmp_path: Path) -> Repo:
    """
    A git repo that does not use home-keeper yet.
    """
    path = tmp_path.resolve() / "repo"
    path.mkdir()
    repo = Repo(path)
    repo.git("init", "-q", "-b", "main")
    return repo


@pytest.fixture
def repo(bare_repo: Repo) -> Repo:
    """
    A git repo with home-keeper's settings in place, in block mode.
    """
    bare_repo.configure()
    return bare_repo


@pytest.fixture
def shop(repo: Repo) -> Repo:
    """
    A project with a copy of this version that renews itself, on a computer without any skills.
    """
    home = repo.path.parent / "home"
    home.mkdir()
    repo.set_home(home)
    done = repo.keeper("install", ".")
    assert done.returncode == 0, done.stderr
    repo.configure(setup={"done": True, "renew_copy": True})
    repo.commit()
    return repo


@pytest.fixture
def tried(bare_repo: Repo) -> Tried:
    """
    A try-out with every number of its plan done. Number 2 has two commits, 3 links to where it put the plan, and 4
    stands alone.
    """
    mine = bare_repo
    mine.write("AGENTS.md", "# Rules\n\nThe plan is in PLAN.md, and the rest in docs/how.md.\n")
    mine.write("PLAN.md", PLAN)
    mine.write("docs/how.md", HOW)
    mine.write("docs/old.md", "# Old\n\nThis is finished.\n")
    mine.write("docs/index.md", "# Index\n\nSee how.md and old.md.\n")
    mine.commit()
    plan = mine.path.parent / "plan.json"
    plan.write_text(json.dumps({"notes": STEPS}), encoding="utf-8")
    done = mine.keeper("try-out", "start", "--plan", str(plan))
    assert (done.returncode, done.stderr) == (0, "")
    plan.unlink()
    folder = find_folder(mine)
    there = mine.at(folder)
    there.write("docs/how.md", HOW.replace("Way 19 goes like this.\n", ""))
    commit(there, "1: Shorten how it works")
    there.git("mv", "PLAN.md", "docs/plan.md")
    there.write("docs/plan.md", PLAN.replace("Step 3 of the plan has words of its own.\n", ""))
    rules = (folder / "AGENTS.md").read_text(encoding="utf-8")
    there.write("AGENTS.md", rules.replace("PLAN.md", "docs/plan.md"))
    commit(there, "2: Move the plan to docs")
    there.write("docs/index.md", "# Index\n\nSee how.md, old.md and plan.md.\n")
    commit(there, "3: Name the plan in the index")
    there.git("rm", "-q", "docs/old.md")
    commit(there, "4: Remove what is finished")
    there.write("docs/plan.md", PLAN)
    commit(there, "2: Put back the third step")
    return Tried(mine, there, folder.name.rpartition("-try-out-")[2])


@pytest.fixture
def names(repo: Repo) -> Path:
    """
    A list of made-up private names, outside the repo, with the names rule on in warn mode.
    """
    path = repo.path.parent / "names.txt"
    path.write_text("# Names that stay out\nBlue Heron\nAna\n", encoding="utf-8")
    repo.git("config", "home-keeper.names", str(path))
    repo.configure(mode="warn", rules={"names": True})
    repo.commit()
    return path


@pytest.fixture
def models(tmp_path: Path) -> StandIn:
    """
    Programs in place of Claude Code and Codex. A test has to put their folder in the PATH.
    """
    return StandIn(tmp_path / "bin")
