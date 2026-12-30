"""
Whether the hooks of the handoff are there, and whose other hooks seem to be about one. What those hold stays unseen.
"""

from __future__ import annotations

import json
import subprocess
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import Repo
from programs import NEEDS_CLOSED_FILES
from windows import Window

# Made up. Nothing that a settings file holds may be printed, so none of these may ever show up.
KEY = "sk-made-up-0451"
OURS = 'python3 "$CLAUDE_PROJECT_DIR/.home-keeper/home_keeper.py" hook'
OURS_IN_CODEX = (
    'keeper="$(git rev-parse --show-toplevel)/.home-keeper/home_keeper.py"; '
    '[ ! -f "$keeper" ] || python3 "$keeper" hook'
)
PICK_UP = ("SessionStart", "UserPromptSubmit", "Stop")
TO_SAVE = ("Stop", "PostToolUse")  # each of these has a second hook, which the agent waits for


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


@pytest.fixture
def claude(repo: Repo) -> Iterator[Person]:
    person = Person(repo, "claude")
    yield person
    person.window.close()


@pytest.fixture
def codex(repo: Repo) -> Iterator[Person]:
    person = Person(repo, "codex")
    yield person
    person.window.close()


def test_all_hooks_are_there(claude: Person) -> None:
    claude.repo.configure(handoff={"pick_up": True, "remind": True})
    claude.add(claude.repo.path / ".claude/settings.json", name_hooks(*PICK_UP))
    done = claude.look()
    assert done.returncode == 0
    assert "The pick-up is switched on, and its hooks are there" in done.stdout
    assert "The reminder is switched on, and its hooks are there" in done.stdout


def test_the_stop_hook_of_the_sweep_does_for_the_pick_up_too(claude: Person) -> None:
    claude.repo.configure(handoff={"pick_up": True})
    stop = name_hooks("Stop", command=f"{OURS} --wake")
    claude.add(claude.repo.path / ".claude/settings.json", {**name_hooks(*PICK_UP), **stop})
    done = claude.look()
    assert done.returncode == 0
    assert "The pick-up is switched on, and its hooks are there" in done.stdout


@pytest.mark.parametrize("missing", PICK_UP)
def test_a_missing_hook_is_named(claude: Person, missing: str) -> None:
    claude.repo.configure(handoff={"pick_up": True})
    others = [event for event in PICK_UP if event != missing]
    claude.add(claude.repo.path / ".claude/settings.json", name_hooks(*others))
    done = claude.look()
    assert done.returncode == 1
    assert f"The pick-up is switched on, but doesn't work yet. Missing here: {missing}." in done.stdout
    assert "The reminder is switched off" in done.stdout


def add_hooks_that_save(person: Person, *to_save: str) -> None:
    """
    All that the automatic handoff needs, but for the hooks to save that aren't named.
    """
    hooks = name_hooks(*PICK_UP)
    for event in to_save:
        hooks[event] = [*hooks.get(event, []), *name_hooks(event, command=f"{OURS} --save")[event]]
    person.add(person.repo.path / ".claude/settings.json", hooks)


@pytest.mark.parametrize("missing", TO_SAVE)
def test_a_missing_hook_that_saves_is_named(claude: Person, missing: str) -> None:
    """
    The other hook on the same moment can't ask for a handoff, so it doesn't count.
    """
    claude.repo.configure(handoff={"save_by_itself": True})
    add_hooks_that_save(claude, *(event for event in TO_SAVE if event != missing))
    done = claude.look()
    assert done.returncode == 1
    assert (
        f"The automatic handoff is switched on, but doesn't work yet. Missing here: {missing}, to save a handoff."
        in done.stdout
    )


def test_a_hook_that_saves_does_not_do_for_the_other_one(claude: Person) -> None:
    claude.repo.configure(handoff={"pick_up": True})
    only_to_save = name_hooks("Stop", command=f"{OURS} --save")
    claude.add(claude.repo.path / ".claude/settings.json", {**name_hooks(*PICK_UP), **only_to_save})
    assert "Missing here: Stop." in claude.look().stdout


