"""
The tokens that home-keeper used: counting them and showing them.
"""

from __future__ import annotations

import argparse
import json
import re
import time
from collections.abc import Mapping
from contextlib import suppress
from datetime import datetime
from pathlib import Path
from typing import Any, NamedTuple

from keeper.agent import TOOLS, find_settings_folders, read_claude_settings
from keeper.files import DAY, open_work_folder
from keeper.git import find_main_folder, find_places, find_worktrees
from keeper.model_use.ask import Tokens, read_claude_use, read_codex_use
from keeper.records import pick, read_time
from keeper.settings import WORK, load_config_or_defaults
from keeper.window import Reply, find_shortening_point, read_claude_reply, read_codex_reply
from keeper.wording import count_as

RUNS = f"{WORK}/runs.jsonl"
DAYS_OF_COST = 7
IN_A_TALK = re.compile('"(?:assistant|token_usage_record|token_count)"|home-keeper: ')  # the lines that count
SHOWS_USE = {"codex": "/status", "claude": "/usage"}  # in the person's own conversation
SOON = 600  # seconds until the agent gets what home-keeper said


class Run(NamedTuple):
    when: float
    step: str
    tool: str
    tokens: Tokens | None
    session: str
    caused: str
    since: float  # 0 when it wasn't given


def record_run(root: Path, step: str, tool: str, **more: object) -> None:
    """
    One line for each time that a step of home-check used tokens. `cost` adds up the lines of every step, also of one
    that it doesn't know. What was used is one of these, and only the first is exact:
      tokens              what a program said that the script started itself, outside the conversation
      session, caused     the agent got a text from home-keeper just after this line. With "answer", the one that read
                          it counts, and with "turn" all of them until the agent was done, as when it was woken
      session, since      the agent did the step itself. All that it and its own agents used from that time counts
    """
    run = {"when": datetime.now().astimezone().isoformat(timespec="milliseconds"), "step": step, "tool": tool, **more}
    line = json.dumps(run) + "\n"
    for place in find_places(root):
        with suppress(OSError):  # a commit or a message never stops because of this
            open_work_folder(place)
            with (place / RUNS).open("a", encoding="utf-8") as runs:
                runs.write(line)  # all at once, so that two sessions don't mix theirs
            return


def record_held(root: Path, what: str, tool: str, session: str) -> None:
    """
    The agent has to read why, and that takes one more answer. Without an agent it costs nothing.
    """
    if session:
        record_run(root, f"held {what}", tool, session=session, caused="answer")


def read_run(run: Mapping[str, Any]) -> Run:
    given, since, tool = run.get("tokens"), run.get("since"), pick(run, str, "tool")
    if tool not in TOOLS:
        raise ValueError(f"{tool} isn't known here")
    return Run(
        read_time(pick(run, str, "when")),
        pick(run, str, "step"),
        tool,
        Tokens(*(pick(given, int, part) for part in Tokens._fields)) if given else None,
        str(run.get("session") or ""),
        str(run.get("caused") or ""),
        read_time(pick(run, str, "since")) if since else 0,
    )


def read_runs(root: Path) -> tuple[list[Run], int]:
    """
    And how many lines can't be read.
    """
    runs, broken = [], 0
    for place in dict.fromkeys([find_main_folder(root), *find_worktrees(root)]):
        file = place / RUNS
        lines = file.read_text(encoding="utf-8", errors="replace").splitlines() if file.is_file() else []
        for line in filter(str.strip, lines):
            try:
                run = pick(json.loads(line), dict)
                if "waited" not in run or run.keys() & {"tokens", "session"}:  # else it only waited, and used nothing
                    runs.append(read_run(run))
            except ValueError:  # half a line, or one that something else wrote
                broken += 1
    return runs, broken


def add_up(used: list[Tokens]) -> Tokens:
    return Tokens(sum(one.new for one in used), sum(one.cached for one in used), sum(one.out for one in used))


class Answer(NamedTuple):
    when: float
    tokens: Tokens
    ends: bool = False  # the agent is done, and waits for the person. Only from Claude Code


class Talk(NamedTuple):
    """
    What one record of Claude Code or Codex holds: a conversation, or an agent that works for one.
    """

    sessions: set[str]  # its own number, and the one of the conversation that it works for
    told: list[float]  # when home-keeper said something in it
    answers: dict[str, Answer]  # by the number that the tool gave each
    full: list[tuple[float, Reply]]  # how full the conversation was, and when. Only the last one


