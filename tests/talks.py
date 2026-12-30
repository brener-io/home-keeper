"""
A session with the record that its tool keeps of it, which says how full the session is.

The records here have the layout that Claude Code 2.1.354 and Codex 0.180.0 write, with only the lines that count.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from conftest import Repo
from windows import Told, Window

# What the person can have set on this computer. A test must not depend on it.
SET_BY_THE_PERSON = (
    "CLAUDE_CODE_AUTO_COMPACT_WINDOW",
    "CLAUDE_AUTOCOMPACT_PCT_OVERRIDE",
    "CLAUDE_CODE_DISABLE_1M_CONTEXT",
    "CLAUDE_PROJECT_DIR",
    "DISABLE_AUTO_COMPACT",
    "DISABLE_COMPACT",
)
SKILL = "home-handoff/SKILL.md"
A_MINUTE_AGO = -1 / 60  # in hours. A handoff knows only the second in which it was saved
# What a hook hears when the person types the skill. Both tools give the line as it was typed, but in VS Code, Claude
# Code puts the file that is open there before it.
COMMANDS = (
    "/home-handoff the shed",
    "/home-keeper:home-handoff",
    "$home-handoff",
    "<ide_opened_file>The user opened the file /shed/plan.md in the IDE.</ide_opened_file>\n/home-handoff",
)
MENTIONS = (
    "Fix the typo in skills/home-handoff/SKILL.md, line 3",
    "Why does it tell me to type /home-handoff?",
    "/home-handoff-notes",
)


def set_nothing(repo: Repo, folder: Path) -> None:
    """
    A person who has set nothing in their tools, in a project that has the skill for a handoff.
    """
    for name in SET_BY_THE_PERSON:
        repo.env.pop(name, None)
    repo.set_home(folder / "home")
    repo.env.update(CLAUDE_CONFIG_DIR=str(folder / "claude"), CODEX_HOME=str(folder / "codex"))
    repo.write(f".agents/skills/{SKILL}", "Make it safe to clear.\n")


def write_time(hours: float = 0) -> str:
    """
    As both tools write it, so many hours from now.
    """
    when = datetime.now(timezone.utc) + timedelta(hours=hours)
    return when.isoformat(timespec="milliseconds").replace("+00:00", "Z")


class Talk:
    """
    A session of Claude Code, with the record that it keeps.
    """

    tool = "claude"
    version = "2.1.354"

    def __init__(self, repo: Repo, name: str = "record") -> None:
        self.record = repo.path.parent / f"{name}.jsonl"
        self.record.touch()
        self.window = Window(repo, self.tool)
        self.window.session = "s1"

    def add(self, entry: object) -> None:
        with self.record.open("a", encoding="utf-8") as file:
            file.write(json.dumps(entry, separators=(",", ":")) + "\n")

    def answer(self, tokens: int, model: str = "claude-haiku-5-5", **more: object) -> None:
        """
        The agent answers, and the session then holds so many tokens.
        """
        usage = {
            "input_tokens": 2,
            "cache_creation_input_tokens": 998,
            "cache_read_input_tokens": tokens - 1000,
            "output_tokens": 300,
        }
        message = {"model": model, "usage": usage}
        self.add({"type": "assistant", "isSidechain": False, "message": message, "version": self.version, **more})

    def work(self) -> None:
        """
        The agent takes a step, such as a command.
        """
        content = [{"type": "tool_use", "id": "toolu_1", "name": "Bash", "input": {"command": "make"}}]
        self.add(
            {"type": "assistant", "isSidechain": False, "message": {"content": content}, "timestamp": write_time()}
        )

    def make_older(self) -> None:
        """
        What this session saved was a minute ago, because a handoff knows only the second.
        """
        file = self.window.repo.path / ".home-keeper/work/handoffs/s1.json"
        kept = json.loads(file.read_text(encoding="utf-8"))
        file.write_text(json.dumps({**kept, "saved": kept["saved"] - 60}), encoding="utf-8")

    def shorten(self, hours: float = A_MINUTE_AGO) -> None:
        """
        So many hours from now, or before now when it is less than 0.
        """
        self.add({"type": "system", "subtype": "compact_boundary", "timestamp": write_time(hours)})

    def hear_of_shortening(self, hours: float = 0) -> Told:
        """
        What the session gets to hear when it is shortened. Claude Code writes it down only after that.
        """
        told = self.window.tell("SessionStart", source="compact", transcript_path=str(self.record))
        self.shorten(hours)
        return told

    def say(self, message: str = "go on", **more: str) -> Told:
        return self.window.tell("UserPromptSubmit", prompt=message, transcript_path=str(self.record), **more)


class CodexTalk(Talk):
    """
    A session of Codex, with the record that it keeps. It shows 95% of the window, so 258,400 stands for 272,000, and
    90% of that is 244,800.
    """

    tool = "codex"
    window_size = 258_400

    def count(self, tokens: int, new: int) -> None:
        last = {"input_tokens": new, "cached_input_tokens": 0, "output_tokens": 5, "total_tokens": tokens}
        total = {"input_tokens": 9_000_000, "cached_input_tokens": 0, "output_tokens": 5, "total_tokens": 9_000_005}
        info = {"total_token_usage": total, "last_token_usage": last, "model_context_window": self.window_size}
        self.add({"type": "event_msg", "payload": {"type": "token_count", "info": info, "rate_limits": None}})

    def answer(self, tokens: int, model: str = "gpt-6-luna", **more: object) -> None:
        # Codex writes one without figures too, when it only has news about the limits of the plan.
        self.add({"type": "event_msg", "payload": {"type": "token_count", "info": None, "rate_limits": {}}})
        self.count(tokens, tokens - 5)

    def work(self) -> None:
        call = {"type": "function_call", "name": "exec_command", "arguments": "{}", "call_id": "call_1"}
        self.add({"timestamp": write_time(), "type": "response_item", "payload": call})

    def shorten(self, hours: float = A_MINUTE_AGO) -> None:
        payload = {"message": "", "replacement_history": []}
        self.add({"type": "compacted", "timestamp": write_time(hours), "payload": payload})
        self.count(200_000, 0)  # its own guess of what is left, before the next answer

    def hear_of_shortening(self, hours: float = 0) -> Told:
        """
        Codex writes it down first.
        """
        self.shorten(hours)
        return self.window.tell("SessionStart", source="compact", transcript_path=str(self.record))

    def say(self, message: str = "go on", **more: str) -> Told:
        return super().say(message, turn_id="t1", **more)
