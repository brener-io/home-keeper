"""
The person's yes to another model, and which company would read the text.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any, NamedTuple

from keeper.agent import is_run_by_an_agent, is_typed_by_an_agent
from keeper.errors import SetupError
from keeper.event import find_switched_on
from keeper.files import DAY, find_shared_folder, write_whole
from keeper.git import git, read_setting
from keeper.model_use.ask import NoAnswer, ask_claude_who_reads
from keeper.person import explain_terminal, explain_typing, refuse_an_agent
from keeper.records import pick
from keeper.settings import Choice, is_in_use
from keeper.wording import AROUND_A_YES

YES_TO_A_MODEL = "home-keeper.model"  # in Git's settings of this project, on this computer only
MODEL_YES = re.compile(  # the person's whole message
    rf"[{AROUND_A_YES}]*(?:(?:yes|okay|ok|please),? )?use model (\d+)[{AROUND_A_YES}]*", re.IGNORECASE
)


class Host(NamedTuple):
    company: str
    address: str  # its own, as a pattern


# Each way to run Claude, by the name that `claude auth status` gives it. From the manual of Claude Code:
# code.claude.com/docs/en/third-party-integrations
HOSTS = {
    "firstParty": Host("Anthropic", r"api\.anthropic\.com"),
    "bedrock": Host("Amazon", r"bedrock-runtime\.[\w-]+\.amazonaws\.com"),
    "mantle": Host("Amazon", r"bedrock-mantle\.[\w-]+\.api\.aws"),
    "vertex": Host("Google", r"([\w-]+-)?aiplatform\.googleapis\.com"),
    "foundry": Host("Microsoft", r"[\w-]+\.services\.ai\.azure\.com"),
    "anthropicAws": Host("Anthropic, through Amazon", r"aws-external-anthropic\.[\w-]+\.api\.aws"),
    "anthropicGoogleCloud": Host("Anthropic, through Google", r"([\w-]+-)?aiplatform\.googleapis\.com"),
}
ADDRESS = re.compile(r"\bbase URL: *(\S+)", re.IGNORECASE)
CODEX_FOR_EVERYBODY = Path("/etc/codex")  # settings for the whole computer. The sweep leaves the person's own out


class Reader(NamedTuple):
    """
    Who gets the text. The company is empty when this computer can't tell, and the address then tells one from another.
    """

    company: str
    address: str = ""


class NoYes(NoAnswer):
    """
    Nothing was sent, because the person hasn't said yes to this model at this company.
    """

    def __init__(self, reason: str, is_news: bool) -> None:
        super().__init__(reason)
        self.is_news = is_news  # or the person was told in the last day


def find_reader(tool: str) -> Reader:
    """
    Ask Claude Code itself, because its provider can come from many settings. Codex gets the text to OpenAI, unless
    settings for the whole computer give it another address.
    """
    if tool == "codex":
        if not shutil.which(tool):
            raise NoAnswer(f"{tool} isn't installed here")
        files = CODEX_FOR_EVERYBODY.glob("*.toml")
        moved = any("base_url" in file.read_text(encoding="utf-8", errors="replace") for file in files)
        return Reader("" if moved else "OpenAI")
    said, shown = ask_claude_who_reads()
    try:
        status = json.loads(said[said.index("{") :])
        host = HOSTS.get(pick(status, str, "apiProvider"))
        signed_in = pick(status, bool, "loggedIn")
    except ValueError:  # a Claude Code that doesn't know this command
        return Reader("")
    if not signed_in:
        raise NoAnswer("Claude Code isn't signed in here")
    address = " ".join(ADDRESS.findall(shown))
    is_own = host and re.fullmatch(rf"https://{host.address}(/\S*)?", address)
    return Reader(host.company) if host and (is_own or not address) else Reader("", address)


def name_yes(choice: Choice, reader: Reader) -> str:
    """
    What the person says yes to. Another model, or another company, needs a new yes.
    """
    unknown = f"an unknown company {hashlib.sha256(reader.address.encode()).hexdigest()[:12]}"
    return f"{choice}, read by {reader.company or unknown}"


def check_yes(root: Path, choice: Choice) -> None:
    """
    Raises NoYes, with who would see the text and what the person has to type.
    """
    reader = find_reader(choice.tool)
    wanted = name_yes(choice, reader)
    if wanted in read_setting(root, "--local", "--get-all", YES_TO_A_MODEL).splitlines():
        return
    asked = read_asked(root)
    is_news = asked.get(wanted, 0) < time.time() - DAY
    asked[wanted] = int(time.time()) if is_news else asked[wanted]
    write_whole(find_shared_folder(root) / "models.json", asked)
    number = list(asked).index(wanted) + 1
    raise NoYes(
        f"{choice} hasn't had a yes from the person on this computer, so nothing was sent. {describe_reader(reader)}"
        " After a yes that goes for the made-up examples of a trial, and for the new text here once the settings name"
        f' this model. To say yes, the person types "use model {number}" as their whole message. If home-keeper'
        f" doesn't answer that, {explain_terminal(f'use-model {number}')}",
        is_news,
    )


def describe_reader(reader: Reader) -> str:
    if reader.company:
        return f"The company that would see the text: {reader.company}."
    return (
        "Which company would see the text can't be known here: the tool sends it to an address that somebody set, or"
        " its version doesn't say where. Whoever set it up can tell."
    )


def read_asked(root: Path) -> dict[str, int]:
    """
    What the person was asked about, and when they were last told. The place in this list is the number that they type.
    """
    try:
        kept = json.loads((find_shared_folder(root) / "models.json").read_text(encoding="utf-8"))
        return {str(wanted): int(when) for wanted, when in pick(kept, dict).items()}
    except (OSError, ValueError, TypeError):
        return {}


def take_model(event: dict[str, Any], environment: Mapping[str, str]) -> str:
    """
    Remember the yes when the person's message says so. Returns what to tell them.
    """
    said = MODEL_YES.fullmatch(str(event.get("prompt")))
    if not said:
        return ""
    try:
        project = find_switched_on(event, is_in_use)
        if not project or not read_asked(project.root):
            return ""  # a message like any other
        number = int(said[1])
        if is_typed_by_an_agent(environment):
            raise refuse_an_agent(explain_terminal(f"use-model {number}"))
        return f"home-keeper: done, as the person said: {keep_model(project.root, number)}"
    except (SetupError, OSError) as problem:
        return f"home-keeper: no other model was allowed: {problem}"


def use_model_in_terminal(root: Path, number: int, environment: Mapping[str, str]) -> int:
    if is_run_by_an_agent(environment):
        raise refuse_an_agent(explain_typing(f"use model {number}", f"use-model {number}"))
    print(keep_model(root, number))
    return 0


def keep_model(root: Path, number: int) -> str:
    asked = list(read_asked(root))
    if not 0 < number <= len(asked):
        raise SetupError(f"nobody asked about model {number} here.")
    wanted = asked[number - 1]
    if wanted not in read_setting(root, "--local", "--get-all", YES_TO_A_MODEL).splitlines():
        git(root, "config", "--local", "--add", YES_TO_A_MODEL, wanted)
    return (
        f"from now on this model may be used in this project, on this computer: {wanted}. That is for made-up examples,"
        " and for what the sweep reads here once the settings name it. To take that back: git config --local"
        f" --unset-all {YES_TO_A_MODEL}"
    )
