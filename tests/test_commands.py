from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest
from conftest import CONFIG, ROOT, Repo
from programs import NEEDS_LINKS, NEEDS_LONG_PATHS, NEEDS_READ_ONLY

TOO_LONG = "word " * 11

# Modes


def test_warn_mode_reports_but_lets_the_commit_through(repo: Repo) -> None:
    repo.configure(mode="warn")
    repo.write("STATUS.md", TOO_LONG)
    done = repo.check_staged()
    assert done.returncode == 0
    assert "STATUS.md" in done.stdout


def test_off_says_nothing(repo: Repo) -> None:
    repo.configure(mode="off")
    repo.write("STATUS.md", TOO_LONG)
    done = repo.check_staged()
    assert (done.returncode, done.stdout) == (0, "")


def test_a_full_check_lists_old_problems_without_failing(repo: Repo) -> None:
    repo.write("STATUS.md", TOO_LONG)
    repo.write("IDEAS.md", "x")
    repo.commit()
    done = repo.keeper("check")
    assert done.returncode == 0
    assert "STATUS.md" in done.stdout
    assert "IDEAS.md" in done.stdout


def test_a_commit_that_makes_nothing_worse_is_quiet(repo: Repo) -> None:
    repo.write("STATUS.md", TOO_LONG)
    repo.commit()
    done = repo.check_staged()
    assert (done.returncode, done.stdout) == (0, "")


def test_a_full_check_sees_files_not_yet_added(repo: Repo) -> None:
    repo.write("STATUS.md", TOO_LONG)
    done = repo.keeper("check")
    assert done.returncode == 1
    assert "STATUS.md" in done.stdout


def test_a_clean_check_says_how_many_files_it_read(repo: Repo) -> None:
    repo.write("STATUS.md", "x")
    repo.write("README.md", "x")
    assert "2 files" in repo.keeper("check").stdout


# Settings


WRONG_SETTINGS = [
    ("{", "the settings are not valid JSON: Expecting property name"),
    ("[]", "the settings must be one JSON object"),
    ('{"colour": 1}', "unknown setting colour"),
    ('{"mode": "loud"}', "mode must be one of off, warn, block"),
    ('{"limits": {"AGENTS.md": "few"}}', "limits must give each file a whole number of words"),
    ('{"ignore": "vendor"}', "ignore must be a list"),
    ('{"root_allow": "README.md"}', "root_allow must be a list"),
    ('{"working_files": "STATUS.md"}', "working_files must be a list"),
    ('{"fine_files": {"NOTES.md": "yes"}}', "fine_files must give each file Git's id of its text"),
    (
        '{"try_out": {"notes": {"NOTES.md": "yes"}}}',
        "try_out must hold Git's ids of the starting commit and of each note",
    ),
    ('{"try_out": {"starting_commit": "main"}}', "try_out must hold Git's ids of the starting commit and of each note"),
    ('{"try_out": {"notes": ["NOTES.md"]}}', "try_out.notes must be an object"),
    ('{"working_files": ["CLAUDE.md"]}', "working_files can't hold rules for agents (CLAUDE.md)"),
    ('{"sweep": true}', "ask_again_at_percent and keep_cleaned_days"),  # the longest of all
    ('{"sweep": {"after_replies": true}}', "unknown setting sweep.after_replies"),
    ('{"sweep": {"model": "best"}}', "sweep.model must name the tool and then the model, such as"),
    ('{"handoff": {"pick_up": "yes"}}', "handoff.pick_up must be true or false"),
    ('{"setup": {"skill_sets": "spec-kit"}}', "setup.skill_sets must be a list"),
    ('{"review": {"after_days": -1}}', "review.after_days must be 0 or more"),
]


