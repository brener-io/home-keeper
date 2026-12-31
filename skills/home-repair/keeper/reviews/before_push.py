"""
Having code reviewed once before it goes out, by the agent that wrote it.
"""

from __future__ import annotations

import json
import re
import sys
import time
from collections import Counter
from collections.abc import Iterable, Mapping
from contextlib import suppress
from datetime import datetime
from pathlib import Path
from typing import Any

from keeper.agent import (
    SKILLS_IN_A_PROJECT,
    find_own_tool,
    find_settings_folders,
    find_skill,
    is_run_by_an_agent,
    name_session,
)
from keeper.errors import SetupError
from keeper.event import Verdict, find_project, is_powershell, name_tool
from keeper.files import DAY, write_whole
from keeper.git import find_commit
from keeper.model_use.cost import record_held, record_run
from keeper.records import pick, read_time
from keeper.reviews.known import (
    ASKED,
    DONE,
    LEFT,
    SAID,
    SEEN,
    SETTLED,
    STARTED,
    TOLD,
    Review,
    drop,
    keep_review,
    read_reviews,
)
from keeper.reviews.pushes import RUNS_GIT, Push, find_pushes, read_pushed
from keeper.reviews.unreviewed import (
    Changed,
    Unreviewed,
    count_lines,
    find_unreviewed,
    name_commits,
    read_uncommitted,
    say_only_said,
)
from keeper.settings import OWN_COMMAND, WORK, is_review_on, load_config, load_config_or_defaults
from keeper.shell import Shell
from keeper.wording import shorten_line

CODEX_TURN = re.compile(r'"type":\s*"(task_started|task_complete|turn_aborted)"')
REVIEW = f"{OWN_COMMAND} review"
# The names that such a skill goes by, best first.
REVIEW_SKILLS = (
    *("code-review", "review", "requesting-code-review", "review-code", "code-reviewer", "reviewing-code"),
    *("pr-review", "review-pr", "review-changes"),
)
WANTED = "The person switched this on: finished code is reviewed once before it goes out. Do that now:"
REVIEW_WITH = (
    "Have fresh agents review the change, so ones that know nothing of this conversation. Read {skill} and follow it."
    " Its fixed point is {base}, and the change is {what}."
)
FIX = (
    "Fix what clearly breaks a rule that this project wrote down, and what is plainly broken. Test it and commit it."
    " Leave matters of opinion as they are: they are for the person."
)
ASK_FOR_BETTER = (
    'Have one fresh agent look at {what} as it is now. {question}. "It\'s fine as it is" is a good answer.'
    " Make what is small and safe, and commit it. Keep what is bigger for the person, with what you recommend."
)
FINISH = (
    f"Run `{REVIEW} done`. Then do what you were about to do, and tell the person in a few lines what was found, what"
    " you changed, and what is theirs to decide."
)
ONLY_FIXES = (
    "home-keeper: this wasn't run. A skill reviewed this code in this conversation, and {lines} of code came after"
    f" it. If they are only what that review asked for, run `{REVIEW} done` and push again. If there is more, run"
    f" `{REVIEW}` and do what it says."
)
ONLY_BEGAN = (
    "home-keeper: this wasn't run. A review of this code began in this conversation, and nothing shows that it was"
    f" finished: {{lines}} of code. If it was, run `{REVIEW} done` and push again. If it wasn't, run `{REVIEW}` and do"
    " what it says."
)
WAITS = (
    "home-keeper: {lines} of code wait for a review{oldest}. The person switched this on. First do what they asked for."
    f" Then run `{REVIEW}`, do what it says, and tell them in a few lines."
)
IF_IT_CANNOT = (
    "If the review can't run, just push again. It goes through, and then tell the person that nobody reviewed it."
)


# Who finished one


