"""
A talk in a project with the sweep on, as the hooks of Claude Code or Codex tell it.
"""

from __future__ import annotations

from typing import Any

from conftest import Repo
from stand_in import StandIn


class Session:
    """
    A person and an agent talking in a repo, as the hooks of Claude Code or Codex tell it.
    """

    def __init__(self, repo: Repo, models: StandIn, tool: str = "claude", name: str = "s1") -> None:
        self.repo = repo
        self.models = models
        self.tool = tool
        self.name = name

    def tell(self, event: str, **more: object) -> dict[str, Any]:
        turn = "prompt_id" if self.tool == "claude" else "turn_id"
        return self.repo.tell(event, **{"session_id": self.name, turn: "t1", **more})

    def ask(self) -> str:
        """
        The person sends a message. What the agent gets with it.
        """
        self.answer = self.tell("UserPromptSubmit", prompt="Go on")
        if not self.answer:
            return ""
        assert self.answer["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit"
        return self.answer["hookSpecificOutput"]["additionalContext"]

    def finish(self, **more: object) -> None:
        """
        The agent has replied, and what runs after that has run.
        """
        assert self.tell("Stop", stop_hook_active=False, **more) == {}

    def write(self, path: str, text: str) -> None:
        """
        The agent writes a file with its own tool.
        """
        file = self.repo.path / path
        before = file.read_text(encoding="utf-8") if file.exists() else None
        self.repo.write(path, text)
        if self.tool == "claude":
            given = {"file_path": str(file), "content": text}
            answer = {"type": "create" if before is None else "update", "filePath": str(file), "originalFile": before}
            self.tell("PostToolUse", tool_name="Write", tool_input=given, tool_response=answer)
        else:
            added = "".join(f"+{line}\n" for line in text.splitlines())
            self.patch(f"*** Add File: {path}\n{added}")

    def edit(self, path: str, old: str, new: str) -> None:
        """
        The agent changes one line of a file with its own tool.
        """
        file = self.repo.path / path
        before = file.read_text(encoding="utf-8")
        self.repo.write(path, before.replace(old, new))
        if self.tool == "claude":
            given = {"file_path": str(file), "old_string": old, "new_string": new}
            answer = {"filePath": str(file), "oldString": old, "newString": new, "originalFile": before}
            self.tell("PostToolUse", tool_name="Edit", tool_input=given, tool_response=answer)
        else:
            line = next(line for line in before.splitlines() if old in line)
            self.patch(f"*** Update File: {path}\n@@\n-{line}\n+{line.replace(old, new)}\n")

    def patch(self, changes: str) -> None:
        command = f"*** Begin Patch\n{changes}*** End Patch"
        self.tell("PostToolUse", tool_name="apply_patch", tool_input={"command": command}, tool_response="Exit code: 0")

    def read(self) -> list[str]:
        """
        What the model was given, each time it was asked.
        """
        return [call["asked"] for call in self.models.calls()]


def switch_on(repo: Repo, **numbers: int) -> None:
    repo.configure(mode="warn", sweep={"after_reply": True, **numbers})
