"""
A try-out that somebody joined into the project with Git, without the command, and what setup hears about it later.
"""

from __future__ import annotations

import json
import re
import shlex
from collections.abc import Callable

import pytest
from conftest import Repo
from with_try_outs import (
    Tried,
    commit,
    edit,
    edit_mine,
    find_folder,
    keep,
    keep_well,
    list_branches,
    merge_here,
    read,
    squash_here,
)

CONFIG = ".home-keeper/config.json"
NOT_FINISHED = "How far it is: in your project, not finished. All of it is in main, but going back isn't ready yet. "


def ask(repo: Repo, *args: str) -> str:
    done = repo.apart(*args)
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def merge_by_hand(tried: Tried) -> None:
    tried.mine.git("merge", "-q", "--no-ff", "--no-edit", tried.branch)


def list_changed_notes(repo: Repo, start: str) -> str:
    """
    Of all that is on disk now, compared with a commit.
    """
    repo.git("add", "-A")
    return read(repo, "diff", "--cached", "--name-only", start, "--", "*.md")


def mark_setup_as_done(mine: Repo) -> None:
    """
    As a plain setup does it, which knows nothing of the try-out.
    """
    ask(mine, "install", ".")
    settings = json.loads((mine.path / CONFIG).read_text(encoding="utf-8"))
    assert settings["try_out"]["starting_commit"] == ""
    settings["setup"]["done"] = True
    settings["limits"]["docs/how.md"] = 900
    settings["review"]["before_push"] = True
    mine.write(CONFIG, f"{json.dumps(settings, indent=2)}\n")
    commit(mine, "Set home-keeper up")


def finish(tried: Tried) -> None:
    """
    Each step after the person's yes to it, as the pages of setup say.
    """
    if keep(tried, "--apply").returncode:  # both sides added the settings, after a merge as one new commit
        assert read(tried.there, "diff", "--name-only", "--diff-filter=U") == CONFIG
        ours, theirs = (json.loads(read(tried.there, "show", f"{side}:{CONFIG}")) for side in ("HEAD", "MERGE_HEAD"))
        tried.there.write(CONFIG, f"{json.dumps({**theirs, 'try_out': ours['try_out']}, indent=2)}\n")
        tried.there.git("add", "--all")
        tried.there.git("commit", "-q", "--no-edit")
    merge_here(tried)


GO_IN = pytest.mark.parametrize("go_in", [merge_by_hand, squash_here])


@GO_IN
@pytest.mark.parametrize("is_marked", [False, True])
def test_it_is_found_and_finished_and_then_the_old_notes_can_come_back(
    tried: Tried, go_in: Callable[[Tried], None], is_marked: bool
) -> None:
    """
    Also when a plain setup was marked as done over it.
    """
    start = read(tried.mine, "rev-parse", "HEAD")
    go_in(tried)
    if is_marked:
        mark_setup_as_done(tried.mine)
    assert ask(tried.mine, "try-out").startswith(f"{NOT_FINISHED}To go on: home_keeper.py try-out keep\n")
    assert "PLAN.md" not in ask(tried.mine, "uninstall")
    finish(tried)
    settings = json.loads((tried.mine.path / CONFIG).read_text(encoding="utf-8"))
    assert settings["try_out"]["starting_commit"] == start
    assert (settings["setup"]["done"], settings["review"]["before_push"]) == (is_marked, is_marked)
    assert "How far it is: in your project. All of it is in main." in ask(tried.mine, "try-out")
    ask(tried.mine, "try-out", "remove")
    assert tried.there.path.exists()
    ask(tried.mine, "try-out", "remove", "--apply")
    assert not tried.there.path.exists()
    assert list_branches(tried.mine) == [tried.starting_point, "main"]
    assert "  - PLAN.md, and docs/plan.md goes\n" in ask(tried.mine, "uninstall")
    ask(tried.mine, "uninstall", "--apply", "--old-notes")
    assert list_changed_notes(tried.mine, start) == ""