def finish_other_reviews(root: Path, environment: Mapping[str, str]) -> None:
    """
    A review that another skill started counts from the moment that an agent finished it.
    """
    reviews = read_reviews(root)
    for review in reviews:
        if review.what != STARTED or not has_finished(review.who, review.when, environment):
            continue
        with suppress(OSError):  # then it is asked about once more
            write_whole(review.file, [SEEN, *review[1:-1]])
            for one in reviews:  # it was asked for in between, and there is nothing left to do
                if one.what == ASKED and one.who == review.who and set(one.lines) <= set(review.lines):
                    one.file.unlink()


def has_finished(session: str, start: float, environment: Mapping[str, str]) -> bool:
    """
    If this conversation started agents of its own since then, and all of them are done. Every review here is done by
    such agents, and their end is the only part of a review that both tools write down. What they looked at isn't known.
    """
    if not session:
        return False
    claude, codex = find_settings_folders(environment)
    helpers = [is_claude_done(file, start) for file in claude.glob(f"projects/*/{session}/subagents/**/agent-*.jsonl")]
    for file in codex.glob("sessions/*/*/*/rollout-*.jsonl"):
        with suppress(OSError):  # it was deleted just now, or is closed
            if file.stat().st_mtime >= start:
                helpers.append(is_codex_done(file, session, start))
    known = [done for done in helpers if done is not None]
    return bool(known) and all(known)


def is_claude_done(file: Path, start: float) -> bool | None:
    """
    None when it was started before. An agent that hands its work back ends in the middle of a tool, so its last answer
    doesn't say it. An older Claude Code leaves out that it finished, and then its last answer has to do.
    """
    try:
        with file.open(encoding="utf-8", errors="replace") as lines:
            if read_time(pick(json.loads(next(lines, "")), str, "timestamp")) < start:
                return None
            answers = [line for line in lines if '"assistant"' in line]
        about = file.with_suffix(".meta.json")
        if about.is_file() and json.loads(about.read_text(encoding="utf-8")).get("finished"):
            return True
        return bool(answers) and pick(json.loads(answers[-1]), dict, "message").get("stop_reason") == "end_turn"
    except (OSError, ValueError):  # gone, half written, or in another shape
        return False


def is_codex_done(file: Path, session: str, start: float) -> bool | None:
    """
    None when it isn't an agent of this session, or was started before. It begins with a copy of the conversation, so
    only its last turn counts.
    """
    try:
        with file.open(encoding="utf-8", errors="replace") as lines:
            about = pick(json.loads(next(lines, "")), dict, "payload")
            is_own = session in (about.get("session_id"), about.get("parent_thread_id")) and about.get("id") != session
            if not is_own or read_time(pick(about, str, "timestamp")) < start:
                return None
            turns = CODEX_TURN.findall("".join(line for line in lines if '"event_msg"' in line))
        return bool(turns) and turns[-1] == "task_complete"
    except (OSError, ValueError):
        return None


# An agent is about to push


def look_before_push(event: dict[str, Any], environment: Mapping[str, str]) -> Verdict:
    command = event.get("tool_input", {}).get("command") or ""
    if not RUNS_GIT.search(command):
        return Verdict()
    try:
        project = find_project(event)
        if not project or not is_review_on(load_config(project)):
            return Verdict()
        shell = Shell(command, event.get("cwd") or ".", environment, is_powershell(event))
        shell.read()
        answers = [look_at_push(push, event, environment) for push in find_pushes(shell, environment)]
    except (SetupError, OSError, ValueError, RecursionError) as reason:
        why = shorten_line(str(reason))
        return Verdict(said=f"home-keeper: nobody looked if this has to be reviewed before a push: {why}.")
    return Verdict(
        next((answer.held for answer in answers if answer.held), ""),
        " ".join(dict.fromkeys(answer.said for answer in answers if answer.said)),
    )


