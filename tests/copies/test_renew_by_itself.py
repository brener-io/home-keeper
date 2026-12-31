"""
A copy in a project that is renewed when a session starts, from the skills on that computer.
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

import pytest
from before_the_split import COPY
from conftest import Repo
from newer import install_from, make_version, read_now
from programs import LIMIT, NEEDS_LINKS, NEEDS_READ_ONLY, wait_for
from windows import Window
from with_skills import (
    IN_THE_PROJECT,
    SILENT,
    check_nothing_happens,
    install_in_claude,
    put_skills,
    read_version,
    start,
    switch,
)


def test_a_newer_version_among_the_skills_renews_the_copy_and_one_line_says_so(shop: Repo) -> None:
    put_skills(shop, 1012)
    before = shop.run("git", "log", "--oneline").stdout
    told = start(shop)
    assert read_version(shop) == 1012
    (line,) = told["person"].splitlines()
    assert "is version 1012 now" in line
    assert f"It was version {read_now()}." in line
    assert "The change is there to commit." in line
    assert line.removeprefix("home-keeper: ") in told["agent"]
    assert "only when the person asks" in told["agent"]
    assert shop.run("git", "log", "--oneline").stdout == before
    assert shop.run("git", "diff", "--cached", "--name-only").stdout == ""
    assert not list((shop.path / IN_THE_PROJECT).rglob("__pycache__"))
    assert start(shop) == SILENT


# When it does nothing


def test_it_is_off_until_somebody_switches_it_on(shop: Repo) -> None:
    put_skills(shop)
    shop.configure(setup={"done": True})
    check_nothing_happens(shop)
    switch(shop, on=False)
    check_nothing_happens(shop)
    shop.configure(mode="off", setup={"done": True, "renew_copy": True})
    check_nothing_happens(shop)


def test_without_skills_or_a_newer_version_it_says_nothing(shop: Repo) -> None:
    check_nothing_happens(shop)
    put_skills(shop, read_now())
    check_nothing_happens(shop)
    install_from(shop, make_version(shop, 1013))
    put_skills(shop, 1012)
    check_nothing_happens(shop)


WITHOUT_A_VERSION = b"open(f'{__file__}.ran', 'w').close()\n"  # it leaves a mark, because it says nothing


@pytest.mark.parametrize("content", [b"\xff\xfe\x00 no text", WITHOUT_A_VERSION, b"VERSION = twelve\n"])
def test_a_start_file_that_is_no_script_or_has_no_version_is_never_run(shop: Repo, content: bytes) -> None:
    start_file = put_skills(shop)
    start_file.write_bytes(content)
    promise = shop.path / IN_THE_PROJECT / "home-repair/keeper/copied.json"
    assert not promise.exists()
    check_nothing_happens(shop)
    assert not start_file.with_name(f"{start_file.name}.ran").exists()


@pytest.mark.parametrize("source", ["resume", "compact"])
def test_a_session_that_goes_on_renews_nothing(shop: Repo, source: str) -> None:
    put_skills(shop)
    check_nothing_happens(shop, source)


def test_a_session_after_clear_is_a_new_one(shop: Repo) -> None:
    put_skills(shop)
    start(shop, "clear")
    assert read_version(shop) == 1012


def test_a_helper_or_an_agent_that_an_agent_started_renews_nothing(shop: Repo) -> None:
    put_skills(shop)
    check_nothing_happens(shop, agent_id="h1")
    event = shop.describe("SessionStart", {"session_id": "a1", "source": "startup"})
    done = shop.run(sys.executable, COPY, "hook", stdin=event, env={"CODEX_THREAD_ID": "s1"})
    assert (done.returncode, done.stdout) == (0, "")
    assert read_version(shop) == read_now()


@pytest.mark.parametrize("parts", [["home_keeper.py", "keeper"], ["keeper"], ["."]])
@NEEDS_LINKS
def test_a_link_to_another_copy_is_left_alone(shop: Repo, parts: list[str]) -> None:
    """
    As in home-keeper's own project.
    """
    put_skills(shop)
    elsewhere = shop.path.parent / "elsewhere"
    elsewhere.mkdir()
    for part in parts:
        path = shop.path / ".home-keeper" / part
        path.rename(elsewhere / path.name)
        path.symlink_to(elsewhere / path.name)
    check_nothing_happens(shop)


# While something is half done in Git


def make_two_sides(repo: Repo) -> None:
    repo.write("AGENTS.md", "one\n")
    repo.commit()
    repo.git("switch", "-q", "-c", "side")
    repo.write("AGENTS.md", "two\n")
    repo.commit()
    repo.git("switch", "-q", "main")
    repo.write("AGENTS.md", "three\n")
    repo.commit()


@pytest.mark.parametrize("step", ["merge", "rebase", "cherry-pick"])
def test_while_a_merge_or_the_like_is_half_done_it_waits(shop: Repo, step: str) -> None:
    make_two_sides(shop)
    assert shop.run("git", step, "side").returncode != 0
    put_skills(shop)
    check_nothing_happens(shop)
    shop.git(step, "--abort")
    start(shop)
    assert read_version(shop) == 1012


# When it may not, or can't


def change(repo: Repo, module: str) -> None:
    with (repo.path / f".home-keeper/keeper/{module}").open("a", encoding="utf-8") as file:
        file.write("# mine\n")


def test_a_copy_that_somebody_changed_stays_and_the_person_is_asked_once(shop: Repo) -> None:
    newer = put_skills(shop, 1012)
    change(shop, "note_files/rules.py")
    told = start(shop)
    assert read_version(shop) == read_now()
    assert "# mine" in (shop.path / ".home-keeper/keeper/note_files/rules.py").read_text(encoding="utf-8")
    (line,) = told["person"].splitlines()
    assert "version 1012 came with the skills. May it take the place of the copy here?" in line
    assert ".home-keeper/keeper/note_files/rules.py" in line
    assert str(newer) in told["agent"]
    assert f"renew {shop.path} --replace-changed" in told["agent"]
    assert start(shop) == SILENT


def test_it_asks_again_about_another_change_or_a_newer_version(shop: Repo) -> None:
    put_skills(shop, 1012)
    change(shop, "note_files/rules.py")
    start(shop)
    change(shop, "paths.py")
    assert "paths.py" in start(shop)["person"]
    assert start(shop) == SILENT
    put_skills(shop, 1013)
    assert "version 1013" in start(shop)["person"]


def find_told(pattern: str, told: str) -> str:
    """
    What stands at the end of a line in the text for the agent, after these words.
    """
    (found,) = re.findall(rf"{pattern}: (.+)$", told, re.MULTILINE)
    return found


def test_the_command_that_the_agent_gets_does_what_it_says(shop: Repo) -> None:
    put_skills(shop, 1012)
    change(shop, "note_files/rules.py")
    told = start(shop)["agent"]
    command = find_told("yes to losing exactly that", told)
    done = shop.run_line(f"{find_told('the start is', told)} {command}")
    assert done.returncode == 0, done.stderr
    assert read_version(shop) == 1012


def test_a_newer_version_that_does_not_work_here_leaves_the_old_one(shop: Repo) -> None:
    start_file = put_skills(shop, 1012)
    (start_file.parent / "keeper/copies/version.py").write_text("half a mod(", encoding="utf-8")
    told = start(shop)
    (line,) = told["person"].splitlines()
    assert "version 1012 came with the skills, but the copy here stays as it is:" in line
    assert read_version(shop) == read_now()
    assert start(shop) == SILENT
    put_skills(shop, 1012)
    assert "is version 1012 now" in start(shop)["person"]


def answer_with(repo: Repo, code: str) -> None:
    """
    A newer version that does only this when it is asked to renew the copy.
    """
    put_skills(repo, 1012).write_text(f"VERSION = 1012\n{code}\n", encoding="utf-8")


def test_a_newer_version_that_breaks_is_no_question(shop: Repo) -> None:
    """
    Python ends with 1 too when a program breaks, so only what it says tells that the person has to say yes.
    """
    answer_with(shop, "raise KeyError('oven')")
    line = start(shop)["person"]
    assert "stays as it is: KeyError: 'oven'" in line
    assert "May it" not in line


def test_a_copy_that_only_the_newer_version_sees_as_a_link_is_left_in_silence(shop: Repo) -> None:
    answer_with(shop, "print('It is a link in Git, so it is no copy.')")
    check_nothing_happens(shop)


@NEEDS_READ_ONLY
def test_a_folder_that_cannot_be_written_leaves_the_old_one(shop: Repo) -> None:
    put_skills(shop, 1012)
    start(shop, "resume")  # so that its work folder is there
    home = shop.path / ".home-keeper"
    home.chmod(0o555)
    try:
        line = start(shop)["person"]
    finally:
        home.chmod(0o755)
    assert "stays as it is" in line
    assert read_version(shop) == read_now()


def wait_only(repo: Repo, seconds: int) -> None:
    module = repo.path / ".home-keeper/keeper/copies/renew_at_start.py"
    text = module.read_text(encoding="utf-8")
    shorter, times = re.subn(r"^SECONDS = \d+", f"SECONDS = {seconds}", text, flags=re.MULTILINE)
    assert times == 1
    module.write_text(shorter, encoding="utf-8")


# Beside the project: writes down that it was started, and is done once the test has made "go".
SLOW = """
import pathlib, sys, time
beside = pathlib.Path(sys.argv[2]).parent
with (beside / "started").open("a") as file:
    file.write("once\\n")
