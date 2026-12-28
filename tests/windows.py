"""
A window in which an agent runs: a real, running program with the name of the agent, because that is how the script
knows which session came before.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path
from typing import NamedTuple

from conftest import MARKS, SCRIPT, Repo

SESSION_OF_A_COMMAND = {"claude": "CLAUDE_CODE_SESSION_ID", "codex": "CODEX_THREAD_ID"}
# Starts a program that no agent started, also when an agent runs these tests.
APART = """
import os, sys, time
parent = os.getpid()
if os.fork():
    os._exit(0)
while os.getppid() == parent:
    time.sleep(0.01)
os.execv(sys.argv[1], sys.argv[1:])
"""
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

    def __init__(self, repo: Repo, tool: str = "claude", stubs: Path | None = None, place: Path | None = None) -> None:
        self.repo, self.tool, self.session, self.place = repo, tool, "", place or repo.path
        env = {name: value for name, value in repo.env.items() if name not in MARKS}
        if stubs:
            env["PATH"] = f"{stubs}:{env['PATH']}"
        self.folder = repo.path.parent / f"window-{time.time_ns()}"
        self.folder.mkdir()
        (self.folder / tool).symlink_to("/bin/sh")
        self.ran = 0
        self.program = subprocess.Popen(
            [sys.executable, "-c", APART, str(self.folder / tool), "-c", WINDOW, tool],
            cwd=self.place,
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

    def tell(self, event: str, **more: object) -> Told:
        """
        What the tool tells the hook, and what the hook answers.
        """
        turn = {"turn_id": "t1"} if self.tool == "codex" else {}
        told = {"hook_event_name": event, "session_id": self.session, "cwd": str(self.place), **turn, **more}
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
        return self.run(f"cd '{self.place}' && {mark} '{sys.executable}' '{SCRIPT}' handoff {words}", stdin)

    def save(self, subject: str, text: str = "Next: paint the door.") -> str:
        done = self.handoff("save", stdin=f"{subject}\n\n{text}\n")
        assert (done.returncode, done.stderr) == (0, "")
        return done.stdout


def add_worktree(repo: Repo, path: str = ".claude/worktrees/paint") -> Path:
    repo.git("worktree", "add", "-q", "-b", Path(path).name, path)
    return (repo.path / path).resolve()