@pytest.mark.parametrize(("settings", "said"), WRONG_SETTINGS)
def test_a_broken_settings_file_stops_with_a_clear_message(repo: Repo, settings: str, said: str) -> None:
    repo.write(".home-keeper/config.json", settings)
    repo.write("STATUS.md", TOO_LONG)
    done = repo.keeper("check")
    assert done.returncode == 2
    assert said in done.stderr
    assert "config.json" in done.stderr
    assert "Traceback" not in done.stderr


@NEEDS_LONG_PATHS
@pytest.mark.parametrize(("settings", "said"), WRONG_SETTINGS)
def test_what_is_wrong_with_the_settings_is_said_in_a_folder_with_a_long_path(
    tmp_path: Path, settings: str, said: str
) -> None:
    """
    A hook has room for one short line, and in a terminal the person also reads which file it is.
    """
    deep = tmp_path.resolve() / ("a-folder-with-a-long-name-" * 9) / "repo"
    deep.mkdir(parents=True)
    repo = Repo(deep)
    repo.git("init", "-q", "-b", "main")
    repo.write(".home-keeper/config.json", settings)
    assert said in repo.tell_apart("SessionStart", session_id="s1", source="startup")["systemMessage"]
    told = repo.keeper("check").stderr
    assert said in told
    assert str(deep / ".home-keeper/config.json") in told


def test_a_glossary_may_sit_in_the_root_unless_the_settings_say_otherwise(bare_repo: Repo) -> None:
    bare_repo.write(".home-keeper/config.json", json.dumps({"mode": "block"}))
    bare_repo.write("GLOSSARY.md", "x")
    bare_repo.write("IDEAS.md", "x")
    done = bare_repo.check_staged()
    assert done.returncode == 1
    assert "IDEAS.md" in done.stdout
    assert "GLOSSARY.md" not in done.stdout


def test_a_repo_without_settings_says_how_to_add_them(bare_repo: Repo) -> None:
    done = bare_repo.keeper("check")
    assert done.returncode == 2
    assert "install" in done.stderr


# The save hook


@pytest.mark.parametrize(("path", "text"), [("STATUS.md", TOO_LONG), ("IDEAS.md", "x")])
def test_the_agent_is_told_about_the_file_it_just_saved(repo: Repo, path: str, text: str) -> None:
    repo.write(path, text)
    done = repo.save_event(path)
    assert done.returncode == 0  # a save is never blocked, even in block mode
    assert path in json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"]


@pytest.mark.parametrize("path", ["README.md", "code.py", "gone.md"])
def test_the_hook_is_quiet_about_everything_else(repo: Repo, path: str) -> None:
    repo.write("STATUS.md", TOO_LONG)
    repo.write("README.md", "x")
    repo.write("code.py", "x")
    done = repo.save_event(path)
    assert (done.returncode, done.stdout) == (0, "")


def test_the_hook_is_quiet_in_a_repo_that_does_not_use_it(bare_repo: Repo) -> None:
    bare_repo.write("STATUS.md", TOO_LONG)
    done = bare_repo.save_event("STATUS.md")
    assert (done.returncode, done.stdout) == (0, "")


def test_the_hook_is_quiet_outside_any_repo(repo: Repo) -> None:
    repo.write("../loose.md", "x")
    done = repo.save_event("../loose.md")
    assert (done.returncode, done.stdout) == (0, "")


# Install


def test_install_starts_in_warn_mode_and_commits_still_work(bare_repo: Repo) -> None:
    assert bare_repo.keeper("install", ".").returncode == 0
    bare_repo.write("STATUS.md", "word " * 5000)
    done = bare_repo.try_commit()
    assert done.returncode == 0
    assert "STATUS.md" in done.stdout + done.stderr


def test_block_mode_stops_the_commit(bare_repo: Repo) -> None:
    bare_repo.keeper("install", ".")
    bare_repo.configure()
    bare_repo.write("STATUS.md", TOO_LONG)
    done = bare_repo.try_commit()
    assert done.returncode == 1
    assert "STATUS.md" in done.stdout + done.stderr