def look_at_push(push: Push, event: dict[str, Any], environment: Mapping[str, str]) -> Verdict:
    root = push.root
    config = load_config_or_defaults(root)
    if not is_review_on(config):
        return Verdict()
    finish_other_reviews(root, environment)
    uncommitted = read_uncommitted(root) if push.commits else []
    now = find_unreviewed(root, config, push.tips, uncommitted)
    only_said = say_only_said(root, config, push.tips, now, uncommitted)
    if not now:
        return Verdict(said=only_said)
    session = name_session(event) if event.get("session_id") else ""
    tool = name_tool(event)
    tips = [] if push.commits else name_commits(root, push.tips)
    asked = [review for review in read_reviews(root) if review.what == ASKED and is_asked_of(review, session, now)]
    if asked:
        keep_review(root, LEFT, session, tips, now.lines)
        end_reviews(root, asked, tool, session)
        said = f"home-keeper: {count_lines(now.lines)} of code go out without a finished review."
        return Verdict(said=" ".join(filter(None, (said, only_said))))
    if not keep_review(root, ASKED, session, tips, now.lines):
        why = f"nothing can be kept in {WORK}"
        return Verdict(said=f"home-keeper: {count_lines(now.lines)} of code go out without a review, because {why}.")
    record_held(root, "push", tool, session)
    last = find_last(read_reviews(root), session)
    if last in (SEEN, STARTED):
        return Verdict((ONLY_FIXES if last == SEEN else ONLY_BEGAN).format(lines=count_lines(now.lines)))
    what = f"this wasn't run. It would push {count_lines(now.lines)} of code that nobody reviewed."
    return Verdict(f"home-keeper: {what} {explain_review(root, now, push.tips[0], environment)}")


def is_asked_of(review: Review, session: str, now: Unreviewed) -> bool:
    """
    If this session was told to review this code. Another session is told by itself, because the first one may have been
    closed before it got to it.
    """
    return review.who == session and not Counter(review.lines).keys().isdisjoint(now.lines)


def find_last(reviews: list[Review], session: str) -> str:
    """
    The last thing that happened to code in this session, apart from the question itself.
    """
    past = [review for review in reviews if review.who == session and review.what in (*SETTLED, STARTED)]
    return max(past, key=lambda review: review.when).what if past else ""


# The review itself, which the agent does


def explain_review(root: Path, now: Unreviewed, tip: str, environment: Mapping[str, str]) -> str:
    """
    What to do, in the text that asks for it. So it costs nothing until it is needed.
    """
    what = f"`git diff {now.base}{'' if tip == 'HEAD' else f' {tip}'}`"
    skill = find_review_skill(root, environment)
    best = find_skill(root, environment, "home-best/SKILL.md")
    question = (
        f"Tell it to read {best} and to do its part about finished work, as a review that sent it"
        if best
        else "Ask it if there is a clearly better way: with less code, with what the project or a library has already,"
        " or in a simpler shape"
    )
    steps = [
        *([REVIEW_WITH.format(skill=skill, what=what, base=now.base), FIX] if skill else []),
        ASK_FOR_BETTER.format(what=what, question=question),
        FINISH,
    ]
    numbered = "\n".join(f"{number}. {step}" for number, step in enumerate(steps, 1))
    return f"{WANTED}\n\n{numbered}\n\n{IF_IT_CANNOT}"


def find_review_skill(root: Path, environment: Mapping[str, str]) -> str:
    """
    The one that this project has, or else one of the person's own. Empty without any.
    """
    here = [f"{folder}/{name}/SKILL.md" for name in REVIEW_SKILLS for folder in SKILLS_IN_A_PROJECT]
    found = next((path for path in here if (root / path).is_file()), "")
    return found or next(
        filter(None, (find_skill(root, environment, f"{name}/SKILL.md") for name in REVIEW_SKILLS)), ""
    )