def read_talks(root: Path, tool: str, start: float, environment: Mapping[str, str]) -> list[Talk]:
    """
    Every conversation in this project that went on after this time.
    """
    places = list(dict.fromkeys([find_main_folder(root), *find_worktrees(root)]))
    claude, codex = find_settings_folders(environment)
    if tool == "codex":
        files = set(codex.glob("sessions/*/*/*/rollout-*.jsonl"))
    else:  # it names a folder after the place, and cuts off a long name
        names = [re.sub(r"[^A-Za-z0-9]", "-", str(place))[:200] for place in places]
        files = {file for name in names for file in claude.glob(f"projects/{name}*/**/*.jsonl")}
    talks = []
    for file in sorted(files):
        with suppress(OSError):  # it was deleted just now, or is closed
            if file.stat().st_mtime >= start:
                talks.append(read_talk(file, tool == "codex", places))
    return [talk for talk in talks if talk]


def read_talk(file: Path, in_codex: bool, places: list[Path]) -> Talk | None:
    """
    Nothing when it is about another project. The layout is the tool's own and can change, so what has another shape is
    skipped.
    """
    talk = None
    with file.open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            if not talk and '"cwd"' in line:
                with suppress(ValueError):
                    about = pick(json.loads(line), dict, *(["payload"] if in_codex else []))
                    folder = Path(pick(about, str, "cwd")).resolve()
                    if not any(place in (folder, *folder.parents) for place in places):
                        return None
                    talk = Talk({str(about.get(name)) for name in ("id", "session_id", "sessionId")}, [], {}, [])
            if talk and IN_A_TALK.search(line):  # a record can be very long, and most of it is something else
                with suppress(ValueError):
                    entry = json.loads(line)
                    kind, when = pick(entry, str, "type"), read_time(pick(entry, str, "timestamp"))
                    if kind in ("assistant", "token_usage_record"):
                        number, answer = (read_codex_answer if in_codex else read_claude_answer)(entry, when)
                        # Claude Code writes one answer over several lines. A command can have ended in between.
                        first = talk.answers.get(number, answer)
                        talk.answers[number] = answer._replace(when=first.when)
                    if kind == "event_msg" or (kind == "assistant" and not entry.get("isSidechain")):
                        reply = (read_codex_reply if in_codex else read_claude_reply)(entry)
                        talk.full[:] = [(when, reply)] if reply else talk.full
                    elif "home-keeper: " in line and kind != "assistant":
                        talk.told.append(when)
    return talk


def read_claude_answer(entry: dict[str, Any], when: float) -> tuple[str, Answer]:
    message = pick(entry, dict, "message")
    ends = message.get("stop_reason") not in (None, "tool_use")
    return pick(message, str, "id"), Answer(when, read_claude_use(pick(message, dict, "usage")), ends)


def read_codex_answer(entry: dict[str, Any], when: float) -> tuple[str, Answer]:
    use = pick(entry, dict, "payload", "usage")
    return pick(entry, str, "payload", "response_id"), Answer(when, read_codex_use(use))


def find_answers(run: Run, talks: list[Talk]) -> dict[str, Answer]:
    """
    What the agent itself used for a step. Empty when it can't be found.
    """
    own = [talk for talk in talks if run.session in talk.sessions]
    if run.since:
        there = {number: one for talk in own for number, one in talk.answers.items()}
        return {number: one for number, one in there.items() if run.since <= one.when <= run.when}
    told = [(when, at) for at, talk in enumerate(own) for when in talk.told if 0 <= when - run.when < SOON]
    if not told or not run.caused:
        return {}
    when, at = min(told)
    found = {}
    for number, one in own[at].answers.items():
        if one.when > when:
            found[number] = one
            if run.caused == "answer" or one.ends:
                break
    return found


def explain_missing_records(root: Path, tool: str, start: float, environment: Mapping[str, str]) -> str:
    """
    Why nobody can say what was used since then, or nothing when the records go back that far.
    """
    if tool == "codex":
        return ""
    try:
        settings = read_claude_settings(root, environment)
        kept = next((pick(one, int, "cleanupPeriodDays") for one in settings if "cleanupPeriodDays" in one), 30)
    except (OSError, ValueError):
        return "Claude Code's settings can't be read, and they say how long it keeps its records"
    return f"Claude Code deletes its records after {count_as(kept, 'day')}" if start < time.time() - kept * DAY else ""