def test_block_mode_works_from_a_linked_worktree(bare_repo: Repo) -> None:
    bare_repo.keeper("install", ".")
    bare_repo.configure()
    bare_repo.write("STATUS.md", "x")
    bare_repo.commit()
    bare_repo.git("worktree", "add", "-q", "../tree", "-b", "side")
    bare_repo.write("../tree/STATUS.md", TOO_LONG)
    assert bare_repo.run("git", "-C", "../tree", "commit", "-qam", "x").returncode == 1


def test_installing_without_hooks_copies_the_script_and_settings_and_touches_no_hook(bare_repo: Repo) -> None:
    bare_repo.write("AGENTS.md", "# Rules\n")
    bare_repo.write(".git/hooks/pre-push", "#!/bin/sh\necho mine\n")
    bare_repo.write(".claude/settings.json", '{"hooks": {}}\n')
    bare_repo.write(".codex/hooks.json", "{}\n")
    folders = [bare_repo.path / name for name in (".git/hooks", ".claude", ".codex")]
    first = [{file: file.read_bytes() for file in folder.iterdir()} for folder in folders]
    done = bare_repo.keeper("install", ".", "--without-hooks")
    assert (done.returncode, done.stderr) == (0, "")
    assert [{file: file.read_bytes() for file in folder.iterdir()} for folder in folders] == first
    assert "No hook was added" in done.stdout
    assert "Leave out personal details" in (bare_repo.path / "AGENTS.md").read_text(encoding="utf-8")
    assert bare_repo.run(sys.executable, ".home-keeper/home_keeper.py", "check").returncode == 0
    bare_repo.keeper("install", ".")  # which adds what was left out
    assert (bare_repo.path / ".git/hooks/pre-commit").exists()


def test_the_page_and_the_chapter_that_install_names_are_there(bare_repo: Repo) -> None:
    printed = bare_repo.keeper("install", ".").stdout
    named = re.search(
        r"see '([^']+)' in home-keeper's guide: https://github\.com/[^/]+/home-keeper/blob/main/(\S+)", printed
    )
    assert named, printed
    chapter, page = named.groups()
    path, _, heading = page.partition("#")
    assert heading == chapter.lower().replace(" ", "-")
    assert re.search(rf"^#+ {chapter}$", (ROOT / path).read_text(encoding="utf-8"), re.MULTILINE)


def test_installing_again_keeps_your_settings(bare_repo: Repo) -> None:
    bare_repo.keeper("install", ".")
    bare_repo.configure(limits={"STATUS.md": 3})
    bare_repo.keeper("install", ".")
    config = json.loads((bare_repo.path / ".home-keeper/config.json").read_text(encoding="utf-8"))
    assert config["limits"] == {"STATUS.md": 3}


def test_install_leaves_someone_elses_commit_hook_alone(bare_repo: Repo) -> None:
    bare_repo.write(".git/hooks/pre-commit", "#!/bin/sh\necho mine\n")
    done = bare_repo.keeper("install", ".")
    assert (bare_repo.path / ".git/hooks/pre-commit").read_text(encoding="utf-8") == "#!/bin/sh\necho mine\n"
    assert "already has a pre-commit hook" in done.stdout


def test_install_asks_agents_to_keep_private_things_out(bare_repo: Repo) -> None:
    bare_repo.write("AGENTS.md", "# Rules\n\n- Be kind.")  # no newline at the end
    bare_repo.write("CLAUDE.md", "@AGENTS.md\n")
    bare_repo.keeper("install", ".")
    text = (bare_repo.path / "AGENTS.md").read_text(encoding="utf-8")
    assert text.startswith("# Rules\n\n- Be kind.\n\n")
    assert "Leave out personal details and other projects" in text
    assert (bare_repo.path / "CLAUDE.md").read_text(encoding="utf-8") == "@AGENTS.md\n"


