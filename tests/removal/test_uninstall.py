"""
Taking home-keeper out of a project again, so that only what somebody else made is left.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys

import pytest
from conftest import ROOT, SCRIPT, Repo
from newer import install_from_history
from programs import NEEDS_LINKS, NEEDS_READ_ONLY
from windows import Window, add_worktree

SETTINGS = (".claude/settings.json", ".codex/hooks.json")
DING = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "ding"}]}]}, "model": "their-model"}
# The parts of the work folder that may go after the first yes. What is in another one can't be made again.
PASSING_PARTS = {"sessions", "waiting", "private", "read", "reviews", "programs", "try-out"}
A_SKILL = "a skill of home-keeper, which stays. Only if the person asks for that too: npx skills remove"
KEEP_OUT = "Only write down what this project needs. Leave out personal details and other projects, and ask if unsure."
RULES = "# Rules\n\nWrite short sentences.\n"

THEIR_HOOK = '#!/bin/sh\n# checks the spelling\necho "spelling: fine"\n'
# Each commit that gave a Git hook another text, up to when those texts got a module of their own.
FIRST_COMMITS = ("caf91c9", "7613a37", "c183e99", "9315308", "3f1e69c", "0484175", "42bf47b")

Seen = dict[str, object]


def find_commits_with_hooks() -> list[str]:
    keeper = "skills/home-repair/keeper"
    places = (f"{keeper}/git_hooks.py", f"{keeper}/agent_hooks/git_hooks.py")  # where it was first, and where it is now
    asked = ["git", "log", "--format=%h", "--", *places]
    return subprocess.run(asked, cwd=ROOT, capture_output=True, encoding="utf-8", check=True).stdout.split()


@pytest.fixture
def project(bare_repo: Repo) -> Repo:
    """
    A project that doesn't use home-keeper yet, with rules, a hook in each tool and a Git setting of its own.
    """
    home = bare_repo.path.parent / "home"
    home.mkdir()
    bare_repo.set_home(home)
    bare_repo.git("config", "user.nickname", "t")
    bare_repo.write("AGENTS.md", RULES)
    bare_repo.write("docs/plan.md", "Paint the door.\n")
    for file in SETTINGS:
        bare_repo.write(file, json.dumps(DING, indent=2) + "\n")
    bare_repo.commit()
    return bare_repo


def look(repo: Repo) -> Seen:
    """
    Every file, with its mode, and what Git has to say about the project. Settings count by what they mean, because a
    tool may write them in another shape. Git's own notes about its work are left out.
    """
    passing = ("objects", "logs", "index", "HEAD", "refs", "COMMIT_EDITMSG", "worktrees", "ORIG_HEAD")
    seen: Seen = {}
    for path in sorted(repo.path.rglob("*")):
        parts = path.relative_to(repo.path).parts
        if path.is_dir() or (parts[0] == ".git" and parts[1] in passing):
            continue
        name = "/".join(parts)
        seen[name] = json.loads(path.read_text()) if name in SETTINGS else path.read_bytes()
        seen[f"{name}, mode"] = path.stat().st_mode
    return seen


def put_in(repo: Repo, **more: object) -> None:
    """
    All that home-keeper can put into a project: every Git hook, and the hooks of both tools.
    """
    keep(repo, "install", ".")
    settings = repo.path / ".home-keeper/config.json"
    switches = {
        "sweep": {"after_reply": True},
        "review": {"before_push": True},
        "handoff": {"save_by_itself": True},
        **more,
    }
    settings.write_text(json.dumps({**json.loads(settings.read_text()), **switches}), encoding="utf-8")
    keep(repo, "install", ".")
    for tool in ("claude", "codex"):
        keep(repo, "hooks", tool, "--write")


def keep(repo: Repo, *args: str) -> str:
    done = repo.apart(*args)
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def uninstall(repo: Repo, *more: str) -> str:
    return keep(repo, "uninstall", *more)


def test_it_shows_what_goes_and_changes_nothing(project: Repo) -> None:
    put_in(project)
    before = look(project)
    said = uninstall(project)
    assert look(project) == before
    for name in ("pre-commit", "commit-msg", "pre-push", *SETTINGS, "AGENTS.md", ".home-keeper"):
        assert name in said
    assert "Nothing was changed" in said
    assert "Agents: show the person this whole list, and end your reply there" in said
    assert "uninstall --apply" in said


@pytest.mark.parametrize("name", ["GIT_DIR", "GIT_COMMON_DIR"])
def test_a_setting_that_sends_git_to_another_project_stops_it(project: Repo, name: str) -> None:
    """
    With one of these, the hooks and the settings would go out of the other project, and the files out of this one.
    """
    put_in(project)
    other = project.at(project.path.parent / "other")
    shutil.copytree(project.path, other.path)
    before = look(project), look(other)
    done = project.keeper("uninstall", "--apply", env={name: str(other.path / ".git")})
    assert (look(project), look(other)) == before
    assert done.returncode == 2
    assert name in done.stderr


def test_after_an_install_only_the_work_in_between_is_left(project: Repo) -> None:
    before = look(project)
    put_in(project)
    project.commit()
    project.write("docs/plan.md", "Paint the door, and the shed.\n")
    project.write("docs/shed.md", "It is green.\n")
    project.git("config", "user.nickname", "tt")
    commit = project.run("git", "rev-parse", "HEAD").stdout
    uninstall(project, "--apply")
    after = look(project)
    changed = {name for name in {*before, *after} if before.get(name) != after.get(name)}
    assert changed == {"docs/plan.md", "docs/shed.md", "docs/shed.md, mode", ".git/config"}
    assert "nickname = tt" in (project.path / ".git/config").read_text()
    assert "home-keeper" not in (project.path / ".git/config").read_text()
    assert not (project.path / ".home-keeper").exists()
    assert project.run("git", "rev-parse", "HEAD").stdout == commit
    assert not project.run("git", "diff", "--cached", "--name-only").stdout


@pytest.mark.parametrize("commit", [*FIRST_COMMITS, *find_commits_with_hooks()])
def test_it_knows_every_hook_that_an_older_version_wrote(project: Repo, commit: str) -> None:
    before = look(project)
    install_from_history(project, commit)
    put_the_push_check_in(project, commit)
    hooks = project.path / ".git/hooks"
    assert [path.name for path in hooks.iterdir() if "home_keeper.py" in path.read_text()]
    uninstall(project, "--apply", "--lose-changes")
    assert look(project) == before


@pytest.mark.parametrize("commit", [*FIRST_COMMITS, *find_commits_with_hooks()])
def test_from_a_hook_of_somebody_else_only_its_own_line_goes(project: Repo, commit: str) -> None:
    hooks = project.path / ".git/hooks"
    for name in ("pre-commit", "commit-msg", "pre-push"):
        project.write(f".git/hooks/{name}", THEIR_HOOK)
        (hooks / name).chmod(0o755)
    before = look(project)
    said = install_from_history(project, commit) + put_the_push_check_in(project, commit)
    lines = [line.strip() for line in said.splitlines() if line.startswith("  ") and "home_keeper.py" in line]
    assert lines
    after_a_yes = next((line for line in lines if "--into-own-hooks" in line), "")
    if after_a_yes:  # since version 16 nobody has to paste them
        lines = []
        install_from_history(project, commit, *after_a_yes.partition(" . ")[2].split())
    for line, name in zip(dict.fromkeys(lines), ("pre-commit", "commit-msg", "pre-push")):
        start, rest = THEIR_HOOK.split("\n", 1)
        project.write(f".git/hooks/{name}", f"{start}\n{line}\n{rest}")
    assert look(project) != before
    uninstall(project, "--apply", "--lose-changes")
    assert look(project) == before


def put_the_push_check_in(repo: Repo, commit: str) -> str:
    """
    With the switch on, as setup does after the person's yes. The first versions don't have it, and leave it alone.
    """
    settings = repo.path / ".home-keeper/config.json"
    settings.write_text(json.dumps({**json.loads(settings.read_text()), "review": {"before_push": True}}))
    return install_from_history(repo, commit)


def test_install_renews_the_hooks_that_refused_a_commit_without_python(project: Repo) -> None:
    install_from_history(project, "0484175")
    before = look(project)
    assert "Renewed the pre-commit check" in keep(project, "install", ".")
    now = look(project)
    assert now[".git/hooks/pre-commit"] != before[".git/hooks/pre-commit"]
    assert "this commit wasn't checked" in (project.path / ".git/hooks/pre-commit").read_text()


def test_a_git_hook_that_somebody_changed_stays_with_a_word_about_it(project: Repo) -> None:
    put_in(project)
    hook = project.path / ".git/hooks/pre-commit"
    changed = hook.read_text().replace("check --staged", "check --staged --quiet")
    hook.write_text(changed)
    assert f"{hook}: somebody changed home-keeper's part, so it stays" in uninstall(project)
    uninstall(project, "--apply", "--lose-changes")
    assert hook.read_text() == changed
    assert not (project.path / ".git/hooks/commit-msg").exists()


@pytest.mark.parametrize(
    ("own", "left"),
    [
        ("if true; then\n  LINE\nfi\n", "if true; then\n  :\nfi\n"),
        ("if true\nthen # the notes\n  # look\n\n  LINE\n  # done\nfi\n", None),
        ("if false; then\n  echo no\nelse\n  LINE\nfi\n", None),
        ("if false; then\n  LINE\nelif true; then\n  LINE\nelse\n  LINE\nfi\n", None),
        ("for one in 1 2; do\n  LINE\ndone\n", None),
        ("while\n  LINE\ndo\n  break\ndone\n", None),
        ("check() {\n  LINE\n}\ncheck\n", None),
        ("(\n  LINE\n)\n", None),
        ("if true; then\r\n  LINE\r\nfi\r\n", "if true; then\r\n  :\r\nfi\r\n"),
        ("true &&\nLINE\n", None),
        ("false || \\\n  LINE\n", None),
        ("if true; then\n  LINE\n  LINE\nfi\n", "if true; then\n  :\nfi\n"),
        ("if true; then\n  echo first\n  LINE\nfi\n", "if true; then\n  echo first\nfi\n"),
        ("case one in\n  one)\n    LINE\n    ;;\nesac\n", "case one in\n  one)\n    ;;\nesac\n"),
    ],
)
def test_a_hook_still_runs_without_a_line_that_stood_alone_in_a_block(
    project: Repo, own: str, left: str | None
) -> None:
    """
    An empty block is an error for the shell, and then every commit is refused.
    """
    put_in(project)
    hook = project.path / ".git/hooks/pre-commit"
    line = "python3 .home-keeper/home_keeper.py check --staged || exit 1"
    hook.write_bytes(f"#!/bin/sh\n{own.replace('LINE', line)}echo ran\n".encode())
    said = uninstall(project, "--apply", "--lose-changes")
    now = hook.read_bytes().decode()
    assert "home_keeper.py" not in now
    assert ("in its place a ':', which does nothing" in said) == (":" in now)
    if left is not None:
        assert now == f"#!/bin/sh\n{left}echo ran\n"
    if "\r" not in own:  # no shell reads those line ends, also before home-keeper came
        project.write("docs/plan.md", "Paint the gate.\n")
        done = project.try_commit()
        assert done.returncode == 0, done.stderr
        assert "ran" in done.stdout + done.stderr
        assert "rror" not in done.stderr


def test_a_line_that_belongs_to_the_command_before_it_stays_with_a_word_about_it(project: Repo) -> None:
    put_in(project)
    hook = project.path / ".git/hooks/pre-commit"
    own = "#!/bin/sh\necho \\\npython3 .home-keeper/home_keeper.py check --staged || exit 1\n"
    hook.write_text(own, encoding="utf-8")
    said = uninstall(project)
    assert f"{hook}: the hook may not run without home-keeper's line, so it stays" in said
    assert f"{hook}: somebody changed" not in said
    uninstall(project, "--apply", "--lose-changes")
    assert hook.read_text(encoding="utf-8") == own


def test_a_hook_manager_keeps_its_file_without_the_line(project: Repo) -> None:
    project.git("config", "core.hooksPath", ".husky/_")
    line = say_line(keep_with_their_hooks(project))
    for folder in (".husky", "tools/hooks"):
        project.write(f"{folder}/pre-commit", f"npm test\r\n{line}\r\nnpm run build\r\n")
    project.write("docs/hooks.md", f"We use this line:\n\n    {line}\n")
    project.commit()
    said = uninstall(project, "--apply", "--lose-changes")
    for folder in (".husky", "tools/hooks"):
        assert (project.path / folder / "pre-commit").read_bytes() == b"npm test\r\nnpm run build\r\n"
        assert f"{folder}/pre-commit: only its own line" in said
    assert line in (project.path / "docs/hooks.md").read_text()
    assert project.run("git", "config", "core.hooksPath").stdout == ".husky/_\n"


def keep_with_their_hooks(repo: Repo) -> str:
    repo.write(".husky/_/.gitignore", "*")
    repo.write(".husky/_/pre-commit", THEIR_HOOK)
    return keep(repo, "install", ".")


def say_line(said: str) -> str:
    return next(line.strip() for line in said.splitlines() if line.startswith("  ") and "home_keeper.py" in line)


def test_hooks_in_a_folder_that_other_projects_use_stay(project: Repo) -> None:
    shared = project.path.parent / "everybody"
    shared.mkdir()
    project.git("config", "core.hooksPath", str(shared))
    put_in(project)
    before = (shared / "pre-commit").read_bytes()
    said = uninstall(project, "--apply", "--lose-changes")
    assert "that folder isn't only this project's" in said
    assert (shared / "pre-commit").read_bytes() == before
    assert not (project.path / ".home-keeper").exists()


@pytest.mark.parametrize(
    ("line", "refuses"),
    [
        ("python3 .home-keeper/home_keeper.py check --staged || exit 1", True),
        (
            "[ ! -f .home-keeper/home_keeper.py ] || python3 .home-keeper/home_keeper.py check --staged || exit 1",
            False,
        ),
    ],
)
def test_an_old_line_in_a_shared_folder_says_what_it_does_without_home_keeper(
    project: Repo, line: str, refuses: bool
) -> None:
    shared = project.path.parent / "everybody"
    shared.mkdir()
    hook = shared / "pre-commit"
    hook.write_text(f"{THEIR_HOOK}{line}\n", encoding="utf-8")
    hook.chmod(0o755)
    keep(project, "install", ".")
    project.git("config", "core.hooksPath", str(shared))
    said = uninstall(project, "--apply", "--lose-changes")
    assert ("does nothing without home-keeper" in said) is not refuses
    assert ("refuses every commit in a project without home-keeper, this one too" in said) is refuses
    project.write("docs/plan.md", "Paint the window.\n")
    assert (project.try_commit().returncode != 0) is refuses


def test_the_line_in_the_rules_goes_and_what_came_after_it_stays(project: Repo) -> None:
    put_in(project)
    rules = project.path / "AGENTS.md"
    assert rules.read_text() == f"{RULES}\n{KEEP_OUT}\n"
    rules.write_text(f"{RULES}\n{KEEP_OUT}\n\n- More.\n")
    uninstall(project, "--apply", "--lose-changes")
    assert rules.read_text() == f"{RULES}\n- More.\n"


def test_the_line_in_the_rules_stays_when_somebody_changed_it(project: Repo) -> None:
    put_in(project)
    rules = project.path / "AGENTS.md"
    changed = f"{RULES}\n- {KEEP_OUT}\n"
    rules.write_text(changed)
    assert "because somebody changed it" in uninstall(project, "--apply", "--lose-changes")
    assert rules.read_text() == changed


def test_rules_with_the_line_ends_of_windows_keep_them(project: Repo) -> None:
    rules = RULES.replace("\n", "\r\n").encode()
    (project.path / "AGENTS.md").write_bytes(rules)
    put_in(project)
    assert (project.path / "AGENTS.md").read_bytes() != rules
    uninstall(project, "--apply")
    assert (project.path / "AGENTS.md").read_bytes() == rules


def test_a_hook_of_an_agent_that_somebody_changed_stays_with_a_word_about_it(project: Repo) -> None:
    put_in(project)
    file = project.path / ".claude/settings.json"
    settings = json.loads(file.read_text())
    ours, _ = [entry for group in settings["hooks"]["Stop"] for entry in group["hooks"] if entry["command"] != "ding"]
    ours["command"] += " && ding"
    file.write_text(json.dumps(settings))
    assert ".claude/settings.json, the hook on Stop: somebody changed" in uninstall(project, "--apply")
    left = json.loads(file.read_text())["hooks"]
    assert [entry["command"] for group in left["Stop"] for entry in group["hooks"]] == ["ding", ours["command"]]
    assert "UserPromptSubmit" not in left


def test_settings_of_a_tool_that_it_made_itself_go_away(bare_repo: Repo) -> None:
    home = bare_repo.path.parent / "home"
    home.mkdir()
    bare_repo.set_home(home)
    bare_repo.write("AGENTS.md", RULES)
    bare_repo.commit()
    before = look(bare_repo)
    put_in(bare_repo)
    uninstall(bare_repo, "--apply", "--lose-changes")
    assert look(bare_repo) == before
    assert not [folder for folder in (".claude", ".codex", ".home-keeper") if (bare_repo.path / folder).exists()]


def leave_things(repo: Repo) -> None:
    """
    A handoff that waits, the text of one that wasn't saved, a copy of a file that was cleaned up and an answer of the
    person. Only this computer has them.
    """
    window = Window(repo)
    try:
        window.start("s1")
        window.save("Paint the shed")
    finally:
        window.close()
    repo.write("docs/old.md", "An old plan.\n")
    keep(repo, "remove", "docs/old.md")
    for name in ("fine/1.json", "texts/t1.md"):
        repo.write(f".home-keeper/work/{name}", "[]")
    (repo.path / ".git/home-keeper.key").write_text("k")


def test_what_is_nowhere_else_goes_only_after_a_yes_of_its_own(project: Repo) -> None:
    before = look(project)
    put_in(project)
    project.commit()
    leave_things(project)
    work = project.path / ".home-keeper/work"
    parts = {path.name for path in work.iterdir() if path.is_dir()}
    count = sum(1 for file in work.rglob("*") if file.is_file() and file.name != ".gitignore")
    said = uninstall(project)
    first = said.index(f"Only on this computer, in .home-keeper/work: {count} files")
    assert first < said.index("1 handoff that no session used") < said.index("This goes:")
    assert '"Paint the shed" of ' in said
    assert "1 kept copy of a file:\n  - docs/old.md" in said
    assert "didn't put in" not in said
    said = uninstall(project, "--apply")
    left = {path.relative_to(work).parts[0] for path in work.rglob("*") if path.is_file()}
    assert left == {"handoffs", "cleaned", "fine", "texts", ".gitignore"}
    assert left == parts - PASSING_PARTS | {".gitignore"}  # so a new part has to be on one of the two lists
    assert [path.name for path in (project.path / ".home-keeper").iterdir()] == ["work"]
    assert (project.path / ".git/home-keeper.key").exists()
    assert "What is nowhere else is still there" in said
    assert "uninstall --apply --lose-changes" in said
    assert not project.run("git", "status", "--porcelain", "--", ".home-keeper/work").stdout
    again = uninstall(project)
    assert "This goes:" not in again
    assert '"Paint the shed" of ' in again
    uninstall(project, "--apply", "--lose-changes")
    after = look(project)
    assert after == before
    assert "There is nothing of home-keeper to take out" in uninstall(project)


def test_several_kept_copies_are_counted_in_plain_words(project: Repo) -> None:
    put_in(project)
    for name in ("docs/old.md", "docs/older.md"):
        project.write(name, "An old plan.\n")
        keep(project, "remove", name)
    assert "2 kept copies of a file:\n  - docs/old.md\n  - docs/older.md\n" in uninstall(project)


def test_what_somebody_else_put_in_the_work_folder_is_named_and_stays_until_the_second_yes(project: Repo) -> None:
    put_in(project)
    project.commit()
    leave_things(project)
    theirs = ("my-own-idea.md", "ideas", "cleaned/list.txt", "try-out/sketch.md")
    for name in theirs:
        project.write(f".home-keeper/work/{'ideas/shed.md' if name == 'ideas' else name}", "Mine.\n")
    said = uninstall(project)
    named = said.split("  4 paths that home-keeper didn't put in .home-keeper/work:\n")[1].splitlines()[:4]
    assert sorted(named) == sorted(f"  - .home-keeper/work/{name}" for name in theirs)
    uninstall(project, "--apply")
    assert all((project.path / ".home-keeper/work" / name).exists() for name in (*theirs, "ideas/shed.md"))
    uninstall(project, "--apply", "--lose-changes")
    assert not (project.path / ".home-keeper").exists()


def test_settings_that_no_commit_has_are_named_and_stay_too(project: Repo) -> None:
    put_in(project)
    assert "  - .home-keeper/config.json" in uninstall(project)
    uninstall(project, "--apply")
    assert [path.name for path in (project.path / ".home-keeper").iterdir()] == ["config.json"]


@pytest.mark.parametrize("module", ["wording.py", "try_outs/view.py"])
def test_a_script_that_somebody_changed_stays_until_the_second_yes(project: Repo, module: str) -> None:
    keep(project, "install", ".")
    project.commit()
    script = project.path / ".home-keeper/keeper" / module
    script.write_text(script.read_text() + "# mine\n")
    project.write(".home-keeper/keeper/try_outs/__pycache__/view.cpython-39.pyc", "x")
    assert f"  - .home-keeper/keeper/{module}" in uninstall(project, "--apply")
    assert script.exists()
    uninstall(project, "--apply", "--lose-changes")
    assert not (project.path / ".home-keeper").exists()


def test_a_file_of_somebody_else_in_its_folder_always_stays(project: Repo) -> None:
    put_in(project)
    project.write(".home-keeper/mine/notes.md", "Mine.\n")
    assert ".home-keeper/mine: home-keeper didn't put it there" in uninstall(project)
    uninstall(project, "--apply", "--lose-changes")
    left = [path for path in (project.path / ".home-keeper").rglob("*") if path.is_file()]
    assert left == [project.path / ".home-keeper/mine/notes.md"]


def test_the_private_names_and_their_place_stay_and_other_settings_go(project: Repo) -> None:
    names = project.path.parent / "names.txt"
    names.write_text("Wilma\n")
    project.git("config", "home-keeper.names", str(names))
    before = look(project)
    put_in(project)
    for name, value in (("model", "claude:m1"), ("model", "codex:m2"), ("skip-skills", "a"), ("skip-skills", "b")):
        project.git("config", "--local", "--add", f"home-keeper.{name}", value)
    (project.path / ".git/home-keeper.key").write_text("k")
    said = uninstall(project, "--apply", "--lose-changes")
    assert "the list of private names, and its place in Git's settings: home-keeper.names" in said
    assert "Wilma" not in said
    assert look(project) == before
    assert names.read_text() == "Wilma\n"


def test_what_a_second_folder_with_a_copy_needs_stays_until_that_one_goes_too(project: Repo) -> None:
    before = look(project)
    put_in(project)
    project.commit()
    leave_things(project)
    tree = project.at(add_worktree(project, "../tree"))
    said = uninstall(tree)
    assert f"The copy in {project.path.resolve()} needs it too" in said
    uninstall(tree, "--apply", "--lose-changes")
    assert not (tree.path / ".home-keeper").exists()
    assert (project.path / ".git/hooks/pre-commit").exists()
    assert (project.path / ".git/home-keeper.key").exists()
    assert list((project.path / ".home-keeper/work/handoffs").iterdir())
    uninstall(project, "--apply", "--lose-changes")
    assert look(project) == before


def test_the_main_folder_first_leaves_what_a_worktree_needs(project: Repo) -> None:
    put_in(project)
    project.commit()
    leave_things(project)
    tree = project.at(add_worktree(project, "../tree"))
    uninstall(project, "--apply", "--lose-changes")
    assert [path.name for path in (project.path / ".home-keeper").iterdir()] == ["work"]
    assert list((project.path / ".home-keeper/work/handoffs").iterdir())
    assert (project.path / ".git/hooks/pre-commit").exists()
    uninstall(tree, "--apply", "--lose-changes")
    assert not (project.path / ".git/hooks/pre-commit").exists()
    assert not (project.path / ".home-keeper").exists()


def test_a_try_out_is_taken_away_with_its_own_command(project: Repo) -> None:
    keep(project, "try-out", "start")
    (folder,) = [path for path in project.path.parent.iterdir() if "try-out" in path.name]
    before = look(project)
    done = project.at(folder).apart("uninstall", "--apply", "--lose-changes")
    assert done.returncode == 2
    assert "this is a try-out" in done.stderr
    assert "try-out remove" in done.stderr
    assert look(project) == before
    keep(project, "install", ".")
    assert "Take that away first: home_keeper.py try-out remove" in uninstall(project)


@NEEDS_LINKS
def test_a_copy_that_is_a_link_stays(project: Repo) -> None:
    (project.path / ".home-keeper").mkdir()
    (project.path / ".home-keeper/home_keeper.py").symlink_to(SCRIPT)
    before = look(project)
    done = project.apart("uninstall", "--apply", "--lose-changes")
    assert done.returncode == 2
    assert "nothing was taken out" in done.stderr
    assert "is a link" in done.stderr
    assert look(project) == before


@pytest.mark.parametrize("settings", ["{ broken", '{"mode": "of a newer version"}'])
def test_settings_that_cannot_be_read_are_no_reason_to_stop(project: Repo, settings: str) -> None:
    before = look(project)
    put_in(project)
    project.write(".home-keeper/config.json", settings)
    uninstall(project, "--apply", "--lose-changes")
    assert look(project) == before


@pytest.mark.parametrize("folder", ["", "docs"])
def test_the_copy_in_the_project_can_take_itself_out(project: Repo, folder: str) -> None:
    before = look(project)
    put_in(project)
    project.commit()
    leave_things(project)
    own = [sys.executable, str(project.path / ".home-keeper/home_keeper.py"), "uninstall", "--apply"]
    done = project.at(project.path / folder).run(*own)
    assert (done.returncode, done.stderr) == (0, "")
    assert "with the home_keeper.py of the skill home-repair, or delete them by hand" in done.stdout
    assert [path.name for path in (project.path / ".home-keeper").iterdir()] == ["work"]
    uninstall(project, "--apply", "--lose-changes")
    assert look(project) == before


@NEEDS_READ_ONLY
def test_after_a_stop_halfway_it_says_so_and_can_go_on(project: Repo) -> None:
    before = look(project)
    put_in(project)
    hooks = project.path / ".git/hooks"
    hooks.chmod(0o555)
    done = project.apart("uninstall", "--apply", "--lose-changes")
    hooks.chmod(0o755)
    assert done.returncode == 2
    assert "not all of home-keeper was taken out" in done.stderr
    assert "uninstall --apply" in done.stderr
    assert (project.path / ".home-keeper/home_keeper.py").exists()
    uninstall(project, "--apply", "--lose-changes")
    assert look(project) == before


def test_it_says_what_it_means_for_others_only_when_they_have_it(project: Repo) -> None:
    put_in(project)
    assert "Others on the project" not in uninstall(project)
    project.commit()
    said = uninstall(project)
    assert "Others on the project get this through Git, once it is committed and pushed" in said
    assert "does nothing without home-keeper's folder" in said


def test_a_project_without_home_keeper_has_nothing_to_take_out(project: Repo) -> None:
    before = look(project)
    assert "There is nothing of home-keeper to take out" in uninstall(project, "--apply", "--lose-changes")
    assert look(project) == before


def test_before_the_first_commit_and_with_a_space_in_the_name(project: Repo) -> None:
    fresh = project.at(project.path.parent / "my new project")
    fresh.path.mkdir()
    fresh.git("init", "-q")
    fresh.write("AGENTS.md", RULES)
    before = look(fresh)
    put_in(fresh)
    uninstall(fresh, "--apply", "--lose-changes")
    assert look(fresh) == before


def test_other_files_that_start_it_are_named_and_stay(project: Repo) -> None:
    put_in(project)
    line = "python3 .home-keeper/home_keeper.py check --staged"
    project.write("lefthook.yml", f"pre-commit:\n  jobs:\n    - run: {line}\n")
    project.write("docs/a skill/skills/home-check/SKILL.md", f"Run {line}\n")
    before = look(project)
    said = uninstall(project)
    assert "lefthook.yml: it names home_keeper.py, which is gone then" in said
    assert f"docs/a skill/skills/home-check: {A_SKILL}" in said
    assert "SKILL.md" not in said
    uninstall(project, "--apply", "--lose-changes")
    after = look(project)
    for file in ("lefthook.yml", "docs/a skill/skills/home-check/SKILL.md"):
        assert after[file] == before[file]


def test_every_skill_of_home_keeper_is_named_once_and_stays(project: Repo) -> None:
    """
    Also those that never name the script, those that Git doesn't look at, and a link to one. One that only has a name
    like theirs is somebody else's.
    """
    put_in(project)
    project.write(".gitignore", ".codex/skills/\n")
    for folder in (".agents/skills/home-best", ".agents/skills/home-architecture", ".codex/skills/home-handoff"):
        project.write(f"{folder}/SKILL.md", "Look in `.home-keeper/config.json`.\n")
    project.write(".agents/skills/home-cooking/SKILL.md", "Bake a cake.\n")
    link = project.path / ".claude/skills/home-best"
    link.parent.mkdir(parents=True)
    link.symlink_to("../../.agents/skills/home-best")
    said = uninstall(project)
    named = [line for line in said.splitlines() if A_SKILL in line]
    assert named == [
        f"  - .agents/skills/home-architecture: {A_SKILL}",
        f"  - .agents/skills/home-best: {A_SKILL}",
        f"  - .codex/skills/home-handoff: {A_SKILL}",
    ]
    assert "home-cooking" not in said
    uninstall(project, "--apply", "--lose-changes")
    assert (link / "SKILL.md").exists()
    assert (project.path / ".codex/skills/home-handoff/SKILL.md").exists()