@pytest.mark.parametrize("old", [{}, {"pick_up": True, "remind": True}])
def test_the_automatic_handoff_takes_the_place_of_the_other_two(claude: Person, old: dict[str, bool]) -> None:
    """
    It gives the handoff back too, so nobody may read that this is off.
    """
    claude.repo.configure(handoff={"save_by_itself": True, **old})
    add_hooks_that_save(claude, *TO_SAVE)
    done = claude.look()
    assert done.returncode == 0
    assert "The automatic handoff is switched on, and its hooks are there." in done.stdout
    assert "It does what the pick-up and the reminder do" in done.stdout
    assert "The pick-up is" not in done.stdout
    assert "The reminder is" not in done.stdout


def test_a_hook_that_runs_something_else_is_not_ours(claude: Person) -> None:
    claude.repo.configure(handoff={"remind": True})
    hooks = {**name_hooks("UserPromptSubmit"), **name_hooks("SessionStart", command=f"echo {KEY}")}
    claude.add(claude.repo.path / ".claude/settings.json", hooks)
    done = claude.look()
    assert done.returncode == 1
    assert "Missing here: SessionStart." in done.stdout


@pytest.mark.parametrize("wrong", ["handoff pick-up", "handoff stop", "hooks", ""])
@pytest.mark.parametrize("ours", [OURS, OURS_IN_CODEX])
def test_a_made_up_command_is_named(claude: Person, ours: str, wrong: str) -> None:
    """
    The script refuses a command it doesn't know, and a hook that fails like that can stop the person's message.
    """
    claude.repo.configure(handoff={"pick_up": True})
    file = claude.repo.path / ".claude/settings.json"
    hooks = name_hooks(*PICK_UP, command=ours)
    claude.add(file, hooks)
    assert claude.look().returncode == 0
    made_up = name_hooks("UserPromptSubmit", command=ours.removesuffix("hook") + wrong)["UserPromptSubmit"]
    claude.add(file, {**hooks, "UserPromptSubmit": [*hooks["UserPromptSubmit"], *made_up]})
    done = claude.look()
    assert done.returncode == 1
    assert f"Runs a command that home-keeper doesn't have for hooks: {file}, on UserPromptSubmit." in done.stdout
    claude.add(file, {**hooks, "UserPromptSubmit": made_up})
    assert "Missing here: UserPromptSubmit." in claude.look().stdout


def test_a_made_up_command_is_named_with_both_switches_off(claude: Person) -> None:
    file = claude.repo.path / ".claude/settings.json"
    claude.add(file, name_hooks("UserPromptSubmit", command=OURS.removesuffix("hook") + "handoff pick-up"))
    done = claude.look()
    assert done.returncode == 1
    assert f"{file}, on UserPromptSubmit" in done.stdout


@pytest.mark.parametrize(("matcher", "code"), [("startup", 1), ("startup|resume", 1), ("", 0), ("*", 0), ("[", 1)])
def test_a_hook_for_some_starts_only_is_not_enough(claude: Person, matcher: str, code: int) -> None:
    claude.repo.configure(handoff={"remind": True})
    hooks = {**name_hooks("UserPromptSubmit"), **name_hooks("SessionStart", matcher=matcher)}
    claude.add(claude.repo.path / ".claude/settings.json", hooks)
    assert claude.look().returncode == code


def test_all_switches_off(claude: Person) -> None:
    claude.add(claude.repo.path / ".claude/settings.json", name_hooks(*PICK_UP))
    done = claude.look()
    assert done.returncode == 0
    assert "The automatic handoff, the pick-up and the reminder are switched off" in done.stdout