def test_a_repo_with_only_claude_md_gets_the_line_there(bare_repo: Repo) -> None:
    bare_repo.write("CLAUDE.md", "# Rules\n")
    done = bare_repo.keeper("install", ".")
    text = (bare_repo.path / "CLAUDE.md").read_text(encoding="utf-8")
    assert text.startswith("# Rules\n\nOnly write down")  # one blank line between, not two
    assert not (bare_repo.path / "AGENTS.md").exists()
    assert "CLAUDE.md" in done.stdout


def test_a_repo_with_no_agent_file_is_told_the_line_to_add(bare_repo: Repo) -> None:
    done = bare_repo.keeper("install", ".")
    assert "Leave out personal details" in done.stdout
    assert not (bare_repo.path / "AGENTS.md").exists()


def test_installing_again_does_not_bring_back_a_line_you_removed(bare_repo: Repo) -> None:
    bare_repo.write("AGENTS.md", "# Rules\n")
    bare_repo.keeper("install", ".")
    bare_repo.write("AGENTS.md", "# Rules\n")
    bare_repo.keeper("install", ".")
    assert (bare_repo.path / "AGENTS.md").read_text(encoding="utf-8") == "# Rules\n"


def test_updating_keeps_a_commit_hook_you_added_the_check_to(bare_repo: Repo) -> None:
    mine = "#!/bin/sh\n# home-keeper\npython3 .home-keeper/home_keeper.py check --staged || exit 1\nnpm test\n"
    bare_repo.write(".git/hooks/pre-commit", mine)
    bare_repo.keeper("install", ".")
    assert (bare_repo.path / ".git/hooks/pre-commit").read_text(encoding="utf-8") == mine


def test_the_line_for_your_own_hook_lets_a_branch_without_home_keeper_commit(bare_repo: Repo) -> None:
    bare_repo.write(".git/hooks/pre-commit", "#!/bin/sh\n")
    done = bare_repo.keeper("install", ".")
    line = next(line for line in done.stdout.splitlines() if "check --staged" in line)
    bare_repo.git("clean", "-fdq")
    assert bare_repo.run_line(line).returncode == 0


def test_the_line_for_your_own_hook_stops_a_bad_commit(bare_repo: Repo) -> None:
    bare_repo.write(".git/hooks/pre-commit", "#!/bin/sh\n")
    done = bare_repo.keeper("install", ".")
    line = next(line for line in done.stdout.splitlines() if "check --staged" in line)
    bare_repo.configure()
    bare_repo.write("STATUS.md", TOO_LONG)
    bare_repo.git("add", "-A")
    assert bare_repo.run_line(line).returncode == 1


def test_install_never_pushes_agents_md_over_its_limit(bare_repo: Repo) -> None:
    bare_repo.write("AGENTS.md", "word " * 795)
    done = bare_repo.keeper("install", ".")
    assert (bare_repo.path / "AGENTS.md").read_text(encoding="utf-8") == "word " * 795
    assert "Leave out personal details" in done.stdout


def test_setting_up_from_scratch_again_does_not_repeat_the_line(bare_repo: Repo) -> None:
    bare_repo.write("AGENTS.md", "# Rules\n")
    bare_repo.keeper("install", ".")
    (bare_repo.path / ".home-keeper/config.json").unlink()
    bare_repo.keeper("install", ".")
    assert (bare_repo.path / "AGENTS.md").read_text(encoding="utf-8").count("Leave out personal details") == 1


@NEEDS_LINKS
def test_an_agents_md_kept_outside_the_repo_is_not_edited(bare_repo: Repo) -> None:
    bare_repo.write("../shared.md", "# Shared\n")
    (bare_repo.path / "AGENTS.md").symlink_to("../shared.md")
    done = bare_repo.keeper("install", ".")
    assert (bare_repo.path / "../shared.md").read_text(encoding="utf-8") == "# Shared\n"
    assert "Leave out personal details" in done.stdout