def find_size(root: Path, tool: str, talks: list[Talk], environment: Mapping[str, str]) -> int:
    """
    How many tokens the latest conversation here can hold before it gets shortened, or 0 when nobody can say.
    """
    config = load_config_or_defaults(root)
    last = max((full for talk in talks for full in talk.full), key=lambda full: full[0], default=None)
    given = config["handoff"]["shortened_at"]
    return given or (find_shortening_point(root, last[1], tool == "codex", environment) if last else 0)


def show_percent(part: int, whole: int) -> str:
    share = 100 * part / whole
    return "0%" if not part else "under 0.1%" if share < 0.1 else f"{share:.1f}%" if share < 10 else f"{share:.0f}%"


def show_share(part: int, whole: int) -> str:
    return f"{part:,} ({show_percent(part, whole)})" if part and whole else f"{part:,}"


def read_days(given: str) -> int:
    if not given.isdecimal() or not 0 < int(given) < 10_000:
        raise argparse.ArgumentTypeError(f"{given} isn't a number of days")
    return int(given)


def show_cost(root: Path, days: int, environment: Mapping[str, str]) -> int:
    known, broken = read_runs(root)
    # What was used before the first run would make the share look small.
    start = max(time.time() - days * DAY, min((run.since or run.when for run in known), default=0))
    runs = [run for run in known if run.when >= start]
    if not runs:
        print(f"home-keeper: it used nothing yet that it knows of, in the last {count_as(days, 'day')}.")
        show_broken(broken)
        return 0
    since = time.strftime("%Y-%m-%d %H:%M", time.localtime(start))
    print(f"home-keeper: the tokens that it used in this project since {since}")
    print("New was read for the first time. Cached was read again, which costs less. Written is what the model wrote.")
    for tool in dict.fromkeys(run.tool for run in runs):
        show_cost_in(tool, [run for run in runs if run.tool == tool], root, start, environment)
    show_broken(broken)
    return 0


def show_broken(lines: int) -> None:
    if lines:
        print(f"\n{lines} line{'s' * (lines > 1)} of {RUNS} can't be read, so what they say isn't in these numbers.")


def show_cost_in(tool: str, runs: list[Run], root: Path, start: float, environment: Mapping[str, str]) -> None:
    missing = explain_missing_records(root, tool, start, environment)
    talks = [] if missing else read_talks(root, tool, start, environment)
    # By its number, because a conversation that was split off from another one has the same answers again.
    answers = {number: one for talk in talks for number, one in talk.answers.items() if one.when >= start}
    exact = [run.tokens for run in runs if run.tokens]
    everything = add_up([*exact, *(one.tokens for one in answers.values())]) if answers else Tokens(0, 0, 0)
    size = find_size(root, tool, talks, environment)
    found = [find_answers(run, talks) for run in runs]

    print(f"\n{TOOLS[tool]}\n")
    print("| What ran | Times | New | Cached | Written |" + " Next to a full conversation |" * bool(size))
    print("| --- | --- | --- | --- | --- |" + " --- |" * bool(size))
    for name in [*sorted({run.step for run in runs}), "total"]:
        those = [(run, more) for run, more in zip(runs, found) if name in (run.step, "total")]
        more = {number: one.tokens for _, some in those for number, one in some.items()}
        used = add_up([*(run.tokens for run, _ in those if run.tokens), *more.values()])
        about = " (about)" if any(run.session for run, _ in those) else ""
        cells = [f"{name.capitalize()}{about}", str(len(those)), *map(show_share, used, everything)]
        print("|", " | ".join([*cells, show_percent(sum(used), size)] if size else cells), "|")
    if answers:
        cells = ["Everything used here (about)", "", *(f"{part:,}" for part in everything)]
        print("|", " | ".join([*cells, ""] if size else cells), "|")

    print()
    if answers or any(run.session for run in runs):
        print(f'- "(about)" is an estimate, from the record that {TOOLS[tool]} keeps of each conversation.')
    if not answers:
        why = missing or f"{TOOLS[tool]} has no record of a conversation here that can be read"
        print(f"- No share of everything used: {why}.")
    if size:
        print(f"- A full conversation here holds about {size:,} tokens before it gets shortened.")
    else:
        print("- Nobody can say how much a conversation holds here, so the size isn't compared with one.")
    unknown = sum(not run.tokens and not some for run, some in zip(runs, found))
    if unknown:
        print(f"- Not in these numbers: {unknown} time{'s' * (unknown > 1)}, because nobody wrote down what was used.")
    print(
        f"- The skills that you type aren't in here. Type {SHOWS_USE[tool]}, where {TOOLS[tool]} shows what was used."
    )