until = time.monotonic() + 60
while not (beside / "go").exists() and time.monotonic() < until:
    time.sleep(0.01)
print("x")
(beside / "done").touch()
"""


def test_one_that_takes_long_goes_on_alone(shop: Repo) -> None:
    answer_with(shop, SLOW)
    wait_only(shop, 1)
    assert "takes longer than 1 second" in start(shop)["person"]
    beside = shop.path.parent
    assert not (beside / "done").exists()
    (beside / "go").touch()
    wait_for(beside / "done")


def test_one_that_took_too_long_is_not_waited_for_again(shop: Repo) -> None:
    answer_with(shop, SLOW)
    wait_only(shop, 1)
    assert "isn't tried again by itself" in start(shop)["person"]
    beside = shop.path.parent
    (beside / "go").touch()
    wait_for(beside / "done")
    wait_only(shop, LIMIT)  # so that a second one would be done, and written down, before the session goes on
    assert start(shop) == SILENT
    assert (beside / "started").read_text(encoding="utf-8").splitlines() == ["once"]
    put_skills(shop, 1013)
    assert "version 1013 came with the skills. May it" in start(shop)["person"]


def test_when_the_highest_version_does_not_work_a_lower_one_is_put_in(shop: Repo) -> None:
    broken = put_skills(shop, 1014, "../home/.claude/skills")
    (broken.parent / "keeper/copies/version.py").unlink()
    put_skills(shop, 1012)
    assert "is version 1012 now" in start(shop)["person"]
    assert "version 1014 came with the skills, but the copy here stays" in start(shop)["person"]
    assert start(shop) == SILENT
    assert read_version(shop) == 1012


def test_a_question_about_the_highest_version_is_not_answered_with_a_lower_one(shop: Repo) -> None:
    put_skills(shop, 1014, "../home/.claude/skills")
    put_skills(shop, 1012)
    change(shop, "note_files/rules.py")
    assert "version 1014 came with the skills. May it" in start(shop)["person"]
    assert start(shop) == SILENT


@NEEDS_READ_ONLY
def test_a_failure_before_it_starts_is_said_once(shop: Repo) -> None:
    put_skills(shop, 1012)
    start(shop, "resume")
    turn = shop.path / ".home-keeper/work/renewing-by-itself"
    turn.touch(0o444)
    turn.chmod(0o444)
    assert "stays as it is" in start(shop)["person"]
    assert start(shop) == SILENT


@pytest.mark.skipif(os.name == "nt", reason="Windows doesn't say that a program was stopped")
def test_one_that_is_killed_is_told_as_that(shop: Repo) -> None:
    answer_with(shop, "import os\nos.kill(os.getpid(), 9)")
    assert "something stopped it halfway" in start(shop)["person"]


@pytest.mark.parametrize("text", ["", "[]", '"an older shape"', '{"said": 3, "slow": []}'])
def test_a_memory_that_is_damaged_stops_nothing(shop: Repo, text: str) -> None:
    put_skills(shop, 1012)
    shop.write(".home-keeper/work/renewal.json", text)
    assert "is version 1012 now" in start(shop)["person"]


def test_one_that_was_stopped_right_between_two_steps_is_finished(shop: Repo) -> None:
    newer = put_skills(shop, 1012)
    assert shop.run(sys.executable, str(newer), "renew", ".").returncode == 0
    waiting = shop.path / ".home-keeper/next"
    waiting.mkdir()
    (shop.path / ".home-keeper/keeper").rename(waiting / "keeper")
    assert "stays as it is" not in start(shop)["person"]
    assert read_version(shop) == 1012
    assert not waiting.exists()


def test_two_sessions_at_once_renew_it_once(shop: Repo) -> None:
    put_skills(shop)
    with ThreadPoolExecutor() as pool:
        both = list(pool.map(lambda _: start(shop), range(2)))
    assert read_version(shop) == 1012
    assert sorted(bool(told["person"]) for told in both) == [False, True]


# Where the skills are


def test_claude_codes_list_decides_and_not_what_is_left_in_its_folder(shop: Repo) -> None:
    install_in_claude(shop, 1012, 1014, listed=1012)
    assert "is version 1012 now" in start(shop)["person"]


def test_a_plugin_that_was_removed_from_claude_code_is_left_alone(shop: Repo) -> None:
    install_in_claude(shop, 1012)
    check_nothing_happens(shop)


def test_a_plugin_that_is_switched_off_for_this_project_is_left_alone(shop: Repo) -> None:
    install_in_claude(shop, 1012, listed=1012)
    person = {"enabledPlugins": {"home-keeper@home-keeper": True}}
    (shop.path / "../home/.claude/settings.json").write_text(json.dumps(person), encoding="utf-8")
    off = {"enabledPlugins": {"home-keeper@home-keeper": False}}
    shop.write(".claude/settings.local.json", json.dumps(off))
    check_nothing_happens(shop)
    shop.write(".claude/settings.local.json", "{}")
    assert "is version 1012 now" in start(shop)["person"]


def test_a_plugin_that_was_installed_for_another_project_is_left_alone(shop: Repo) -> None:
    install_in_claude(shop, 1012, listed=1012, scope="local", projectPath=str(shop.path / "../another"))
    check_nothing_happens(shop)
    install_in_claude(shop, 1012, listed=1012, scope="local", projectPath=str(shop.path))
    assert "is version 1012 now" in start(shop)["person"]


def test_of_two_versions_in_codex_the_one_that_it_uses_counts(shop: Repo) -> None:
    cache = "../home/.codex/plugins/cache/home-keeper/home-keeper"
    put_skills(shop, 1014, f"{cache}/1.9.0/skills")
    put_skills(shop, 1012, f"{cache}/1.10.0/skills")
    assert "is version 1012 now" in start(shop)["person"]
    put_skills(shop, 1013, f"{cache}/local/skills")
    assert "is version 1013 now" in start(shop)["person"]


def test_a_plugin_that_is_switched_off_in_codex_is_left_alone(shop: Repo) -> None:
    put_skills(shop, 1012, "../home/.codex/plugins/cache/home-keeper/home-keeper/local/skills")
    (shop.path / "../home/.codex/config.toml").write_text('[plugins."home-keeper@home-keeper"]\nenabled = false\n')
    check_nothing_happens(shop)


@pytest.mark.parametrize("text", ["", "{", "[]", '{"plugins": 3}', '{"plugins": {"home-keeper@x": [{}]}}'])
def test_a_list_that_cannot_be_read_stops_nothing(shop: Repo, text: str) -> None:
    install_in_claude(shop, 1014, listed=1014)
    (shop.path / "../home/.claude/plugins/installed_plugins.json").write_text(text, encoding="utf-8")
    check_nothing_happens(shop)
    put_skills(shop, 1012)
    assert "is version 1012 now" in start(shop)["person"]


@pytest.mark.parametrize(
    "folder",
    [
        ".claude/skills",
        "../home/.claude/skills",
        "../home/.agents/skills",
        "../home/.codex/skills",
        "../home/.codex/plugins/cache/home-keeper/home-keeper/local/skills",
    ],
)
def test_every_other_place_with_skills_is_looked_in(shop: Repo, folder: str) -> None:
    put_skills(shop, 1012, folder)
    assert "is version 1012 now" in start(shop)["person"]


def test_folders_that_were_moved_are_followed(shop: Repo) -> None:
    shop.env.update(CLAUDE_CONFIG_DIR=str(shop.path / "../moved"), CODEX_HOME=str(shop.path / "../codex"))
    install_in_claude(shop, 1012, listed=1012, folder="../moved")
    assert "is version 1012 now" in start(shop)["person"]
    put_skills(shop, 1013, "../codex/skills")
    assert "is version 1013 now" in start(shop)["person"]
    install_in_claude(shop, 1014, listed=1014, folder="../third/x")
    shop.env["CLAUDE_CODE_PLUGIN_CACHE_DIR"] = str(shop.path / "../third/x/plugins")
    assert "is version 1014 now" in start(shop)["person"]


def test_the_newest_of_all_of_them_counts(shop: Repo) -> None:
    put_skills(shop, 1012)
    install_in_claude(shop, 1014, listed=1014)
    put_skills(shop, 1013, "../home/.codex/skills")
    assert "is version 1014 now" in start(shop)["person"]


def test_a_copy_that_is_deleted_meanwhile_stays_away_and_nothing_is_said(shop: Repo) -> None:
    start_file = put_skills(shop, 1012)
    text = start_file.read_text(encoding="utf-8")
    delete = "import shutil, sys\nshutil.rmtree(sys.argv[2] + '/.home-keeper')\n"
    start_file.write_text(text.replace("HERE =", f"{delete}HERE =", 1), encoding="utf-8")
    assert start(shop) == SILENT
    assert not (shop.path / ".home-keeper").exists()


# With what else a session starts with


@pytest.fixture
def window(shop: Repo) -> Iterator[Window]:
    shop.configure(handoff={"pick_up": True}, setup={"done": True, "renew_copy": True})
    opened = Window(shop)
    yield opened
    opened.close()


def test_a_handoff_is_still_picked_up_at_the_same_start(window: Window) -> None:
    window.start("s1")
    window.save("Bread", "Bake the bread.")
    put_skills(window.repo)
    told = window.clear("s2")
    assert "Bake the bread." in told.agent
    assert "is version 1012 now" in told.agent
    first, second = told.person.splitlines()
    assert "is version 1012 now" in first
    assert "Bread" in second


def test_a_handoff_that_fills_the_room_arrives_whole(window: Window) -> None:
    window.start("s1")
    window.save("Bread", f"{'bake ' * 1870}the end")
    put_skills(window.repo)
    told = window.clear("s2")
    assert "the end" in told.agent
    assert len(told.agent.encode()) <= 10_000
    assert "is version 1012 now" in told.person


@NEEDS_READ_ONLY
def test_a_pick_up_that_fails_takes_nothing_from_that_line(window: Window) -> None:
    window.start("s1")
    window.save("Bread")
    put_skills(window.repo)
    folder = window.repo.path / ".home-keeper/work/programs"
    folder.chmod(0o555)
    try:
        told = window.clear("s2")
    finally:
        folder.chmod(0o755)
    first, second = told.person.splitlines()
    assert "is version 1012 now" in first
    assert "no handoff could be picked up" in second
    assert "is version 1012 now" in told.agent
