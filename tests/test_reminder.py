"""
One reminder to make a handoff, when a session is about 75% of the way to the point where it gets shortened.

The records here have the layout that Claude Code 2.1.354 and Codex 0.180.0 write, with only the lines that count.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import Repo
from windows import NOTHING, Told, Window, add_worktree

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
IN_A_PLUGIN = f"plugins/cache/shed/home-keeper/1.0/skills/{SKILL}"


class Talk:
    """
    A session of Claude Code, with the record that it keeps.
    """

    tool = "claude"
    version = "2.1.354"

    def __init__(self, repo: Repo) -> None:
        self.record = repo.path.parent / "record.jsonl"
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

    def shorten(self) -> None:
        self.add({"type": "system", "subtype": "compact_boundary", "compactMetadata": {"trigger": "auto"}})

    def say(self, message: str = "go on", **more: str) -> Told:
        return self.window.tell("UserPromptSubmit", prompt=message, transcript_path=str(self.record), **more)


@pytest.fixture
def on(repo: Repo, tmp_path: Path) -> Repo:
    """
    A repo where only the reminder is switched on, and a person who has set nothing in their tools.
    """
    for name in SET_BY_THE_PERSON:
        repo.env.pop(name, None)
    repo.set_home(tmp_path / "home")
    repo.env.update(CLAUDE_CONFIG_DIR=str(tmp_path / "claude"), CODEX_HOME=str(tmp_path / "codex"))
    repo.configure(handoff={"remind": True})
    repo.write(f".agents/skills/{SKILL}", "Make it safe to clear.\n")
    repo.commit()
    return repo


@pytest.fixture
def talk(on: Repo) -> Iterator[Talk]:
    """
    With the auto-compact window at 200,000, so shortened at 167,000. 75% of that is 125,250.
    """
    on.env["CLAUDE_CODE_AUTO_COMPACT_WINDOW"] = "200000"
    opened = Talk(on)
    yield opened
    opened.window.close()


def is_reminder(told: Told, percent: int = 76, typed: str = "/home-handoff") -> bool:
    """
    One line for the person. The agent hears nothing, so that it doesn't start to hurry.
    """
    line = (
        f"home-keeper: this session is {percent}% of the way to where it gets shortened."
        f" To go on in a new one without losing anything, type {typed}"
    )
    return told == Told("", line)


def is_full_again(told: Told, percent: int, typed: str = "/home-handoff") -> bool:
    """
    The other line, for a session that was shortened and has hardly any room.
    """
    line = (
        f"home-keeper: this session was just shortened and is already {percent}% of the way to the next time."
        f" To go on in a new one without losing anything, type {typed}"
    )
    return told == Told("", line)


def test_the_reminder_comes_above_the_point(talk: Talk) -> None:
    talk.answer(40_000)
    talk.answer(125_249)
    assert talk.say() == NOTHING
    talk.answer(127_000)
    assert is_reminder(talk.say())


def test_it_comes_once_and_once_more_after_the_session_was_shortened(talk: Talk) -> None:
    talk.answer(40_000)
    talk.answer(127_000)
    assert is_reminder(talk.say())
    assert talk.say() == NOTHING
    talk.answer(150_000)
    assert talk.say() == NOTHING
    talk.shorten()
    assert talk.say() == NOTHING
    talk.answer(50_000)
    assert talk.say() == NOTHING
    talk.answer(127_000)
    assert is_reminder(talk.say())
    talk.answer(130_000)
    assert talk.say() == NOTHING


def test_a_new_session_that_starts_above_the_point_hears_nothing(talk: Talk) -> None:
    """
    Another new one would be just as full.
    """
    talk.answer(127_000)
    assert talk.say() == NOTHING
    talk.answer(150_000)
    assert talk.say() == NOTHING


def test_a_session_that_is_full_again_right_after_it_was_shortened_hears_that_once_each_time(talk: Talk) -> None:
    talk.answer(127_000)
    for _ in range(2):
        talk.shorten()
        assert talk.say() == NOTHING  # nobody knows yet how full it is
        talk.answer(125_250)
        assert is_full_again(talk.say(), percent=75)
        talk.answer(150_000)
        assert talk.say() == NOTHING
    # With room again, it is the ordinary one.
    talk.shorten()
    talk.answer(60_000)
    talk.answer(127_000)
    assert is_reminder(talk.say())


def test_a_session_that_is_past_the_point_right_after_it_was_shortened_hears_that_too(talk: Talk) -> None:
    """
    With a small window, what every session starts with can be more than fits before the point.
    """
    talk.answer(60_000)
    talk.shorten()
    talk.answer(183_700)
    assert is_full_again(talk.say(), percent=110)
    talk.answer(184_000)
    assert talk.say() == NOTHING


def test_each_session_gets_its_own(talk: Talk) -> None:
    talk.answer(40_000)
    talk.answer(127_000)
    assert is_reminder(talk.say())
    talk.window.session = "s2"
    assert is_reminder(talk.say())


def test_only_the_answers_of_this_session_count(talk: Talk) -> None:
    talk.answer(40_000)
    # A helper with its own room, and an error that Claude Code wrote down as an answer.
    talk.answer(150_000, isSidechain=True)
    assert talk.say() == NOTHING
    talk.answer(127_000)
    nothing = {"input_tokens": 0, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}
    talk.add({"type": "assistant", "isApiErrorMessage": True, "message": {"model": "<synthetic>", "usage": nothing}})
    assert is_reminder(talk.say())


@pytest.mark.parametrize(
    "line",
    ['{"type":"assistant","mess', '{"type":"assistant","message":{"usage":"assistant"}}', '["assistant"]', "\0\udcff"],
)
def test_a_line_it_cannot_read_is_passed_over(talk: Talk, line: str) -> None:
    talk.answer(40_000)
    with talk.record.open("a", encoding="utf-8", errors="surrogateescape") as file:
        file.write(f"{line}\n")
    talk.answer(127_000)
    assert is_reminder(talk.say())


def test_without_a_record_it_stays_quiet(talk: Talk) -> None:
    assert talk.say() == NOTHING
    talk.record.unlink()
    assert talk.say() == NOTHING
    assert talk.window.say() == NOTHING


@pytest.mark.parametrize("settings", [{}, {"remind": False}, {"pick_up": True}])
def test_without_its_switch_nothing_changes(on: Repo, talk: Talk, settings: dict[str, bool]) -> None:
    on.configure(handoff=settings)
    talk.answer(40_000)
    talk.answer(127_000)
    assert talk.say() == NOTHING


def test_with_home_keeper_off_it_stays_away(on: Repo, talk: Talk) -> None:
    on.configure(mode="off", handoff={"remind": True})
    talk.answer(40_000)
    talk.answer(127_000)
    assert talk.say() == NOTHING


def test_the_percentage_is_a_setting(on: Repo, talk: Talk) -> None:
    on.configure(handoff={"remind": True, "remind_at_percent": 50})
    talk.answer(40_000)
    talk.answer(83_000)
    assert talk.say() == NOTHING
    talk.answer(84_000)
    assert is_reminder(talk.say(), percent=50)


def test_the_point_can_be_given_instead(on: Repo, talk: Talk) -> None:
    on.configure(handoff={"remind": True, "shortened_at": 60_000})
    talk.answer(40_000)
    talk.answer(48_000)
    assert is_reminder(talk.say(), percent=80)


@pytest.mark.parametrize(
    ("setting", "value", "kind"),
    [
        ("remind", 1, "true or false"),
        ("remind_at_percent", "75", "a whole number"),
        ("shortened_at", True, "a whole number"),
    ],
)
def test_a_setting_of_the_wrong_kind_is_refused(on: Repo, setting: str, value: object, kind: str) -> None:
    on.configure(handoff={setting: value})
    done = on.keeper("check")
    assert done.returncode != 0
    assert f"handoff.{setting} must be {kind}" in done.stderr


# Where Claude Code shortens a session. The figures are from its manual: a window of 400,000 gives about 367,000.


def shortened_at(talk: Talk, point: int, model: str = "claude-haiku-5-5") -> bool:
    """
    Whether the reminder measures from here. A session at 80% of it says so.
    """
    talk.answer(1500, model)
    talk.answer(point * 80 // 100 + 1, model)
    return is_reminder(talk.say(), percent=80)


def is_quiet(talk: Talk, model: str = "claude-haiku-5-5") -> bool:
    """
    However full the session is.
    """
    talk.answer(1500, model)
    for tokens in (60_000, 140_000, 300_000, 800_000):  # close to each point that there can be
        talk.answer(tokens, model)
        if talk.say() != NOTHING:
            return False
    return True


@pytest.fixture
def plain(on: Repo) -> Iterator[Talk]:
    """
    Claude Code as it comes, with nothing set.
    """
    opened = Talk(on)
    yield opened
    opened.window.close()


@pytest.mark.parametrize(
    "model",
    [
        "claude-haiku-5-5",
        "claude-sonnet-5",
        "claude-sonnet-5-20260214",
        "claude-opus-4-7",
        "claude-opus-5",
        "claude-fable-5-1",
        "us.anthropic.claude-opus-4-8",
    ],
)
def test_a_model_with_a_large_window_is_shortened_near_400k(plain: Talk, model: str) -> None:
    assert shortened_at(plain, 367_000, model)


@pytest.mark.parametrize("model", ["claude-opus-4-6", "claude-sonnet-4-5-20250929", "claude-haiku-4-5", "my-model"])
def test_a_model_whose_window_cannot_be_known_gets_none(plain: Talk, model: str) -> None:
    assert is_quiet(plain, model)


def test_before_2_1_334_a_large_window_was_used_whole(plain: Talk) -> None:
    plain.version = "2.1.333"
    assert shortened_at(plain, 967_000)


def test_a_session_that_is_past_the_point_shows_that_it_is_another_one(plain: Talk) -> None:
    """
    Claude Code raises the window by itself in some sessions, such as one that goes on from a very long one.
    """
    plain.answer(1500)
    plain.answer(367_000)
    assert plain.say() == NOTHING


def open_talk(repo: Repo, **environment: str) -> Talk:
    """
    With this in the environment of the program.
    """
    repo.env.update(environment)
    return Talk(repo)


@pytest.mark.parametrize(
    ("window", "point"),
    [
        ("300000", 267_000),
        ("300k", 267_000),
        ("1M", 967_000),
        ("2000000", 967_000),  # no more than the model has
        ("50000", 67_000),  # 100,000 is the least
    ],
)
def test_the_window_can_be_set_in_the_environment(on: Repo, window: str, point: int) -> None:
    talk = open_talk(on, CLAUDE_CODE_AUTO_COMPACT_WINDOW=window)
    assert shortened_at(talk, point)
    talk.window.close()


@pytest.mark.parametrize(
    "environment",
    [
        {"CLAUDE_CODE_AUTO_COMPACT_WINDOW": "a lot"},
        {"DISABLE_AUTO_COMPACT": "1"},
        {"DISABLE_COMPACT": "true"},
        {"CLAUDE_AUTOCOMPACT_PCT_OVERRIDE": "60"},
        {"CLAUDE_CODE_REMOTE": "true"},
    ],
)
def test_when_it_is_never_shortened_or_nobody_can_say_where_it_stays_quiet(
    on: Repo, environment: dict[str, str]
) -> None:
    talk = open_talk(on, **environment)
    assert is_quiet(talk)
    on.configure(handoff={"remind": True, "shortened_at": 200_000})
    talk.window.session = "s2"
    talk.answer(1500)
    talk.shorten()
    assert shortened_at(talk, 200_000)
    talk.window.close()


def test_a_switch_that_is_off_counts_as_not_set(on: Repo) -> None:
    talk = open_talk(on, DISABLE_AUTO_COMPACT="0", DISABLE_COMPACT="", CLAUDE_CODE_AUTO_COMPACT_WINDOW="")
    assert shortened_at(talk, 367_000)
    talk.window.close()


def test_without_the_large_window_it_is_200k(on: Repo) -> None:
    talk = open_talk(on, CLAUDE_CODE_DISABLE_1M_CONTEXT="1", CLAUDE_CODE_AUTO_COMPACT_WINDOW="500000")
    assert shortened_at(talk, 167_000)
    talk.window.close()


def test_an_older_model_is_known_with_a_small_window(on: Repo) -> None:
    """
    It has 200,000 at least, and more only sometimes.
    """
    talk = open_talk(on, CLAUDE_CODE_AUTO_COMPACT_WINDOW="150000")
    assert shortened_at(talk, 117_000, "claude-opus-4-6")
    talk.window.close()
    talk = open_talk(on, CLAUDE_CODE_AUTO_COMPACT_WINDOW="300000")
    talk.window.session = "s2"
    assert is_quiet(talk, "claude-opus-4-6")
    talk.window.close()


OF_THE_PERSON = "../claude/settings.json"
OF_THE_PROJECT = ".claude/settings.json"
OF_THE_PERSON_HERE = ".claude/settings.local.json"


@pytest.mark.parametrize(
    ("files", "point"),
    [
        ({OF_THE_PERSON: {"autoCompactWindow": 200_000}}, 167_000),
        ({OF_THE_PERSON: {"autoCompactWindow": 200_000}, OF_THE_PROJECT: {"autoCompactWindow": 300_000}}, 267_000),
        ({OF_THE_PROJECT: {"autoCompactWindow": 200_000}, OF_THE_PERSON_HERE: {"autoCompactWindow": 250_000}}, 217_000),
        # What /autocompact saves for one model
        (
            {
                OF_THE_PERSON: {
                    "autoCompactWindow": 200_000,
                    "modelSettings": {
                        "claude-haiku-5-5": {"autoCompactWindow": 500_000},
                        "claude-opus-5": {"autoCompactWindow": 300_000},
                    },
                }
            },
            467_000,
        ),
        ({OF_THE_PERSON: {"modelSettings": {"claude-haiku-5-5": {"autoCompactWindow": "auto"}}}}, 367_000),
        ({OF_THE_PERSON: {"autoCompactWindow": 200_000}, OF_THE_PROJECT: {"autoCompactEnabled": True}}, 167_000),
        ({OF_THE_PERSON: {"autoCompactWindow": 5000}}, 367_000),  # not allowed, so it doesn't count
    ],
)
def test_the_window_can_be_set_in_the_settings(plain: Talk, on: Repo, files: dict[str, object], point: int) -> None:
    for file, settings in files.items():
        on.write(file, json.dumps(settings))
    assert shortened_at(plain, point, "claude-haiku-5-5-20260301")


def test_the_environment_goes_before_the_settings(on: Repo, talk: Talk) -> None:
    on.write(OF_THE_PROJECT, json.dumps({"autoCompactWindow": 500_000}))
    assert shortened_at(talk, 167_000)


@pytest.mark.parametrize("settings", ['{"autoCompactEnabled": false}', '{"autoCompactWindow": 200', "[]"])
def test_settings_that_switch_it_off_or_cannot_be_read_keep_it_quiet(plain: Talk, on: Repo, settings: str) -> None:
    on.write(OF_THE_PERSON, settings)
    assert is_quiet(plain)


# Where Codex shortens a session: at 90% of the whole window, or at a limit below that. Its record gives 95% of the
# window, so 258,400 stands for 272,000, and 90% of that is 244,800.


class CodexTalk(Talk):
    """
    A session of Codex, with the record that it keeps.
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

    def shorten(self) -> None:
        self.add({"type": "compacted", "payload": {"message": "", "replacement_history": []}})
        self.count(200_000, 0)  # its own guess of what is left, before the next answer

    def say(self, message: str = "go on", **more: str) -> Told:
        return super().say(message, turn_id="t1", **more)