def say_what_waits(
    root: Path,
    config: dict[str, Any],
    environment: Mapping[str, str],
    uncommitted: Iterable[Changed] = (),
    room: int = 0,
) -> str:
    """
    A line for the agent when code that isn't pushed waited long enough, or got to be a lot. At most once a day.
    """
    days, lines = config["review"]["after_days"], config["review"]["after_lines"]
    if not is_review_on(config) or not (days or lines):
        return ""
    try:
        finish_other_reviews(root, environment)
        now = find_unreviewed(root, config, ["HEAD"], uncommitted)
        waited = (time.time() - now.since) / DAY if now else 0
        if not now or not ((days and waited >= days) or (lines and len(now.lines) >= lines)):
            return ""
        if any(review.what == TOLD and review.when > time.time() - DAY for review in read_reviews(root)):
            return ""
        whole = int(waited)
        oldest = f", the oldest for {whole} day{'s' * (whole != 1)}" if whole else ""
        said = WAITS.format(lines=count_lines(now.lines), oldest=oldest)
        return said if (not room or len(said) < room) and keep_review(root, TOLD) else ""
    except (SetupError, OSError):  # it is only a reminder
        return ""


def say_at_commit(root: Path, environment: Mapping[str, str]) -> None:
    """
    For the agent that commits, because it is the one that can do something about it.
    """
    with suppress(SetupError, OSError):  # a commit never stops because of this
        config = load_config(root)
        if is_review_on(config) and is_run_by_an_agent(environment):
            said = say_what_waits(root, config, environment, read_uncommitted(root, only_staged=True))
            print(said, end="\n" if said else "")


def look_at_push_by_hand(root: Path, environment: Mapping[str, str]) -> int:
    """
    For Git's own hook, so for every push. A person isn't kept waiting. An agent was turned back before this, unless
    something else pushed for it.
    """
    try:
        config = load_config(root)
        tips = [] if sys.stdin.isatty() else read_pushed(sys.stdin)
        if not is_review_on(config) or not tips:
            return 0
        finish_other_reviews(root, environment)
        now = find_unreviewed(root, config, tips)
        only_said = say_only_said(root, config, tips, now)
        if only_said:
            print(only_said, file=sys.stderr)
        if not now:
            return 0
        said = f"home-keeper: {count_lines(now.lines)} of code go out that nobody reviewed."
        if is_run_by_an_agent(environment):
            said += " This wasn't known as a push before it ran. Tell the person."
        else:
            said += " An agent that pushes code has it reviewed first."
    except (SetupError, OSError) as reason:
        said = f"home-keeper: nobody looked if code goes out that wasn't reviewed: {shorten_line(str(reason))}"
    print(said, file=sys.stderr)
    return 0


# A review that another skill does


STARTS_A_REVIEW = re.compile(rf"\s*[/$](?:[\w.-]+:)*(?:{'|'.join(REVIEW_SKILLS)})(?![\w:/-])([^\n]*)")
READS_A_REVIEW_SKILL = re.compile(rf"/(?:{'|'.join(REVIEW_SKILLS)})/SKILL\.md\b")
OF_SOMETHING_ELSE = re.compile(r"#?\b\d+\b|https?:")  # such as a pull request


def see_other_review(event: dict[str, Any]) -> None:
    """
    Code that a review skill is about to look at isn't reviewed again. This goes by what happens, not by what the agent
    says about it.
    """
    if not is_a_review(event):
        return
    with suppress(SetupError, OSError):  # then it is reviewed once more
        root = find_project(event)
        config = load_config_or_defaults(root)
        if not root or not is_review_on(config):
            return
        session = name_session(event)
        own = [review for review in read_reviews(root) if review.who == session]
        if not any(review.what == ASKED for review in own):
            drop(review for review in own if review.what == STARTED)  # this one is about the same code, and more
            mark_code(root, config, STARTED, session, ["HEAD"])


def is_a_review(event: dict[str, Any]) -> bool:
    given = event.get("tool_input") or {}
    if event.get("hook_event_name") == "UserPromptSubmit":
        started = str(event.get("prompt") or "")
    elif event.get("tool_name") == "Skill":
        started = f"/{given.get('skill') or ''} {given.get('args') or ''}"
    else:  # Codex has no tool for skills, and reads them with a command
        return name_tool(event) == "codex" and bool(READS_A_REVIEW_SKILL.search(str(given.get("command") or "")))
    about = STARTS_A_REVIEW.match(started)
    return bool(about) and not OF_SOMETHING_ELSE.search(about[1])


