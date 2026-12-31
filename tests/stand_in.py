"""
Programs that take the place of `claude` and `codex` in the tests, so that no real model is asked.

What they print was copied from real runs of Claude Code 2.1.354 and codex-cli 0.179.0 and 0.180.0, and shortened.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from programs import LIMIT, add_command, is_running, remove_command, wait_until

PROGRAM = """
import json, os, subprocess, sys, time
from pathlib import Path

for text in (sys.stdin, sys.stdout, sys.stderr):  # the real ones always use it, also on Windows
    text.reconfigure(encoding="utf-8")
tool = Path(sys.argv[0]).stem
asked = sys.stdin.read()
settings = json.loads((Path(sys.argv[0]).parent / "stand-in.json").read_text(encoding="utf-8"))
if sys.argv[1:3] == ["auth", "status"]:  # no model is asked, so this isn't a call
    if "--json" in sys.argv:
        print(json.dumps({"loggedIn": settings["does"] != "signed out", "apiProvider": settings["provider"]}))
    elif settings["address"]:
        print("Anthropic base URL: " + settings["address"])
    sys.exit(0)
with (Path(sys.argv[0]).parent / "calls.jsonl").open("a", encoding="utf-8") as calls:
    calls.write(json.dumps({"tool": tool, "args": sys.argv[1:], "folder": os.listdir("."), "asked": asked}) + "\\n")
if settings["hook"]:  # as a model with its hooks on would
    subprocess.run(settings["hook"]["command"], input=settings["hook"]["stdin"], encoding="utf-8")
if settings["does"] == "sleep":  # as the real ones do, leave the work to a second program
    worker = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    (Path(sys.argv[0]).parent / "worker").write_text(str(worker.pid), encoding="utf-8")
    worker.wait()
time.sleep(settings["after"])
limit = time.monotonic() + settings["longest"]
while settings["until"] and not os.path.exists(settings["until"]) and time.monotonic() < limit:
    time.sleep(0.02)
if settings["does"] == "signed out":
    if tool == "claude":
        print(json.dumps({"is_error": True, "result": "Not logged in · Please run /login", "usage": {}}))
    else:
        print("Error: Not logged in. Run `codex login` or set CODEX_API_KEY.", file=sys.stderr)
    sys.exit(1)
if settings["does"] == "fail":
    if tool == "claude":
        print(json.dumps({"is_error": True, "result": "There's an issue with the selected model.", "usage": {}}))
    else:
        print(json.dumps({"type": "turn.failed", "error": {"message": "The model is not supported."}}))
    sys.exit(1)
found = [finding for words, finding in settings["findings"] if words in asked]
said = settings["says"] or json.dumps({"findings": found})
if tool == "claude":
    usage = {"input_tokens": 2, "cache_creation_input_tokens": 1151}
    usage.update({"cache_read_input_tokens": 30, "output_tokens": 8})
    print(json.dumps({"is_error": False, "subtype": "success", "result": said, "usage": usage}))
else:
    print(json.dumps({"type": "thread.started", "thread_id": "1"}))
    print(json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": said}}))
    usage = {"input_tokens": 14666, "cached_input_tokens": 13440, "output_tokens": 9}
    print(json.dumps({"type": "turn.completed", "usage": usage}))
"""


def find(file: str, kind: str = "not-needed", words: str = "x", why: str = "Because.") -> tuple[str, dict[str, str]]:
    """
    The model reports this each time it reads the file.
    """
    return f'path="{file}"', {"file": file, "kind": kind, "words": words, "why": why}


class StandIn:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        folder.mkdir()
        for tool in ("claude", "codex"):
            add_command(folder, tool, PROGRAM)
        self.behave()

    def put_first(self, env: dict[str, str]) -> None:
        env["PATH"] = f"{self.folder}{os.pathsep}{env['PATH']}"

    def remove(self, tool: str) -> None:
        remove_command(self.folder, tool)

    def behave(
        self,
        *findings: tuple[str, dict[str, str]],
        does: str = "answer",
        says: str = "",
        hook: object = None,
        after: float = 0,
        until: Path | None = None,
        provider: str = "firstParty",
        address: str = "",
    ) -> None:
        """
        Each finding comes with words, and is only reported when what the model is given holds them. An answer comes
        after so many seconds, or once the test has made the file in `until`. The provider and the address are what
        Claude Code says about where it sends the text.
        """
        settings = {"findings": findings, "does": does, "says": says, "hook": hook, "after": after}
        settings.update(until=str(until or ""), longest=LIMIT)
        settings.update(provider=provider, address=address)
        (self.folder / "stand-in.json").write_text(json.dumps(settings), encoding="utf-8")

    def worker_is_running(self) -> bool:
        return is_running((self.folder / "worker").read_text(encoding="utf-8"))

    def calls(self) -> list[dict[str, Any]]:
        path = self.folder / "calls.jsonl"
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def wait_for_calls(models: StandIn, number: int) -> None:
    wait_until(lambda: len(models.calls()) >= number, "the model was never asked")