@pytest.fixture
def codex(on: Repo) -> Iterator[CodexTalk]:
    opened = CodexTalk(on)
    yield opened
    opened.window.close()


def is_codex_point(talk: CodexTalk, point: int) -> bool:
    talk.answer(1500)
    talk.answer(point * 80 // 100 + 1)
    return is_reminder(talk.say(), percent=80, typed="$home-handoff")


def test_in_codex_it_comes_once_and_once_more_after_shortening(codex: CodexTalk) -> None:
    codex.answer(20_000)
    codex.answer(183_599)
    assert codex.say() == NOTHING
    codex.answer(183_601)
    assert is_reminder(codex.say(), percent=75, typed="$home-handoff")
    codex.answer(200_000)
    assert codex.say() == NOTHING
    codex.shorten()
    assert codex.say() == NOTHING
    codex.answer(20_000)
    codex.answer(183_601)
    assert is_reminder(codex.say(), percent=75, typed="$home-handoff")
    assert codex.say() == NOTHING


def test_in_codex_a_new_session_that_starts_above_the_point_hears_nothing(codex: CodexTalk) -> None:
    codex.answer(190_000)
    codex.answer(200_000)
    assert codex.say() == NOTHING


def test_in_codex_a_session_that_is_full_again_right_after_it_was_shortened_hears_that_once(codex: CodexTalk) -> None:
    codex.answer(20_000)
    codex.shorten()
    assert codex.say() == NOTHING
    codex.answer(190_955)
    assert is_full_again(codex.say(), percent=78, typed="$home-handoff")
    codex.answer(200_000)
    assert codex.say() == NOTHING


@pytest.mark.parametrize(
    ("person", "project", "point"),
    [
        ("model_auto_compact_token_limit = 100_000  # smaller\n", "", 100_000),
        ('model = "gpt-6-luna"\nmodel_auto_compact_token_limit=900000\n', "", 244_800),
        ("model_auto_compact_token_limit = 100000\n", "model_auto_compact_token_limit = 150000\n", 150_000),
        ("[profiles.small]\nmodel_auto_compact_token_limit = 100000\n", "", 244_800),
        ('model_auto_compact_token_limit = 100000\nmodel_auto_compact_token_limit_scope = "total"\n', "", 100_000),
        # After an answer, at this part of the window that the record gives
        ("model_post_turn_compact_threshold_percent = 50\n", "", 129_200),
        ("model_post_turn_compact_threshold_percent = 0\n", "", 244_800),
    ],
)
def test_a_limit_set_in_codex_counts_when_it_is_lower(
    codex: CodexTalk, on: Repo, person: str, project: str, point: int
) -> None:
    on.write("../codex/config.toml", person)
    if project:
        on.write(".codex/config.toml", project)
    assert is_codex_point(codex, point)


@pytest.mark.parametrize(
    "settings",
    [
        'model_auto_compact_token_limit = 100000\nmodel_auto_compact_token_limit_scope = "body_after_prefix"\n',
        'model_auto_compact_token_limit = "many"\n',
    ],
)
def test_a_limit_in_codex_that_cannot_be_measured_keeps_it_quiet(codex: CodexTalk, on: Repo, settings: str) -> None:
    on.write("../codex/config.toml", settings)
    codex.answer(1500)
    for tokens in (80_000, 90_000, 200_000, 240_000):
        codex.answer(tokens)
        assert codex.say() == NOTHING


def test_the_point_can_be_given_for_codex_too(codex: CodexTalk, on: Repo) -> None:
    on.configure(handoff={"remind": True, "shortened_at": 60_000})
    assert is_codex_point(codex, 60_000)


# Together with what else can come with a message


def fill(talk: Talk) -> None:
    talk.answer(40_000)
    talk.answer(127_000)


def test_it_comes_with_the_answer_about_a_private_name(names: Path, on: Repo, talk: Talk) -> None:
    on.configure(mode="warn", rules={"names": True}, handoff={"remind": True})
    fill(talk)
    told = talk.say("fine 2")
    assert "line 2 of the list" in told.agent
    said, reminder = told.person.split("\n")
    assert said == told.agent
    assert is_reminder(Told("", reminder))


def test_it_comes_with_what_the_sweep_found(on: Repo, talk: Talk) -> None:
    on.write("shed.md", "Paint the door.\n")
    on.write(".home-keeper/work/waiting/1.json", '[[["shed.md", "task-list", 0, ""]], []]')
    on.configure(sweep={"after_reply": True}, handoff={"remind": True})
    fill(talk)
    told = talk.say()
    assert "shed.md" in told.agent
    assert is_reminder(Told("", told.person))


def test_a_helper_does_not_use_it_up(talk: Talk) -> None:
    fill(talk)
    assert talk.say(agent_id="h1") == NOTHING
    assert is_reminder(talk.say())


def test_a_message_that_an_agent_typed_does_not_use_it_up(on: Repo, talk: Talk) -> None:
    """
    An agent runs this one from a command, so no person reads along.
    """
    fill(talk)
    event = {
        "hook_event_name": "UserPromptSubmit",
        "session_id": "s1",
        "cwd": str(on.path),
        "transcript_path": str(talk.record),
        "prompt": "go on",
    }
    done = talk.window.keeper("hook", stdin=json.dumps(event), env={"CLAUDE_CODE_EXECPATH": "/bin/claude"})
    assert (done.returncode, done.stdout, done.stderr) == (0, "", "")
    assert is_reminder(talk.say())


def test_it_does_not_come_when_the_person_does_it_already(talk: Talk) -> None:
    fill(talk)
    assert talk.say("/home-handoff the shed") == NOTHING
    assert talk.say() == NOTHING


def test_it_comes_once_when_the_agent_goes_to_a_worktree(on: Repo, talk: Talk) -> None:
    fill(talk)
    assert is_reminder(talk.say())
    talk.window.place = add_worktree(on)
    assert talk.say() == NOTHING


# The offer: one line that the agent gets at the start, so that it asks the person at the right moment


def is_offer(told: Told) -> bool:
    return told.person == "" and "\n" not in told.agent and "handoff" in told.agent and "After a yes" in told.agent


@pytest.mark.parametrize("source", ["startup", "clear", "compact"])
def test_the_agent_hears_at_the_start_that_it_may_offer_a_handoff(talk: Talk, source: str) -> None:
    assert is_offer(talk.window.start("s1", source))


def test_a_session_that_goes_on_has_heard_it_already(talk: Talk) -> None:
    assert talk.window.start("s1", "resume") == NOTHING


@pytest.mark.parametrize("settings", [{}, {"remind": False}, {"pick_up": True}])
def test_without_the_switch_nothing_is_offered(on: Repo, talk: Talk, settings: dict[str, bool]) -> None:
    on.configure(handoff=settings)
    assert talk.window.start("s1") == NOTHING


def test_a_helper_and_an_agent_without_a_person_offer_nothing(on: Repo, talk: Talk) -> None:
    assert talk.window.tell("SessionStart", source="startup", agent_id="h1") == NOTHING
    event = {"hook_event_name": "SessionStart", "session_id": "s1", "cwd": str(on.path), "source": "startup"}
    mark = {"CLAUDE_CODE_EXECPATH": "/bin/claude"}
    assert talk.window.keeper("hook", stdin=json.dumps(event), env=mark).stdout == ""


def test_the_offer_comes_below_a_handoff(on: Repo, talk: Talk) -> None:
    on.configure(handoff={"remind": True, "pick_up": True})
    talk.window.start("s1")
    talk.window.save("The shed", "Next: paint the door.")
    told = talk.window.clear("s2")
    handoff, offer = told.agent.rsplit("\n\n", 1)
    assert handoff.endswith("Next: paint the door.")
    assert is_offer(Told(offer, ""))
    assert "The shed" in told.person


def test_a_handoff_that_fills_the_room_arrives_whole(on: Repo, talk: Talk) -> None:
    """
    Both tools cut off what is over 10,000 bytes.
    """
    on.configure(handoff={"remind": True, "pick_up": True})
    talk.window.start("s1")
    refused = talk.window.handoff("save", stdin="The shed\n\n" + "x" * 10_000)
    text = "x" * (10_000 - int(refused.stderr.split("at least ")[1].split()[0]))
    talk.window.save("The shed", text)
    told = talk.window.clear("s2").agent
    assert told.endswith(text)
    assert len(told.encode()) <= 10_000


@pytest.fixture
def without_skill(on: Repo) -> Repo:
    (on.path / ".agents/skills" / SKILL).unlink()
    return on


def add_skill(folder: Path, name: str = SKILL) -> Path:
    file = folder / name
    file.parent.mkdir(parents=True)
    file.write_text("Make it safe to clear.\n", encoding="utf-8")
    return file


def test_the_agent_hears_where_the_skill_is(on: Repo, talk: Talk) -> None:
    """
    It can't start one that only the person may start, so after a yes it reads the file.
    """
    assert f"read and follow .agents/skills/{SKILL}." in talk.window.start("s1").agent


@pytest.mark.parametrize(
    ("place", "name"),
    [
        ("home/.agents/skills", SKILL),
        ("claude/skills", SKILL),
        ("codex/skills", SKILL),
        ("claude", IN_A_PLUGIN),
        ("codex", IN_A_PLUGIN),
    ],
)
def test_a_skill_that_is_not_in_the_project_is_found_too(
    without_skill: Repo, tmp_path: Path, talk: Talk, place: str, name: str
) -> None:
    file = add_skill(tmp_path / place, name)
    assert f"read and follow {file}." in talk.window.start("s1").agent


def test_no_handoff_is_offered_where_the_skill_is_missing(without_skill: Repo, talk: Talk) -> None:
    assert talk.window.start("s1") == NOTHING


def test_the_reminder_names_the_skill_the_way_a_plugin_does(without_skill: Repo, tmp_path: Path, talk: Talk) -> None:
    add_skill(tmp_path / "claude", IN_A_PLUGIN)
    fill(talk)
    assert talk.say().person.endswith("type /home-keeper:home-handoff")


def test_a_skill_in_the_project_goes_before_a_plugin(on: Repo, tmp_path: Path, talk: Talk) -> None:
    add_skill(on.path / ".claude/skills")
    add_skill(tmp_path / "claude", IN_A_PLUGIN)
    fill(talk)
    assert talk.say().person.endswith("type /home-handoff")


# The command that shows the point, so that home-setup can ask whether it is right


def keep_record(talk: Talk) -> None:
    """
    Where the tool itself keeps it. The hook is told the place, and a command has to find it.
    """
    env = talk.window.repo.env
    talk.record = {
        "claude": Path(env["CLAUDE_CONFIG_DIR"]) / "projects/-shed/s1.jsonl",
        "codex": Path(env["CODEX_HOME"]) / "sessions/2026/12/27/rollout-2026-12-27T10-00-00-s1.jsonl",
    }[talk.tool]
    talk.record.parent.mkdir(parents=True)


def show_point(talk: Talk) -> str:
    done = talk.window.handoff("point")
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def test_it_shows_where_this_session_gets_shortened(talk: Talk) -> None:
    keep_record(talk)
    talk.answer(40_000)
    said = show_point(talk)
    assert "Claude Code shortens this session at about 167,000 tokens" in said
    assert "at 75% of that, 125,250 tokens" in said


def test_it_shows_the_point_of_a_session_of_codex(codex: CodexTalk) -> None:
    keep_record(codex)
    codex.answer(20_000)
    said = show_point(codex)
    assert "Codex shortens this session at about 244,800 tokens" in said
    assert "at 75% of that, 183,600 tokens" in said


def test_it_shows_the_point_before_home_keeper_is_set_up(on: Repo, talk: Talk) -> None:
    keep_record(talk)
    talk.answer(40_000)
    (on.path / ".home-keeper/config.json").unlink()
    assert "167,000" in show_point(talk)


def test_a_point_that_was_given_is_shown_as_such(on: Repo, talk: Talk) -> None:
    on.configure(handoff={"remind": True, "shortened_at": 60_000, "remind_at_percent": 50})
    said = show_point(talk)
    assert "config.json says that a session is shortened at about 60,000 tokens" in said
    assert "at 50% of that, 30,000 tokens" in said


def is_unknown(said: str) -> bool:
    return "nobody can say" in said and "handoff.shortened_at" in said


def test_it_says_so_when_the_point_cannot_be_known(on: Repo, talk: Talk) -> None:
    assert is_unknown(show_point(talk))  # no record
    keep_record(talk)
    talk.record.touch()
    assert is_unknown(show_point(talk))  # no answer in it yet
    talk.answer(40_000)
    on.write(OF_THE_PERSON, '{"autoCompactEnabled": false}')
    assert is_unknown(show_point(talk))


def test_the_point_of_a_person_in_a_terminal_cannot_be_known(on: Repo) -> None:
    done = on.apart("handoff", "point")
    assert (done.returncode, done.stderr) == (0, "")
    assert is_unknown(done.stdout)