@NEEDS_READ_ONLY
def test_a_read_only_agents_md_does_not_stop_the_install(bare_repo: Repo) -> None:
    bare_repo.write("AGENTS.md", "# Rules\n")
    (bare_repo.path / "AGENTS.md").chmod(0o444)
    done = bare_repo.keeper("install", ".")
    assert done.returncode == 0
    assert "Leave out personal details" in done.stdout
    assert (bare_repo.path / ".git/hooks/pre-commit").exists()


@NEEDS_LINKS
def test_a_file_that_is_only_a_link_is_judged_once(repo: Repo) -> None:
    repo.write("AGENTS.md", TOO_LONG)
    (repo.path / "CLAUDE.md").symlink_to("AGENTS.md")
    repo.configure(limits={"AGENTS.md": 10, "CLAUDE.md": 10}, root_allow=["AGENTS.md", "CLAUDE.md"])
    repo.commit()
    done = repo.keeper("check")
    assert done.returncode == 0
    assert "CLAUDE.md is" not in done.stdout


# Switches


def test_rules_on_commit_can_be_switched_off_alone(repo: Repo) -> None:
    repo.configure(rules={"on_commit": False})
    repo.write("STATUS.md", TOO_LONG)
    done = repo.check_staged()
    assert (done.returncode, done.stdout) == (0, "")
    assert "STATUS.md" in repo.save_event("STATUS.md").stdout
    assert "STATUS.md" in repo.keeper("check").stdout  # asking for a check still works


def test_rules_on_save_can_be_switched_off_alone(repo: Repo) -> None:
    repo.configure(rules={"on_save": False})
    repo.write("STATUS.md", TOO_LONG)
    done = repo.save_event("STATUS.md")
    assert (done.returncode, done.stdout) == (0, "")
    assert repo.check_staged().returncode == 1


def test_an_unknown_setting_inside_a_group_is_named(repo: Repo) -> None:
    repo.configure(rules={"on_comit": False})
    done = repo.keeper("check")
    assert done.returncode == 2
    assert "unknown setting rules.on_comit" in done.stderr


def test_the_settings_can_say_that_setup_was_done_and_for_which_skill_sets(repo: Repo) -> None:
    repo.configure(setup={"done": True, "skill_sets": ["spec-kit"]})
    assert repo.keeper("check").returncode == 0


# Exceptions


@pytest.mark.parametrize("mode", ["warn", "block"])
def test_a_commit_that_adds_an_exception_names_it_in_one_line(repo: Repo, mode: str) -> None:
    repo.configure(mode=mode)
    repo.commit()
    repo.configure(mode=mode, root_allow=[*CONFIG["root_allow"], "IDEAS.md"], ignore=["vendor/*", "drafts/*"])
    done = repo.check_staged()
    assert done.returncode == 0  # it is said, never refused
    assert len(done.stdout.splitlines()) == 1
    assert "IDEAS.md" in done.stdout
    assert "drafts/*" in done.stdout
    assert "vendor/*" not in done.stdout


@pytest.mark.parametrize(
    ("change", "said"),
    [
        ({"limits": {"AGENTS.md": 10, "STATUS.md": 99}}, "STATUS.md may have 99 words, was 10"),
        ({"limits": {"AGENTS.md": 10}}, "STATUS.md has no limit, was 10"),
        ({"limits": {"*.md": 99, "AGENTS.md": 10, "STATUS.md": 10}}, "STATUS.md may have 99 words, was 10"),
        ({"mode": "warn"}, "mode is warn, was block"),
        ({"mode": "off"}, "mode is off, was block"),
        ({"rules": {"on_save": False}}, "rules.on_save is off"),
        ({"rules": {"on_commit": False}}, "rules.on_commit is off"),
    ],
)
def test_loosening_a_rule_is_an_exception_too(repo: Repo, change: dict[str, object], said: str) -> None:
    repo.commit()
    repo.configure(**change)
    done = repo.check_staged()
    assert done.returncode == 0
    assert said in done.stdout