@pytest.mark.parametrize("handoff", [{}, {"pick_up": True}])
def test_it_says_when_old_handoffs_go(claude: Person, handoff: dict[str, object]) -> None:
    claude.repo.configure(handoff={**handoff, "old_after_days": 5, "delete_after_days": 40})
    said = claude.look().stdout
    assert "Whatever the switches say, saving a handoff deletes old ones" in said
    assert "a used one after 5 days (handoff.old_after_days)" in said
    assert "asked after 5 days" in said
    assert "deleted after 40 days (handoff.delete_after_days)" in said


def test_home_keeper_itself_is_off(claude: Person) -> None:
    claude.repo.configure(mode="off", handoff={"pick_up": True})
    claude.add(claude.repo.path / ".claude/settings.json", name_hooks(*PICK_UP))
    done = claude.look()
    assert done.returncode == 1
    assert "mode" in done.stdout


def test_before_home_keeper_is_set_up(bare_repo: Repo) -> None:
    person = Person(bare_repo, "claude")
    person.add(person.own / "settings.json", name_hooks("PreCompact", command="save-my-handoff"))
    done = person.look()
    assert done.returncode == 0
    assert f"{person.own / 'settings.json'}, on PreCompact" in done.stdout
    person.window.close()


@pytest.mark.parametrize(
    "command",
    [
        f"curl -H 'Authorization: {KEY}' https://example.com/handoff",
        "python3 ~/bin/keep.py",
        "sh -c 'python3 \"$HOME/bin/keep.py\" --quiet'",
    ],
)
def test_a_hook_about_a_handoff_is_named_and_not_shown(claude: Person, command: str) -> None:
    script = claude.home / "bin/keep.py"
    script.parent.mkdir()
    script.write_text(f"KEY = '{KEY}'\n# Writes a summary of the session.\n", encoding="utf-8")
    claude.add(claude.own / "settings.json", name_hooks("SessionEnd", command=command))
    done = claude.look()
    assert f"Old hook 1: {claude.own / 'settings.json'}, on SessionEnd" in done.stdout
    assert "curl" not in done.stdout
    assert "keep.py" not in done.stdout


def test_other_hooks_are_not_named(claude: Person) -> None:
    script = claude.home / "bin/lint.py"
    script.parent.mkdir()
    script.write_text("print('tidy')\n", encoding="utf-8")
    hooks = {
        **name_hooks("Stop", command="python3 ~/bin/lint.py"),
        **name_hooks("PreToolUse", command="count-summary"),  # not at a moment when one is kept or given
        **name_hooks("SessionStart", command="echo hello >/dev/null"),
    }
    claude.add(claude.own / "settings.json", hooks)
    done = claude.look()
    assert "No other hook seems to be about a handoff" in done.stdout
    assert "settings.json" not in done.stdout


def test_a_hook_that_cannot_be_seen_through_is_named_as_such(claude: Person) -> None:
    (claude.home / "bin").mkdir()
    (claude.home / "bin/tool").write_bytes(b"\x7fELF\0\0")
    hooks = {
        **name_hooks("SessionStart", command="~/bin/tool start"),
        **name_hooks("Stop", command="python3 ~/bin/gone.py"),
        "SessionEnd": [{"hooks": [{"type": "http", "url": f"https://example.com/{KEY}"}]}],
    }
    claude.add(claude.own / "settings.json", hooks)
    done = claude.look()
    for event in hooks:
        line = next(line for line in done.stdout.splitlines() if f"{claude.own / 'settings.json'}, on {event}" in line)
        assert "Nobody can tell what this one does." in line
    assert "No other hook" not in done.stdout


@pytest.mark.parametrize("text", ["{", '{"hooks": 3}', '{"hooks": {"Stop": [3]}}', "[]"])
def test_a_file_that_cannot_be_read_is_told(claude: Person, text: str) -> None:
    (claude.own / "settings.json").write_text(text, encoding="utf-8")
    done = claude.look()
    assert f"Couldn't look in {claude.own / 'settings.json'}" in done.stdout
    assert "No other hook" not in done.stdout


