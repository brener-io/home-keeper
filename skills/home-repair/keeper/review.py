"""
What waits for a review, and who did it.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from collections import Counter
from collections.abc import Iterable, Mapping
from contextlib import suppress
from datetime import datetime
from pathlib import Path
from typing import Any, NamedTuple

from keeper.agent import find_own_tool, find_settings_folders, find_skill, is_run_by_an_agent, name_session
from keeper.cost import record_held, record_run
from keeper.errors import SetupError
from keeper.event import Verdict, find_project, is_powershell, name_tool
from keeper.files import DAY, is_no_text, open_work_folder, remove_old_files, write_whole
from keeper.git import (
    find_commit,
    find_empty_tree,
    find_main_on_server,
    find_places,
    git,
    has_a_commit,
    read_blobs,
    split_names,
)
from keeper.kinds import SETTINGS, is_swept
from keeper.marks import add_key, read_marked
from keeper.paths import is_note
from keeper.pushes import RUNS_GIT, Push, find_pushes, read_pushed
from keeper.records import pick, read_time
from keeper.settings import OWN_COMMAND, WORK, is_review_on, load_config, load_config_or_defaults
from keeper.shell import LONGEST_FILE, Shell
from keeper.wording import shorten_line

REVIEWS = f"{WORK}/reviews"
KEPT_REVIEWS = 90  # days
CODEX_TURN = re.compile(r'"type":\s*"(task_started|task_complete|turn_aborted)"')
REVIEW = f"{OWN_COMMAND} review"
# What changed isn't code when only these did. The settings can leave out more, with ignore.
NO_CODE = (
    *SETTINGS,
    *(".txt", ".rst", ".adoc", ".csv", ".tsv", ".svg", ".log", ".po", ".pot"),
    *(".min.js", ".min.css", ".map", ".snap", ".sum"),
)
LEFT_BY_SKILL_SETS = re.compile(r"^\.(?:agents|specify)/|^\.(?:claude|codex)/skills/|(?:^|/)node_modules/")
MADE_BY_A_PROGRAM = re.compile(r"@generated\b|\bgenerated\b.*\bdo not (?:edit|modify)\b", re.IGNORECASE | re.DOTALL)
FIRST_LINES = 10  # where a program says that it made the file
COMMIT_LINE = re.compile(rb"\0([0-9a-f]{40,64}) (\d+)")
CHANGED_LINES = re.compile(rb"@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@")
AS_A_PATCH = (
    *("--patch", "--unified=0", "--inter-hunk-context=0", "--find-renames", "--ignore-submodules=all"),
    *("--no-color", "--no-ext-diff", "--no-textconv", "--src-prefix=a/", "--dst-prefix=b/"),
)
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
# What is known about some code. What is settled isn't asked about again.
ASKED = "asked"  # an agent was told to review it
DONE = "done"  # it did, with an agent that finished
SAID = "said"  # it says that it did, and nothing shows it
STARTED = "started"  # another skill started a review of it, and nothing shows yet that it was finished
SEEN = "seen"  # by a review that another skill started, and an agent finished
LEFT = "left"  # it was pushed without a review
BEGUN = "begun"  # it was there before the review was, in a project without a server
TOLD = "told"  # not about code: that some waits
SETTLED = (DONE, SAID, SEEN, LEFT, BEGUN)
SHOWN = (DONE, SEEN, LEFT, BEGUN)  # without the ones that only the agent's word stands for


class Review(NamedTuple):
    """
    What is known about some code. Its lines are kept as fingerprints, so that they are known again after a rebase, on
    another branch and in another worktree.
    """

    what: str
    when: float
    who: str  # the session, and the helper in it
    place: str  # the folder it was in
    tips: list[str]  # the last commit of each branch, or none when some of it wasn't committed yet
    lines: list[str]
    file: Path


class Changed(NamedTuple):
    commit: str  # or empty, when it isn't committed
    when: float
    path: str
    mark: str


class Unreviewed(NamedTuple):
    lines: list[str]
    since: float  # when the oldest of it was written
    base: str  # the commit just before it


# What was reviewed


def read_reviews(root: Path) -> list[Review]:
    found = []
    for place in find_places(root):
        for file in sorted((place / REVIEWS).glob("*.json")):
            with suppress(OSError, ValueError, TypeError):  # gone, damaged, or from another home-keeper
                found.append(Review(*read_marked(root, file, list), file=file))
    return found


def keep_review(root: Path, what: str, who: str = "", tips: Iterable[str] = (), lines: Iterable[str] = ()) -> bool:
    """
    False when it can't be kept, so that nobody is stopped over and over.
    """
    for place in find_places(root):
        with suppress(OSError):
            folder = open_work_folder(place) / "reviews"
            folder.mkdir(exist_ok=True)
            remove_old_files(folder, KEPT_REVIEWS, but=f'["{BEGUN}"')
            review = [what, time.time(), who, str(root.resolve()), list(tips), list(lines)]
            write_whole(folder / f"{time.time_ns()}.json", review)
            return True
    return False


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


# What changed since


def find_unreviewed(
    root: Path,
    config: dict[str, Any],
    tips: list[str],
    uncommitted: Iterable[Changed] = (),
    counts: tuple[str, ...] = SETTLED,
) -> Unreviewed | None:
    """
    The code up to these commits that no server has and nobody reviewed. None without any. No model is asked.
    """
    settled = [review for review in read_reviews(root) if review.what in counts]
    settled += begin(root, settled)
    begun = [tip for review in settled if review.what == BEGUN for tip in review.tips]
    unsent: set[str] = set()
    if tips and has_a_commit(root):
        listed = git(root, "rev-list", "--ignore-missing", *tips, "--not", "--remotes", *begun)
        unsent = set(listed.decode().split())
    # By its commit where that is still there, and by its lines after a rebase.
    there = [review for review in settled if review.tips and unsent.issuperset(review.tips)]
    elsewhere = [review for review in settled if review.tips and review not in there and review.what != BEGUN]
    sent = find_sent(root, {tip for review in elsewhere for tip in review.tips})
    settled = [review for review in settled if review not in elsewhere or not sent.issuperset(review.tips)]
    known = Counter(mark for review in settled if review not in there for mark in review.lines)
    before = [tip for review in there for tip in review.tips]
    changed = read_commits(root, [*tips, "--not", "--remotes", *begun, *before]) if unsent else []
    left = []
    for one in (*changed, *uncommitted):
        if known[one.mark]:
            known[one.mark] -= 1
        elif is_code(one.path, config):
            left.append(one)
    made = find_generated(root, {one.path for one in left}, tips)
    left = [one for one in left if one.path not in made]
    if not left:
        return None
    first = next((one.commit for one in left if one.commit), "")
    return Unreviewed([one.mark for one in left], min(one.when for one in left), find_base(root, first, tips))


def say_only_said(
    root: Path,
    config: dict[str, Any],
    tips: list[str],
    now: Unreviewed | None,
    uncommitted: Iterable[Changed] = (),
) -> str:
    """
    A line about the code that goes out as reviewed on the agent's word alone. Empty without any.
    """
    if not any(review.what == SAID for review in read_reviews(root)):
        return ""
    everything = find_unreviewed(root, config, tips, uncommitted, SHOWN)
    lines = Counter(everything.lines if everything else ()) - Counter(now.lines if now else ())
    if not lines:
        return ""
    return (
        f"home-keeper: {count_lines(list(lines.elements()))} of code go out, and the agent says that they were"
        " reviewed. Nothing in its conversation shows a review that was finished."
    )


def find_sent(root: Path, tips: set[str]) -> set[str]:
    """
    The commits that a server has. What was reviewed up to there is over, so a line that comes back later is new.
    """
    there = {tip for tip in tips if find_commit(root, tip)}
    if not there:
        return set()
    return there - set(git(root, "rev-list", *there, "--not", "--remotes").decode().split())


def begin(root: Path, settled: list[Review]) -> list[Review]:
    """
    Without a copy on a server nothing tells old code from new. So what is there at the first look is old.
    """
    if any(review.what == BEGUN for review in settled):
        return []
    if git(root, "for-each-ref", "--count=1", "--format=%(refname)", "refs/remotes"):
        return []
    keep_review(root, BEGUN, tips=name_commits(root, ["HEAD"]))
    return [review for review in read_reviews(root) if review.what == BEGUN]


def read_commits(root: Path, which: list[str]) -> list[Changed]:
    """
    Each line that these commits changed, oldest first. A merge adds nothing of its own here.
    """
    log = ("log", "--ignore-missing", "--reverse", "--no-show-signature", "--format=%x00%H %at")
    return read_changed_lines(root, git(root, "-c", "core.quotePath=false", *log, *AS_A_PATCH, *which))


def read_uncommitted(root: Path, only_staged: bool = False) -> list[Changed]:
    against = "HEAD" if has_a_commit(root) else find_empty_tree(root)
    staged = ("--cached",) if only_staged else ()
    found = read_changed_lines(root, git(root, "-c", "core.quotePath=false", "diff", *staged, *AS_A_PATCH, against))
    new = [] if only_staged else split_names(git(root, "ls-files", "-z", "--others", "--exclude-standard"))
    for path in new:
        file = root / path
        with suppress(OSError):
            if file.is_file() and file.stat().st_size <= LONGEST_FILE and not is_no_text(file):
                lines = file.read_bytes().split(b"\n")
                found += [
                    Changed("", time.time(), path, mark_change(root, path, b"+" + line)) for line in lines if line
                ]
    return found


def read_changed_lines(root: Path, patch: bytes) -> list[Changed]:
    found: list[Changed] = []
    commit, when, path = "", time.time(), ""
    old = new = 0  # lines still to come of this part
    for line in patch.split(b"\n"):
        if (old and line.startswith(b"-")) or (new and line.startswith(b"+")):
            old, new = (old - 1, new) if line.startswith(b"-") else (old, new - 1)
            if line[1:].strip():
                found.append(Changed(commit, when, path, mark_change(root, path, line)))
        elif header := COMMIT_LINE.fullmatch(line):
            commit, when = header[1].decode(), float(header[2])
        elif part := CHANGED_LINES.match(line):
            old, new = (int(count) if count is not None else 1 for count in part.groups())
        elif line.startswith((b"--- a/", b"+++ b/", b'--- "a/', b'+++ "b/')):
            path = line[4:].rstrip(b"\t").strip(b'"')[2:].decode(errors="surrogateescape")
    return found


def mark_change(root: Path, path: str, line: bytes) -> str:
    """
    A fingerprint, so that no copy of the code is kept.
    """
    whole = path.encode(errors="surrogateescape") + b"\0" + line.rstrip(b"\r")
    return add_key(root, [hashlib.blake2b(whole, digest_size=6).hexdigest()])[0]


def is_code(path: str, config: dict[str, Any]) -> bool:
    is_left_out = is_note(path) or path.lower().endswith(NO_CODE) or LEFT_BY_SKILL_SETS.search(path)
    return not is_left_out and is_swept(path, config)


def find_generated(root: Path, paths: set[str], tips: list[str]) -> set[str]:
    """
    The files that a program wrote, by what the project tells Git about them or by what is on their first lines.
    """
    if not paths:
        return set()
    names = sorted(paths)
    asked = "".join(f"{path}\0" for path in names).encode(errors="surrogateescape")
    fields = split_names(
        git(root, "check-attr", "-z", "--stdin", "linguist-generated", "linguist-vendored", stdin=asked)
    )
    made = {path for path, value in zip(fields[::3], fields[2::3]) if value in ("set", "true")}
    texts = read_blobs(root, names, f"{tips[0]}:") if tips and has_a_commit(root) else {}
    for path in names:
        with suppress(OSError):
            text = texts.get(path) or (root / path).read_text(encoding="utf-8", errors="replace")
            if MADE_BY_A_PROGRAM.search("\n".join(text.split("\n", FIRST_LINES)[:FIRST_LINES])):
                made.add(path)
    return made


def find_base(root: Path, first: str, tips: list[str]) -> str:
    """
    What to compare with, so that a review sees all of it: the commit before the first one. When the main branch was
    merged in since, that would show what others did too.
    """
    if not first:
        return "HEAD"
    main = find_main_on_server(root)
    if main and git(root, "rev-list", "--merges", "--max-count=1", *tips, "--not", first, "--remotes"):
        with suppress(SetupError):  # nothing in common
            return git(root, "merge-base", tips[0], main).decode().strip()[:12]
    parents = git(root, "rev-list", "--parents", "--max-count=1", first).decode().split()[1:]
    return parents[0][:12] if parents else find_empty_tree(root)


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


def name_commits(root: Path, tips: list[str]) -> list[str]:
    return git(root, "rev-parse", *tips).decode().split() if tips and has_a_commit(root) else []


def count_lines(lines: list[str]) -> str:
    return f"{len(lines):,} changed line{'s' * (len(lines) != 1)}"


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
    here = [f"{folder}/{name}/SKILL.md" for name in REVIEW_SKILLS for folder in (".agents/skills", ".claude/skills")]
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


def drop(reviews: Iterable[Review]) -> None:
    for review in reviews:
        with suppress(OSError):
            review.file.unlink()