@pytest.mark.parametrize(
    "change",
    [
        {"limits": {"AGENTS.md": 5, "STATUS.md": 10, "docs/*.md": 50}},
        {"root_allow": ["README.md"], "ignore": []},
        {"ignore": ["vendor/old/*"]},
        {"rules": {"on_save": True, "on_commit": True}, "setup": {"done": True, "skill_sets": ["our own"]}},
    ],
)
def test_making_the_rules_stricter_or_noting_the_setup_is_quiet(repo: Repo, change: dict[str, object]) -> None:
    repo.commit()
    repo.configure(**change)
    done = repo.check_staged()
    assert (done.returncode, done.stdout) == (0, "")


def test_an_exception_already_committed_is_not_repeated(repo: Repo) -> None:
    repo.commit()
    repo.configure(root_allow=[*CONFIG["root_allow"], "IDEAS.md"])
    repo.commit()
    repo.write("IDEAS.md", "x")
    assert repo.check_staged().stdout == ""


def test_an_exception_left_out_of_the_commit_is_still_named(repo: Repo) -> None:
    repo.commit()
    repo.configure(root_allow=[*CONFIG["root_allow"], "IDEAS.md"])
    repo.write("IDEAS.md", "x")
    repo.git("add", "IDEAS.md")
    assert "IDEAS.md may sit in the root folder" in repo.keeper("check", "--staged").stdout


def test_an_exception_staged_and_then_hidden_on_disk_is_still_named(repo: Repo) -> None:
    repo.commit()
    repo.configure(ignore=["vendor/*", "drafts/*"])
    repo.git("add", "-A")
    repo.configure()
    assert "drafts/* is ignored" in repo.keeper("check", "--staged").stdout


def test_broken_settings_in_the_last_commit_can_be_put_right(repo: Repo) -> None:
    repo.write(".home-keeper/config.json", "{")
    repo.commit()
    repo.configure()
    done = repo.check_staged()
    assert (done.returncode, done.stdout, done.stderr) == (0, "", "")


@pytest.mark.parametrize("off", [{"mode": "off"}, {"rules": {"on_save": False, "on_commit": False}}])
def test_exceptions_are_not_named_while_everything_stays_off(repo: Repo, off: dict[str, object]) -> None:
    repo.configure(**off)
    repo.commit()
    repo.configure(**off, ignore=["vendor/*", "drafts/*"])
    assert repo.check_staged().stdout == ""


def test_exceptions_are_named_while_only_the_commit_check_is_off(repo: Repo) -> None:
    repo.configure(rules={"on_commit": False})
    repo.commit()
    repo.configure(rules={"on_commit": False}, ignore=["vendor/*", "drafts/*"])
    assert "drafts/* is ignored" in repo.check_staged().stdout


def test_a_higher_limit_for_one_file_in_a_limited_folder_is_an_exception(repo: Repo) -> None:
    repo.configure(limits={"docs/*.md": 5})
    repo.commit()
    repo.configure(limits={"docs/big.md": 99, "docs/*.md": 5})
    assert "docs/big.md may have 99 words, was 5" in repo.check_staged().stdout


def test_a_limit_with_brackets_in_its_name_is_not_an_exception(repo: Repo) -> None:
    repo.configure(limits={"app/[slug]/notes.md": 50})
    repo.commit()
    repo.write("code.py", "x")
    assert repo.check_staged().stdout == ""


def test_settings_that_become_unreadable_in_git_are_named(repo: Repo) -> None:
    repo.commit()
    repo.write(".home-keeper/config.json", "{")
    repo.git("add", "-A")
    repo.configure()
    assert "can't be read" in repo.keeper("check", "--staged").stdout


def test_settings_taken_out_of_git_are_named(repo: Repo) -> None:
    repo.commit()
    repo.git("rm", "-q", "--cached", ".home-keeper/config.json")
    assert "no longer in git" in repo.keeper("check", "--staged").stdout
