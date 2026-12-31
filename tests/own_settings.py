"""
A person who works in a project, with settings and hooks of their own.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from conftest import Repo
from windows import Window

# Made up. Nothing that a settings file holds may be printed, so none of these may ever show up.
KEY = "sk-made-up-0451"
OURS = 'python3 "$CLAUDE_PROJECT_DIR/.home-keeper/home_keeper.py" hook'
PICK_UP = ("SessionStart", "UserPromptSubmit", "Stop")


def name_hooks(*events: str, command: str = OURS, **more: object) -> dict[str, list[object]]:
    return {event: [{**more, "hooks": [{"type": "command", "command": command}]}] for event in events}


class Person:
    """
    Somebody who works in this project, with settings of their own.
    """

    def __init__(self, repo: Repo, tool: str) -> None:
        self.repo, self.tool = repo, tool
        self.home = repo.path.parent / "home"
        self.own = self.home / f".{tool}"
        self.own.mkdir(parents=True)
        repo.set_home(self.home)
        self.window = Window(repo, tool)
        self.window.session = "s1"

    def add(self, file: Path, hooks: object, **more: object) -> None:
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps({"env": {"TOKEN": KEY}, "hooks": hooks, **more}), encoding="utf-8")

    def look(self) -> subprocess.CompletedProcess[str]:
        done = self.window.handoff("hooks")
        assert KEY not in done.stdout + done.stderr
        assert done.stderr == ""
        return done
