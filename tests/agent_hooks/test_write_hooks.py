"""
The command that puts home-keeper's hooks in the project's own settings file, and what check says when one is missing.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

import pytest
from conftest import Repo
from programs import NEEDS_LINKS, NEEDS_READ_ONLY
from windows import Window

FILES = {"claude": ".claude/settings.json", "codex": ".codex/hooks.json"}
SAVES, COMMANDS, WITH_SKILLS = "Write|Edit", "Bash|PowerShell", "Bash|PowerShell|Skill"
# Every switch off, so that each test names the ones that it is about.
QUIET: dict[str, dict[str, object]] = {
    "rules": {"on_save": False},
    "setup": {"done": True, "notice_skills": False, "notice_new": False},
}
# What home-keeper's own hooks looked like before
IN_THE_PROJECT = '"$CLAUDE_PROJECT_DIR/.home-keeper/home_keeper.py"'
FIRST = f"python3 {IN_THE_PROJECT} hook"
SECOND = f"[ ! -f {IN_THE_PROJECT} ] || python3 {IN_THE_PROJECT} hook"
MIXED = f"{FIRST} && ./ring-the-bell.sh"
DING = {"type": "command", "command": "ding"}
KEY = "sk-made-up-0451"


@pytest.fixture
def shop(repo: Repo) -> Repo:
    """
    A project with every switch off, on a computer with a home folder that holds nothing.
    """
    home = repo.path.parent / "home"
    home.mkdir()
    repo.set_home(home)
    switch(repo)
    return repo


def switch(repo: Repo, *on: str, **more: object) -> None:
    """
    Only these switches on, such as "rules.names".
    """
    groups = {name: dict(group) for name, group in QUIET.items()}
    for name in on:
        group, _, setting = name.partition(".")
        groups.setdefault(group, {})[setting] = True
    repo.configure(**{**groups, **more})


def fit(repo: Repo, tool: str = "claude", *options: str) -> str:
    done = repo.apart("hooks", tool, *options)
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def write(repo: Repo, tool: str = "claude") -> str:
    return fit(repo, tool, "--write")


def read(repo: Repo, tool: str = "claude") -> dict[str, Any]:
    return json.loads((repo.path / FILES[tool]).read_text(encoding="utf-8"))


def give(repo: Repo, settings: object, tool: str = "claude") -> None:
    repo.write(FILES[tool], json.dumps(settings, indent=2) + "\n")


def make_hook(command: str = SECOND, **more: object) -> dict[str, object]:
    return {"type": "command", "command": command, **more}


def list_hooks(repo: Repo, tool: str = "claude") -> dict[str, str]:
    """
    The matcher of each event's one hook, and how it runs beside the agent when it does.
    """
    found = {}
    for event, groups in read(repo, tool)["hooks"].items():
        ((matcher, entry),) = [(group.get("matcher", ""), entry) for group in groups for entry in group["hooks"]]
        found[event] = " ".join([matcher, *(name for name in ("async", "asyncRewake") if entry.get(name) is True)])
    return found


def test_it_shows_the_hooks_that_a_switch_needs_and_writes_nothing(shop: Repo) -> None:
    switch(shop, "rules.names")
    said = fit(shop)
    assert "would add PreToolUse, for Bash|PowerShell" in said
    assert "would add UserPromptSubmit" in said
    assert "hooks claude --write" in said
    assert not (shop.path / ".claude").exists()


def test_it_says_which_switches_have_their_hooks_only_when_they_have_them(shop: Repo) -> None:
    switch(shop, "rules.names", "handoff.remind")
    assert "all there" not in fit(shop)
    assert "all there, for rules.names and handoff.remind\n" in write(shop)


def test_it_says_why_a_switch_that_is_on_gets_no_hook(shop: Repo) -> None:
    switch(shop, "rules.on_save", setup={"done": False, "notice_skills": True, "notice_new": True})
    in_codex = write(shop, "codex")
    assert "rules.on_save does nothing in Codex" in in_codex
    for said in (in_codex, write(shop)):
        for switch_on in ("setup.notice_skills", "setup.notice_new"):
            assert f"{switch_on} waits: setup.done isn't true in .home-keeper/config.json yet" in said
    assert "rules.on_save does nothing" not in write(shop)


def test_with_home_keeper_off_no_switch_is_said_to_wait(shop: Repo) -> None:
    switch(shop, "rules.on_save", mode="off")
    assert "rules.on_save" not in write(shop, "codex")


@pytest.mark.parametrize(
    ("switches", "in_claude", "in_codex"),
    [
        (["rules.on_save"], {"PostToolUse": SAVES}, None),
        (["rules.names"], *[{"PreToolUse": COMMANDS, "UserPromptSubmit": ""}] * 2),
        (["setup.notice_skills"], *[{"SessionStart": "", "UserPromptSubmit": ""}] * 2),
        (["setup.notice_new"], *[{"SessionStart": ""}] * 2),
        (["setup.renew_copy"], *[{"SessionStart": ""}] * 2),
        (
            ["sweep.after_reply"],
            {"Stop": " asyncRewake", "UserPromptSubmit": "", "PostToolUse": SAVES},
            {"Stop": " async", "UserPromptSubmit": "", "PostToolUse": SAVES},
        ),
        (
            ["sweep.at_commit"],
            {"Stop": " asyncRewake", "UserPromptSubmit": "", "PostToolUse": SAVES, "PreToolUse": COMMANDS},
            {"Stop": " async", "UserPromptSubmit": "", "PostToolUse": SAVES, "PreToolUse": COMMANDS},
        ),
        (["handoff.pick_up"], *[{"SessionStart": "", "UserPromptSubmit": "", "Stop": " async"}] * 2),
        (["handoff.remind"], *[{"SessionStart": "", "UserPromptSubmit": ""}] * 2),
        (["review.before_push"], *[{"PreToolUse": WITH_SKILLS, "UserPromptSubmit": "", "SessionStart": ""}] * 2),
        (
            ["rules.names", "handoff.pick_up", "sweep.after_reply", "review.before_push"],
            {
                "PreToolUse": WITH_SKILLS,
                "UserPromptSubmit": "",
                "SessionStart": "",
                "Stop": " asyncRewake",
                "PostToolUse": SAVES,
            },
            {
                "PreToolUse": WITH_SKILLS,
                "UserPromptSubmit": "",
                "SessionStart": "",
                "Stop": " async",
                "PostToolUse": SAVES,
            },
        ),
    ],
    ids=lambda value: "+".join(value) if isinstance(value, list) else "",
)
def test_each_switch_gets_its_hooks_and_no_event_gets_two(
    shop: Repo, switches: list[str], in_claude: dict[str, str], in_codex: dict[str, str] | None
) -> None:
    switch(shop, *switches)
    said = write(shop)
    assert all(f"added {event}" in said for event in in_claude)
    assert list_hooks(shop) == in_claude
    write(shop, "codex")
    if in_codex is None:  # Codex names no file that was saved
        assert not (shop.path / ".codex").exists()
    else:
        assert list_hooks(shop, "codex") == in_codex


def test_only_the_sweep_can_wake_claude_code(shop: Repo) -> None:
    switch(shop, "sweep.after_reply")
    write(shop)
    commands = {event: groups[0]["hooks"][0]["command"] for event, groups in read(shop)["hooks"].items()}
    assert {event for event, command in commands.items() if " hook --wake;" in command} == {"Stop"}


def list_at_the_end(repo: Repo, tool: str) -> list[tuple[str, str]]:
    """
    Each hook on Stop: which one it is, and how it runs beside the agent when it does.
    """
    entries = [entry for group in read(repo, tool)["hooks"]["Stop"] for entry in group["hooks"]]
    which = [re.search(r" hook(?: --(\w+))?(?:;|$)", entry["command"]) for entry in entries]
    return [
        (found[1] or "", "".join(name for name in ("async", "asyncRewake") if name in entry))
        for found, entry in zip(which, entries)
        if found
    ]


@pytest.mark.parametrize(
    ("tool", "alone", "with_the_sweep"),
    [("claude", ("", "async"), ("wake", "asyncRewake")), ("codex", ("", "async"), ("", "async"))],
)
def test_the_agent_waits_only_for_the_hook_that_can_ask_it_to_save(
    shop: Repo, tool: str, alone: tuple[str, str], with_the_sweep: tuple[str, str]
) -> None:
    switch(shop, "handoff.save_by_itself")
    write(shop, tool)
    assert list(read(shop, tool)["hooks"]) == ["SessionStart", "UserPromptSubmit", "Stop", "PostToolUse"]
    assert list_at_the_end(shop, tool) == [alone, ("save", "")]
    switch(shop, "handoff.save_by_itself", "sweep.after_reply")
    said = write(shop, tool)
    assert list_at_the_end(shop, tool) == [with_the_sweep, ("save", "")]
    assert "Stop, to save a handoff" not in said
    assert "added" not in write(shop, tool)


@pytest.mark.parametrize("tool", ["claude", "codex"])
def test_a_project_that_has_hooks_gets_the_one_that_can_ask(shop: Repo, tool: str) -> None:
    switch(shop, "handoff.pick_up")
    write(shop, tool)
    before = read(shop, tool)["hooks"]["Stop"]
    switch(shop, "handoff.pick_up", "handoff.save_by_itself")
    said = write(shop, tool)
    assert "added Stop, to save a handoff" in said
    assert "renewed" not in said
    assert read(shop, tool)["hooks"]["Stop"][:-1] == before
    assert list_at_the_end(shop, tool) == [("", "async"), ("save", "")]


@pytest.mark.parametrize("tool", ["claude", "codex"])
def test_the_agent_can_be_asked_after_every_step_beside_the_hook_for_notes(shop: Repo, tool: str) -> None:
    """
    A long job is mostly commands, so this one is for each of the agent's tools.
    """
    switch(shop, "handoff.save_by_itself", "sweep.after_reply")
    write(shop, tool)
    settings = read(shop, tool)
    for_notes, to_save = settings["hooks"]["PostToolUse"]
    assert for_notes["matcher"] == "Write|Edit"
    assert " hook --save" not in for_notes["hooks"][0]["command"]
    assert "matcher" not in to_save
    assert to_save["hooks"] == settings["hooks"]["Stop"][-1]["hooks"]
    assert "added" not in write(shop, tool)
    assert read(shop, tool) == settings


def test_the_hook_that_can_ask_works_on_windows_in_codex_too(shop: Repo) -> None:
    switch(shop, "handoff.save_by_itself")
    write(shop, "codex")
    assert "py -3 $keeper hook --save;" in read(shop, "codex")["hooks"]["Stop"][-1]["hooks"][0]["commandWindows"]


@pytest.mark.parametrize("others", [[], ["handoff.pick_up"]], ids=["alone", "beside the pick-up"])
def test_the_hook_that_can_ask_stays_and_is_named_when_its_switch_is_off(shop: Repo, others: list[str]) -> None:
    switch(shop, "handoff.save_by_itself")
    write(shop)
    before = read(shop)
    switch(shop, "rules.names", *others)
    said = write(shop)
    for event in ("Stop", "PostToolUse"):
        assert f"{event}, to save a handoff is there, and nothing that is switched on needs it" in said
    assert ("Stop is there, and nothing that is switched on needs it" in said) == (not others)
    for event in ("Stop", "PostToolUse"):
        assert read(shop)["hooks"][event] == before["hooks"][event]


def test_codex_is_told_everything_that_the_person_has_to_do_first(shop: Repo) -> None:
    switch(shop, "review.before_push")
    said = write(shop, "codex")
    for part in ("trust this project", "/hooks", "start Codex again"):
        assert part in said


def test_the_hooks_for_codex_have_a_command_for_windows_too(shop: Repo) -> None:
    switch(shop, "handoff.remind")
    write(shop, "codex")
    for groups in read(shop, "codex")["hooks"].values():
        (entry,) = groups[0]["hooks"]
        assert "git rev-parse" in entry["command"]
        assert "py -3 $keeper hook" in entry["commandWindows"]


@pytest.mark.parametrize("tool", ["claude", "codex"])
def test_the_second_time_it_changes_nothing(shop: Repo, tool: str) -> None:
    switch(shop, "rules.names", "sweep.at_commit", "handoff.pick_up", "review.before_push")
    write(shop, tool)
    file = shop.path / FILES[tool]
    before = file.read_bytes()
    os.utime(file, (1, 1))
    said = write(shop, tool)
    assert "all there, for " in said
    assert "added" not in said
    assert (file.read_bytes(), file.stat().st_mtime) == (before, 1)


def test_everything_else_in_the_file_stays(shop: Repo) -> None:
    switch(shop, "rules.names")
    mine = {
        "permissions": {"allow": ["Bash(ls:*)"]},
        "hooks": {
            "PreToolUse": [{"matcher": "Bash", "hooks": [DING]}],
            "Notification": [{"hooks": [make_hook("say 'klaar, é'")]}],
        },
        "env": {"TOKEN": KEY},
    }
    give(shop, mine)
    assert KEY not in write(shop)
    now = read(shop)
    assert list(now) == ["permissions", "hooks", "env"]
    assert now["hooks"]["PreToolUse"][0] == mine["hooks"]["PreToolUse"][0]
    assert now["hooks"]["Notification"] == mine["hooks"]["Notification"]
    assert "é" in (shop.path / FILES["claude"]).read_text(encoding="utf-8")
    assert (now["permissions"], now["env"]) == (mine["permissions"], mine["env"])
    assert len(now["hooks"]["PreToolUse"]) == 2


@pytest.mark.parametrize("space", ["    ", "\t"])
@pytest.mark.parametrize("line_end", ["\n", "\r\n"])
def test_the_file_keeps_its_own_shape(shop: Repo, space: str, line_end: str) -> None:
    switch(shop, "handoff.remind")
    shop.write(FILES["claude"], f'{{{line_end}{space}"model": "small"{line_end}}}')
    write(shop)
    text = (shop.path / FILES["claude"]).read_bytes().decode()
    assert text.startswith(f'{{{line_end}{space}"model": "small",{line_end}{space}"hooks"')
    assert text.count("\n") == text.count(line_end)
    assert text.endswith("}")


@pytest.mark.parametrize("command", [FIRST, SECOND, SECOND.replace("python3 ", "py -3 "), f"{FIRST}s"])
def test_an_older_hook_of_home_keeper_is_renewed_where_it_is(shop: Repo, command: str) -> None:
    switch(shop, "rules.names", "sweep.after_reply")
    give(
        shop,
        {
            "hooks": {
                "Stop": [{"hooks": [make_hook(command, **{"async": True, "timeout": 90})]}],
                "PreToolUse": [{"matcher": "Bash", "hooks": [make_hook(command)]}],
            }
        },
    )
    said = write(shop)
    assert "renewed Stop" in said
    assert "renewed PreToolUse, for Bash|PowerShell" in said
    assert list_hooks(shop)["Stop"] == " asyncRewake"
    assert list_hooks(shop)["PreToolUse"] == COMMANDS
    ((entry,),) = [group["hooks"] for group in read(shop)["hooks"]["Stop"]]
    assert " hook --wake;" in entry["command"]
    assert entry["timeout"] == 90
    assert command not in json.dumps(read(shop))


def test_a_wider_matcher_that_somebody_chose_stays(shop: Repo) -> None:
    switch(shop, "sweep.after_reply")
    give(shop, {"hooks": {"PostToolUse": [{"matcher": "Write|Edit|NotebookEdit", "hooks": [make_hook()]}]}})
    write(shop)
    assert list_hooks(shop)["PostToolUse"] == "Write|Edit|NotebookEdit"


def test_a_hook_for_only_some_starts_becomes_one_for_all(shop: Repo) -> None:
    switch(shop, "handoff.pick_up")
    give(shop, {"hooks": {"SessionStart": [{"matcher": "startup", "hooks": [make_hook()]}]}})
    write(shop)
    assert list_hooks(shop)["SessionStart"] == ""


def test_a_hook_of_somebody_else_beside_ours_keeps_its_matcher(shop: Repo) -> None:
    switch(shop, "review.before_push")
    give(shop, {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [DING, make_hook()]}]}})
    write(shop)
    theirs, ours = read(shop)["hooks"]["PreToolUse"]
    assert theirs == {"matcher": "Bash", "hooks": [DING]}
    assert ours["matcher"] == WITH_SKILLS
    assert len(ours["hooks"]) == 1


def test_a_command_that_does_more_than_ours_is_left_alone_and_named(shop: Repo) -> None:
    switch(shop, "handoff.remind")
    give(shop, {"hooks": {"SessionStart": [{"hooks": [make_hook(MIXED)]}]}})
    said = write(shop)
    assert "left SessionStart as it is, because its command does more than home-keeper's" in said
    assert "ring-the-bell" not in said
    assert read(shop)["hooks"]["SessionStart"] == [{"hooks": [make_hook(MIXED)]}]


def test_the_hooks_of_a_switch_that_is_off_stay_and_are_named(shop: Repo) -> None:
    """
    They do nothing without their switch. Taking them out is the person's to do.
    """
    switch(shop, "handoff.pick_up")
    write(shop)
    before = read(shop)
    switch(shop, "handoff.remind")
    said = write(shop)
    assert "Stop is there, and nothing that is switched on needs it" in said
    assert read(shop) == before


def test_nothing_is_written_when_home_keeper_is_off(shop: Repo) -> None:
    switch(shop, "rules.names", mode="off")
    assert "nothing that is switched on needs a hook" in write(shop)
    assert not (shop.path / ".claude").exists()


@pytest.mark.parametrize(
    "text",
    [
        '{"hooks": {},}',
        "[]",
        '{"hooks": []}',
        '{"hooks": {"Stop": {}}}',
        '{"hooks": {"Stop": [{"hooks": "x"}]}}',
        '{"hooks": {"Stop": ["x"]}}',
        '{"model": "a", "model": "b"}',
        "",
    ],
)
def test_a_file_that_it_cannot_read_is_left_alone(shop: Repo, text: str) -> None:
    switch(shop, "handoff.pick_up")
    shop.write(FILES["claude"], text)
    done = shop.apart("hooks", "claude", "--write")
    assert done.returncode == 2
    assert ".claude/settings.json can't be read as settings, so I left it alone" in done.stderr
    assert (shop.path / FILES["claude"]).read_text(encoding="utf-8") == text


@NEEDS_LINKS
@pytest.mark.parametrize("linked", [".claude", ".claude/settings.json"])
def test_a_link_to_the_persons_own_settings_is_not_followed(shop: Repo, linked: str) -> None:
    switch(shop, "handoff.pick_up")
    own = shop.path.parent / "home" / ".claude"
    own.mkdir()
    (own / "settings.json").write_text(f'{{"env": {{"TOKEN": "{KEY}"}}}}', encoding="utf-8")
    link = shop.path / linked
    link.parent.mkdir(exist_ok=True)
    link.symlink_to(own if linked == ".claude" else own / "settings.json")
    done = shop.apart("hooks", "claude", "--write")
    assert done.returncode == 2
    assert "outside this project" in done.stderr
    assert KEY not in done.stdout + done.stderr
    assert json.loads((own / "settings.json").read_text(encoding="utf-8")) == {"env": {"TOKEN": KEY}}


def test_a_project_that_is_the_home_folder_is_left_alone(shop: Repo) -> None:
    switch(shop, "handoff.pick_up")
    shop.set_home(shop.path)
    done = shop.apart("hooks", "claude", "--write")
    assert done.returncode == 2
    assert "your own settings" in done.stderr
    assert not (shop.path / ".claude").exists()


@NEEDS_READ_ONLY
def test_it_says_so_when_it_may_not_write(shop: Repo) -> None:
    """
    As in Codex, where the sandbox can keep an agent out of this folder.
    """
    switch(shop, "handoff.pick_up")
    (shop.path / ".codex").mkdir(mode=0o500)
    done = shop.apart("hooks", "codex", "--write")
    assert done.returncode == 2
    assert ".codex/hooks.json can't be written" in done.stderr


def test_without_a_name_it_is_about_the_agent_that_runs_it(shop: Repo) -> None:
    switch(shop, "handoff.remind")
    window = Window(shop, "codex")
    try:
        window.session = "s1"
        done = window.keeper("hooks", "--write", env={"CODEX_THREAD_ID": "s1"})
    finally:
        window.close()
    assert done.returncode == 0, done.stderr
    assert "trust" in done.stdout
    assert list_hooks(shop, "codex") == {"SessionStart": "", "UserPromptSubmit": ""}


def test_without_an_agent_and_without_a_name_it_asks_for_one(shop: Repo) -> None:
    done = shop.apart("hooks")
    assert done.returncode == 2
    assert "hooks claude" in done.stderr
    assert "hooks codex" in done.stderr


def test_what_is_off_is_told_apart_from_what_is_new_in_this_project(shop: Repo) -> None:
    switch(shop, "rules.names", sweep={"after_reply": False}, handoff={"pick_up": False, "remind": False})
    said = fit(shop)
    assert (
        "switched off: rules.on_save, setup.notice_skills, setup.notice_new, sweep.after_reply, handoff.pick_up"
        " and handoff.remind\n" in said
    )
    assert (
        "off, and new since this project was set up, so nobody was asked yet: setup.renew_copy, sweep.at_commit,"
        " handoff.save_by_itself and review.before_push\n" in said
    )


def test_nothing_is_called_off_when_the_mode_is(shop: Repo) -> None:
    switch(shop, "rules.names", mode="off")
    assert "switched off" not in fit(shop)


def test_install_says_that_it_is_only_the_first_part_until_setup_is_done(shop: Repo) -> None:
    assert "this was the first part of home-setup" not in shop.apart("install", ".").stdout
    switch(shop, setup={"done": False})
    assert "this was the first part of home-setup" in shop.apart("install", ".").stdout.splitlines()[-1]


def test_the_file_for_a_push_by_hand_is_named_while_it_is_missing(shop: Repo) -> None:
    missing = "Run python3 .home-keeper/home_keeper.py install . too"
    switch(shop, "rules.names")
    assert missing not in fit(shop)
    switch(shop, "review.before_push")
    assert missing in fit(shop)
    assert shop.apart("install", ".").returncode == 0
    assert missing not in fit(shop)


def look(repo: Repo, *options: str) -> str:
    """
    What check says about hooks, in the person's own terminal.
    """
    done = repo.apart("check", *options)
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout.partition("home-keeper: the hooks of what is switched on\n")[2]


def test_check_names_the_switches_without_a_hook_in_one_line(shop: Repo) -> None:
    switch(shop, "rules.names", "handoff.remind", "review.before_push")
    give(shop, {"hooks": {"PreToolUse": [{"matcher": COMMANDS, "hooks": [make_hook()]}]}})
    (line,) = look(shop).splitlines()
    assert "no hook on UserPromptSubmit and SessionStart in .claude/settings.json" in line
    assert "rules.names, handoff.remind and review.before_push" in line
    assert "It can be in a file that I don't look in" in line
    assert "hooks claude --write" in line


def test_check_is_silent_once_they_are_written(shop: Repo) -> None:
    switch(shop, "rules.names", "handoff.remind", "sweep.at_commit")
    write(shop)
    assert look(shop) == ""


@pytest.mark.parametrize("command", [FIRST, MIXED])
def test_a_hook_that_works_is_not_missing_because_it_is_older(shop: Repo, command: str) -> None:
    switch(shop, "rules.names")
    give(
        shop,
        {
            "hooks": {
                "PreToolUse": [{"matcher": "Bash", "hooks": [make_hook(command)]}],
                "UserPromptSubmit": [{"hooks": [make_hook(command)]}],
            }
        },
    )
    assert look(shop) == ""


@pytest.mark.parametrize(
    "groups",
    [
        [{"matcher": "WebFetch", "hooks": [make_hook()]}],
        [{"matcher": COMMANDS, "hooks": [make_hook(f"{SECOND}s")]}],
        [{"matcher": COMMANDS, "hooks": [make_hook("ding")]}],
    ],
    ids=["for another tool", "a command with a slip", "of somebody else"],
)
def test_a_hook_that_does_nothing_for_the_switch_is_missing(shop: Repo, groups: list[object]) -> None:
    switch(shop, "rules.names")
    give(shop, {"hooks": {"PreToolUse": groups, "UserPromptSubmit": [{"hooks": [make_hook()]}]}})
    assert "no hook on PreToolUse in" in look(shop)


def test_check_looks_at_the_tool_that_the_project_has_hooks_for(shop: Repo) -> None:
    switch(shop, "rules.names")
    write(shop, "codex")
    assert look(shop) == ""
    switch(shop, "rules.names", "handoff.pick_up")
    assert "no hook on SessionStart and Stop in .codex/hooks.json" in look(shop)
    assert ".claude" not in look(shop)


def test_check_by_an_agent_looks_at_its_own_tool(shop: Repo) -> None:
    switch(shop, "rules.names")
    write(shop, "codex")
    window = Window(shop, "claude")
    try:
        done = window.keeper("check", env={"CLAUDE_CODE_SESSION_ID": "s1"})
    finally:
        window.close()
    assert "in .claude/settings.json" in done.stdout


def test_a_missing_hook_never_holds_up_a_commit_and_is_not_named_there(shop: Repo) -> None:
    switch(shop, "rules.names", "handoff.pick_up")
    shop.git("add", "-A")
    done = shop.apart("check", "--staged")
    assert done.returncode == 0
    assert "no hook" not in done.stdout


def test_check_says_that_it_could_not_look(shop: Repo) -> None:
    switch(shop, "handoff.pick_up")
    shop.write(FILES["claude"], "{,}")
    said = look(shop)
    assert "can't be read as settings" in said
    assert "no hook on" not in said


def test_check_is_silent_about_hooks_when_home_keeper_is_off(shop: Repo) -> None:
    switch(shop, "handoff.pick_up", mode="off")
    assert look(shop) == ""


@pytest.mark.parametrize("tool", ["claude", "codex"])
def test_check_misses_the_hook_that_can_ask_the_agent_to_save(shop: Repo, tool: str) -> None:
    switch(shop, "handoff.pick_up", "handoff.remind")
    write(shop, tool)
    switch(shop, "handoff.pick_up", "handoff.remind", "handoff.save_by_itself")
    missing = "Stop, to save a handoff and PostToolUse, to save a handoff"
    assert f"no hook on {missing} in {FILES[tool]}, for handoff.save_by_itself" in look(shop)
    write(shop, tool)
    assert look(shop) == ""


def test_the_hook_that_can_ask_does_not_count_as_the_other_one(shop: Repo) -> None:
    switch(shop, "handoff.save_by_itself")
    write(shop)
    settings = read(shop)
    settings["hooks"]["Stop"] = settings["hooks"]["Stop"][-1:]
    give(shop, settings)
    assert "no hook on Stop in" in look(shop)
    assert "added Stop\n" in write(shop)
    assert look(shop) == ""


@pytest.mark.parametrize("others", [{}, {"pick_up": False, "remind": False}])
def test_what_the_automatic_handoff_does_already_is_not_called_off(shop: Repo, others: dict[str, bool]) -> None:
    """
    It gives the handoff back too, so setup would say that something is off which works.
    """
    shop.configure(**QUIET, handoff={"save_by_itself": True, **others})
    said = write(shop)
    assert "all there, for handoff.save_by_itself\n" in said
    assert "switched off" in said
    assert "handoff.pick_up" not in said
    assert "handoff.remind" not in said
