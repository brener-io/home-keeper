"""
A window in which an agent runs: a real, running program with the name of the agent, because that is how the script
knows which session came before.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import NamedTuple

from conftest import MARKS, SCRIPT, Repo
from programs import LOOP, WINDOWS, name_program, open_apart, read_code, write_order

SESSION_OF_A_COMMAND = {"claude": "CLAUDE_CODE_SESSION_ID", "codex": "CODEX_THREAD_ID"}


class Told(NamedTuple):
    agent: str
    person: str


NOTHING = Told("", "")


class Window:
    """
    A window in which an agent runs, one session after another.
    """

    def __init__(self, repo: Repo, tool: str = "claude", stubs: Path | None = None, place: Path | None = None) -> None:
        self.repo, self.tool, self.session, self.place = repo, tool, "", place or repo.path
        self.began = self.place
        env = {name: value for name, value in repo.env.items() if name not in MARKS}
        if stubs:
            env["PATH"] = f"{stubs}{os.pathsep}{env['PATH']}"
        self.folder = repo.path.parent / f"window-{time.time_ns()}"
        self.folder.mkdir()
        self.ran = 0
        program = [str(name_program(self.folder, tool)), "-c", LOOP[WINDOWS], tool]
        self.program = open_apart(program, self.place, env, self.folder)

    def close(self) -> None:
        if self.program.stdin and not self.program.stdin.closed:
            self.program.stdin.close()
            read_code(self.folder / "code")

    def run(
        self, *args: str, stdin: str = "", env: Mapping[str, str] | None = None, folder: Path | None = None
    ) -> subprocess.CompletedProcess[str]:
        """
        The agent runs a command, in the folder that the window was opened in when none is given. What env holds counts
        for this one command.
        """
        assert self.program.stdin
        self.ran += 1
        file = self.folder / str(self.ran)
        write_order(file, args, env or {}, folder or self.began)
        Path(f"{file}.in").write_bytes(stdin.encode())
        self.program.stdin.write(f"{file}\n")
        self.program.stdin.flush()
        code = read_code(Path(f"{file}.code"))
        said, wrong = (Path(f"{file}.{end}").read_text(encoding="utf-8") for end in ("out", "err"))
        return subprocess.CompletedProcess(args, code, said, wrong)

    def keeper(
        self, *args: str, stdin: str = "", env: Mapping[str, str] | None = None, folder: Path | None = None
    ) -> subprocess.CompletedProcess[str]:
        return self.run(sys.executable, str(SCRIPT), *args, stdin=stdin, env=env, folder=folder)

    def tell(self, event: str, **more: object) -> Told:
        """
        What the tool tells the hook, and what the hook answers.
        """
        turn = {"turn_id": "t1"} if self.tool == "codex" else {}
        told = {"hook_event_name": event, "session_id": self.session, "cwd": str(self.place), **turn, **more}
        done = self.keeper("hook", stdin=json.dumps(told))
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
        mark = {SESSION_OF_A_COMMAND[self.tool]: self.session}
        return self.keeper("handoff", *args, stdin=stdin, env=mark, folder=self.place)

    def save(self, subject: str, text: str = "Next: paint the door.") -> str:
        done = self.handoff("save", stdin=f"{subject}\n\n{text}\n")
        assert (done.returncode, done.stderr) == (0, "")
        return done.stdout


def add_worktree(repo: Repo, path: str = ".claude/worktrees/paint") -> Path:
    repo.git("worktree", "add", "-q", "-b", Path(path).name, path)
    return (repo.path / path).resolve()


def days_ago(days: float) -> int:
    return int(time.time() - days * 24 * 3600)


@contextmanager
def refuse_to_write(folder: Path) -> Generator[None]:
    """
    As the sandbox of Codex does for a command in a worktree, with the main folder. A hook isn't in the sandbox.
    """
    folder.chmod(0o555)
    yield
    folder.chmod(0o755)
