from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest
from stand_in import StandIn

SCRIPT = Path(__file__).parent.parent / "home_keeper.py"
CONFIG = {
    "mode": "block",
    "limits": {"AGENTS.md": 10, "STATUS.md": 10},
    "root_allow": ["AGENTS.md", "STATUS.md", "README.md"],
    "ignore": ["vendor/*"],
}


# What the tools put in the environment of an agent's commands. An agent may be running these tests.
MARKS = ("CLAUDECODE", "CLAUDE_CODE_EXECPATH", "CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID")

# Starts a command as a program of its own, as in the person's terminal: with no agent among the programs that started
# it, also when an agent runs these tests.
APART = """
import os, subprocess, sys, time
parent = os.getpid()
if os.fork():
    os._exit(0)
while os.getppid() == parent:
    time.sleep(0.01)
code = subprocess.call(sys.argv[2:])
with open(sys.argv[1], "w") as file:
    file.write(str(code))
"""


def start_apart(
    args: list[str], folder: Path, env: dict[str, str], stdin: str = ""
) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as kept:
        code = Path(kept) / "code"
        done = subprocess.run(
            [sys.executable, "-c", APART, str(code), *args],
            cwd=folder,
            env={name: value for name, value in env.items() if name not in MARKS},
            input=stdin,
            text=True,
            capture_output=True,  # which also waits until the command has ended
            check=False,
        )
        for _ in range(500):  # it writes the code just after it has closed its output
            if code.is_file() and code.read_text():
                break
            time.sleep(0.01)
        return subprocess.CompletedProcess(args, int(code.read_text()), done.stdout, done.stderr)


class Repo:
    """
    A real, throwaway git repo that the real script runs against.
    """

    def __init__(self, path: Path) -> None:
        self.path = path
        self.env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        self.env.update(
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_CONFIG_SYSTEM=os.devnull,
            GIT_AUTHOR_NAME="t",
            GIT_AUTHOR_EMAIL="t@example.com",
            GIT_COMMITTER_NAME="t",
            GIT_COMMITTER_EMAIL="t@example.com",
        )

    def run(self, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            args,
            cwd=self.path,
            env=self.env,
            input=stdin,
            text=True,
            capture_output=True,
            check=False,
        )

    def git(self, *args: str) -> None:
        done = self.run("git", *args)
        assert done.returncode == 0, done.stderr

    def keeper(self, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
        return self.run(sys.executable, str(SCRIPT), *args, stdin=stdin)

    def apart(self, *args: str, stdin: str = "") -> subprocess.CompletedProcess[str]:
        """
        The same, where no agent started it.
        """
        return start_apart([sys.executable, str(SCRIPT), *args], self.path, self.env, stdin)

    def configure(self, **changes: object) -> None:
        self.write(".home-keeper/config.json", json.dumps({**CONFIG, **changes}))

    def write(self, path: str, text: str) -> None:
        target = self.path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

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