def test_work_that_came_after_it_was_joined_stays_when_the_old_notes_come_back(tried: Tried) -> None:
    merge_by_hand(tried)
    mark_setup_as_done(tried.mine)
    edit_mine(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    finish(tried)
    ask(tried.mine, "try-out", "remove", "--apply")
    ask(tried.mine, "uninstall", "--apply", "--old-notes")
    assert "Way 2 now goes" in (tried.mine.path / "docs/how.md").read_text(encoding="utf-8")
    assert (tried.mine.path / "PLAN.md").exists()


def test_a_plain_setup_that_was_stopped_halfway_has_no_try_out(bare_repo: Repo) -> None:
    ask(bare_repo, "install", ".")
    assert json.loads((bare_repo.path / CONFIG).read_text(encoding="utf-8"))["setup"]["done"] is False
    assert ask(bare_repo, "try-out").startswith("There is no try-out here.")


# Joined before all its steps were done


@pytest.fixture
def halfway(bare_repo: Repo) -> Tried:
    """
    A try-out with a plan of three numbers, of which only the first is done.
    """
    for name in ("one", "two", "three"):
        bare_repo.write(f"docs/{name}.md", f"# {name}\n\nThis is a long story.\n")
    bare_repo.write("AGENTS.md", "# Rules\n\nSee docs/one.md, docs/two.md and docs/three.md.\n")
    commit(bare_repo, "My notes")
    plan = bare_repo.path.parent / "plan.json"
    steps = [{"note": f"docs/{name}.md", "do": "shorten", "words": 4} for name in ("one", "two", "three")]
    plan.write_text(json.dumps({"notes": steps}), encoding="utf-8")
    ask(bare_repo, "try-out", "start", "--plan", str(plan))
    folder = find_folder(bare_repo)
    tried = Tried(bare_repo, bare_repo.at(folder), folder.name.rpartition("-try-out-")[2])
    do_number(tried, 1, "one")
    return tried


def do_number(tried: Tried, number: int, name: str) -> None:
    edit(tried.there, f"docs/{name}.md", "a long story", "short", f"{number}: Shorten {name}")


@GO_IN
def test_one_that_was_joined_before_all_its_steps_were_done_is_named_as_that(
    halfway: Tried, go_in: Callable[[Tried], None]
) -> None:
    go_in(halfway)
    said = "It went into main before all its steps were done. Numbers of the plan that are done: "
    named = f"{said}1 of 3. Still open: 2 and 3.\n  - 2: docs/two.md\n  - 3: docs/three.md\n"
    assert named in ask(halfway.mine, "try-out")
    assert named in keep_well(halfway)
    do_number(halfway, 2, "two")
    assert f"{said}2 of 3. Still open: 3.\n  - 3: docs/three.md\n" in ask(halfway.mine, "try-out")
    do_number(halfway, 3, "three")
    assert "Still open" not in ask(halfway.mine, "try-out")
    start = read(halfway.mine, "rev-parse", "HEAD~1" if go_in is squash_here else "HEAD^1")
    finish(halfway)
    ask(halfway.mine, "try-out", "remove", "--apply")
    ask(halfway.mine, "uninstall", "--apply", "--old-notes")
    assert list_changed_notes(halfway.mine, start) == ""


# Cleaned up with Git too, as people do once a branch is joined


def go_forward(tried: Tried) -> None:
    tried.mine.git("merge", "-q", "--ff-only", tried.branch)


def clean_up_with_git(tried: Tried) -> None:
    tried.mine.git("worktree", "remove", "--force", str(tried.there.path))
    tried.mine.git("branch", "-q", "-d", tried.branch)


@pytest.mark.parametrize("go_in", [go_forward, merge_by_hand])
def test_after_a_clean_up_with_git_the_way_back_can_still_be_finished(
    tried: Tried, go_in: Callable[[Tried], None]
) -> None:
    last = read(tried.there, "rev-parse", "HEAD")
    go_in(tried)
    clean_up_with_git(tried)
    edit_mine(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    first = ask(tried.mine, "try-out").splitlines()[0]
    assert first.startswith(
        "How far it is: a part of it is gone. All of it is in main, but going back isn't ready yet. "
        "Its branch is gone. Bring it back first: git worktree add "
    )
    assert "its branch is gone. Bring it back first: git worktree add " in ask(tried.mine, "try-out", "remove")
    asked = re.findall(r"Bring it back first: git (.+)\. After that, look again: home_keeper.py try-out$", first)[0]
    tried.mine.git(*shlex.split(asked))
    assert read(tried.there, "rev-parse", tried.branch) == last
    assert ask(tried.mine, "try-out").startswith(NOT_FINISHED)
    finish(tried)
    clean_up_with_git(tried)
    first = ask(tried.mine, "try-out").splitlines()[0]
    assert first.endswith(" All of it is in main. To take away what is left: home_keeper.py try-out remove")
    assert "  - PLAN.md, and docs/plan.md goes\n" in ask(tried.mine, "uninstall")
    ask(tried.mine, "uninstall", "--apply", "--old-notes")
    assert "Way 2 now goes" in (tried.mine.path / "docs/how.md").read_text(encoding="utf-8")
    assert (tried.mine.path / "PLAN.md").exists()


def test_work_of_the_person_is_never_taken_for_the_lost_branch(tried: Tried) -> None:
    """
    They went on from the try-out in a branch of their own, and joined that one.
    """
    tried.mine.git("switch", "-q", "-c", "my-idea", tried.branch)
    edit_mine(tried, "docs/how.md", "Way 2 goes", "Way 2 now goes")
    tried.mine.git("switch", "-q", "main")
    tried.mine.git("merge", "-q", "--no-ff", "--no-edit", "my-idea")
    clean_up_with_git(tried)
    first = ask(tried.mine, "try-out").splitlines()[0]
    assert "Work of the try-out is in main already, but going back isn't ready yet. Its branch is gone, and " in first
    assert f"each old note can only be put back by hand, from {tried.starting_point}. " in first
    assert first.endswith("To take away what is left: home_keeper.py try-out remove")
    ask(tried.mine, "try-out", "remove", "--apply", "--lose-changes")
    assert tried.starting_point in list_branches(tried.mine)