# The commands


def show_review(root: Path, config: dict[str, Any], environment: Mapping[str, str]) -> int:
    """
    For setup, and for somebody who wants to know. Nothing is started.
    """
    is_on = is_review_on(config)
    skill = find_review_skill(root, environment)
    print(f"home-keeper: the review before a push is {'on' if is_on else 'off'}.")
    if skill:
        print(f"The skill that would review the code: {skill}")
    else:
        print("There is no review skill here, so only one question would be asked: is there a clearly better way?")
    if is_on:
        now = find_unreviewed(root, config, ["HEAD"])
        print(f"Waiting for a review: {f'{count_lines(now.lines)} of code' if now else 'nothing'}.")
    return 0


def run_review(root: Path, do: str | None, environment: Mapping[str, str]) -> int:
    finish_other_reviews(root, environment)
    if do == "done":
        return finish_review(root, environment)
    config = load_config_or_defaults(root)
    if do == "status":
        return show_review(root, config, environment)
    now = find_unreviewed(root, config, ["HEAD"])
    if not now:
        print("home-keeper: nothing waits for a review: all code that is committed here was pushed or reviewed.")
        return 0
    _, session = find_own_tool(environment)
    if not any(review.what == ASKED and is_asked_of(review, session, now) for review in read_reviews(root)):
        keep_review(root, ASKED, session, name_commits(root, ["HEAD"]), now.lines)
    print(f"home-keeper: {count_lines(now.lines)} of code wait. {explain_review(root, now, 'HEAD', environment)}")
    return 0


def finish_review(root: Path, environment: Mapping[str, str]) -> int:
    """
    Mark how far it got. Only for a review that was asked for. Without an agent that finished one, a push says so.
    """
    tool, session = find_own_tool(environment)
    reviews = read_reviews(root)
    asked = [review for review in reviews if review.what == ASKED]
    # A helper can have a session of its own.
    mine = [one for one in asked if one.who == session] or [one for one in asked if one.place == str(root.resolve())]
    if not mine:
        raise SetupError(f"no review was asked for here, so none can be done. To start one: {REVIEW}")
    config = load_config_or_defaults(root)
    there = [tip for one in mine for tip in one.tips if find_commit(root, tip)]
    began = [one for one in reviews if one.what == STARTED and one.who == session]
    start = min(one.when for one in (*mine, *began))
    # After a review that was seen, only its fixes are left.
    is_shown = find_last(reviews, session) == SEEN or any(
        has_finished(who, start, environment) for who in {session, *(one.who for one in mine)}
    )
    marked = mark_code(root, config, DONE if is_shown else SAID, session, ["HEAD", *there])
    end_reviews(root, mine, tool, session)
    drop(began)
    print(f"home-keeper: marked as reviewed: {marked:,} changed line{'s' * (marked != 1)} of code. You can push now.")
    if not is_shown:
        print("Nothing in this conversation shows an agent that finished a review, so the push will say so.")
    return 0


def mark_code(root: Path, config: dict[str, Any], what: str, session: str, tips: list[str]) -> int:
    """
    Everything up to these commits, and what isn't committed yet. That is kept apart, because only its lines say later
    which code it was.
    """
    committed = find_unreviewed(root, config, tips)
    everything = find_unreviewed(root, config, tips, read_uncommitted(root))
    if committed:
        keep_review(root, what, session, name_commits(root, tips), committed.lines)
    left = Counter(everything.lines if everything else ()) - Counter(committed.lines if committed else ())
    if left:
        keep_review(root, what, session, [], left.elements())
    return len(everything.lines) if everything else 0


def end_reviews(root: Path, asked: list[Review], tool: str, session: str) -> None:
    """
    What the agent used since it was asked counts as the review, also when it stopped halfway.
    """
    if session:
        since = datetime.fromtimestamp(min(review.when for review in asked)).astimezone()
        record_run(root, "review", tool, session=session, since=since.isoformat(timespec="milliseconds"))
    drop(asked)