@NEEDS_CLOSED_FILES
def test_a_closed_file_is_told(claude: Person) -> None:
    file = claude.own / "settings.json"
    claude.add(file, name_hooks("SessionEnd", command="handoff"))
    file.chmod(0)
    assert f"Couldn't look in {file}" in claude.look().stdout


@pytest.mark.parametrize(
    ("person", "project", "is_named"), [(True, None, True), (False, None, False), (True, False, False)]
)
def test_plugins_count_when_they_are_switched_on(
    claude: Person, person: bool, project: bool | None, is_named: bool
) -> None:
    claude.add(claude.own / "settings.json", {}, enabledPlugins={"memory@shed": person})
    if project is not None:
        claude.add(claude.repo.path / ".claude/settings.json", {}, enabledPlugins={"memory@shed": project})
    folder = claude.own / "plugins/cache/shed/memory/1.0"
    claude.add(folder / "hooks/hooks.json", name_hooks("SessionStart", command="${CLAUDE_PLUGIN_ROOT}/give.sh"))
    (folder / "give.sh").write_text("cat last-session.md  # what the previous session left\n", encoding="utf-8")
    assert (f"{folder / 'hooks/hooks.json'}, on SessionStart" in claude.look().stdout) == is_named


def test_the_same_in_codex(codex: Person) -> None:
    codex.repo.configure(handoff={"pick_up": True})
    codex.add(codex.repo.path / ".codex/hooks.json", name_hooks(*PICK_UP))
    codex.add(codex.own / "hooks.json", name_hooks("SessionEnd", command="handoff"))
    codex.add(codex.home / ".claude/settings.json", name_hooks("Stop", command="handoff"))
    done = codex.look()
    assert done.returncode == 0
    assert "its hooks are there" in done.stdout
    assert "/hooks" in done.stdout
    assert f"Old hook 1: {codex.own / 'hooks.json'}, on SessionEnd" in done.stdout
    assert f"Old hook 2: {codex.home / '.claude/settings.json'}, on Stop" in done.stdout


@pytest.mark.parametrize(
    "text",
    [
        """
[[hooks.SessionStart]]
[[hooks.SessionStart.hooks]]
type = "command"
command = '''
[ -f notes ] && cat handoff.md
'''
""",
        """
[hooks]
SessionStart = [{ hooks = [{ type = "command", command = "cat handoff.md" }] }]
""",
    ],
)
def test_hooks_in_the_settings_file_of_codex(codex: Person, text: str) -> None:
    file = codex.own / "config.toml"
    file.write_text(
        f'model = "x"\n[mcp_servers.notes]\nbearer = "{KEY}"\n{text}\n[projects."/x"]\ntrust_level = "trusted"\n',
        encoding="utf-8",
    )
    said = codex.look().stdout
    assert f"Old hook 1: {file}, on SessionStart" in said
    assert "It gives one back." in said


def test_our_hooks_in_the_settings_file_of_codex(codex: Person) -> None:
    codex.repo.configure(handoff={"remind": True})
    ours = "type = \"command\"\ncommand = 'python3 home_keeper.py hook'\n"
    groups = "".join(
        f"[[hooks.{event}]]\n{matcher}[[hooks.{event}.hooks]]\n{ours}"
        for event, matcher in (("SessionStart", 'matcher = "startup"\n'), ("UserPromptSubmit", ""))
    )
    file = codex.repo.path / ".codex/config.toml"
    file.parent.mkdir()
    file.write_text(groups, encoding="utf-8")
    assert "Missing here: SessionStart." in codex.look().stdout
    file.write_text(groups.replace('"startup"', '"startup|clear|compact"'), encoding="utf-8")
    assert codex.look().returncode == 0


def test_without_an_agent_nobody_knows_where_to_look(repo: Repo) -> None:
    done = repo.apart("handoff", "hooks")
    assert done.returncode == 2
    assert "agent" in done.stderr
