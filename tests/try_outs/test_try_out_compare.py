"""
A project before and after a try-out, side by side as Git has them.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest
from conftest import Repo
from programs import NEEDS_LINKS
from with_try_outs import find_folder

KEEP_OUT = "Only write down what this project needs. Leave out personal details and other projects, and ask if unsure."
RULES = "# Rules\n\nRead docs/plan.md and docs/how.md first.\n"
NOTHING = "Better: Nothing that can be counted."
AT_THE_START = "at the start of every conversation"
WHEN_NEEDED = "With the notes it opens only when needed, the AI has"


@pytest.fixture
def project(bare_repo: Repo) -> Repo:
    """
    A project without home-keeper, with one note that is far too long.
    """
    bare_repo.write("AGENTS.md", RULES)
    bare_repo.write("docs/plan.md", "plan " * 3000)
    bare_repo.write("docs/how.md", "how " * 100)
    bare_repo.write("docs/lost.md", "lost " * 40)
    bare_repo.commit()
    return bare_repo


def start(project: Repo) -> Repo:
    """
    The separate folder of a new try-out.
    """
    done = project.keeper("try-out", "start")
    assert (done.returncode, done.stderr) == (0, "")
    return project.at(find_folder(project))


def compare(repo: Repo, *more: str) -> str:
    done = repo.keeper("try-out", "compare", *more)
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def read_rows(output: str) -> dict[str, list[str]]:
    """
    The cells of each line in the tables, by their first one.
    """
    lines = [line.strip("|").split("|") for line in output.splitlines() if line.startswith("|")]
    return {first.strip(): [cell.strip() for cell in rest] for first, *rest in lines}


def count_with_reading_map(repo: Repo) -> dict[str, str]:
    """
    The words, by how far away they are, that the other command counts in a folder on disk.
    """
    rows = read_rows(repo.keeper("reading-map").stdout)
    return {name: rows[name][1] for name in ("Loads by itself", "Together")}


def test_it_counts_what_agents_are_sent_to_read_as_the_reading_map_does(project: Repo) -> None:
    before = count_with_reading_map(project)
    there = start(project)
    there.write("docs/plan.md", "plan " * 500 + "more in `deep.md`")
    there.write("docs/deep.md", "deep " * 70)
    there.commit()
    after = count_with_reading_map(there)
    rows = read_rows(compare(project))
    assert before["Together"] == "3,107"
    assert rows["Words that load by themselves"] == [before["Loads by itself"], after["Loads by itself"]]
    assert rows["Words that agents are sent to read"] == [before["Together"], after["Together"]]
    assert compare(there) == compare(project)


def test_it_shows_what_happened_to_each_note_with_its_words(project: Repo) -> None:
    project.write("docs/old.md", "old " * 60)
    project.write("docs/same.md", "same " * 30)
    project.commit()
    there = start(project)
    there.write("docs/plan.md", "plan " * 700)
    there.write("docs/how.md", "how " * 130)
    there.write("docs/new.md", "new " * 80)
    there.write("docs/same.md", "other " * 30)
    there.write("code.txt", "no note")
    there.git("rm", "-q", "docs/lost.md")
    there.git("mv", "docs/old.md", "docs/deep.md")
    there.commit()
    rows = read_rows(compare(project, "--all"))
    assert rows["docs/plan.md"] == ["shortened", "3,000", "700"]
    assert rows["docs/how.md"] == ["longer", "100", "130"]
    assert rows["docs/new.md"] == ["new", "", "80"]
    assert rows["docs/lost.md"] == ["gone", "40", ""]
    assert rows["docs/deep.md"] == ["moved from docs/old.md", "60", "60"]
    assert rows["docs/same.md"] == ["changed", "30", "30"]
    assert rows.keys().isdisjoint({"docs/old.md", "code.txt"})


def test_a_note_that_was_moved_and_then_cut_a_lot_is_still_the_same_note(project: Repo) -> None:
    """
    Only seen commit by commit, because the first and the last one have too little in common.
    """
    long = "".join(f"line {number} of the plan\n" for number in range(200))
    project.write("docs/plan.md", long)
    project.commit()
    there = start(project)
    there.git("mv", "docs/plan.md", "docs/first.md")
    there.commit()
    there.git("mv", "docs/first.md", "docs/second.md")
    there.commit()
    there.write("docs/second.md", long[:300])
    there.commit()
    said = compare(project, "--all")
    assert read_rows(said)["docs/second.md"][:2] == ["moved from docs/plan.md, shortened", "1,000"]
    assert "docs/first.md" not in said


def test_a_name_that_is_used_again_after_a_move_is_no_second_move(project: Repo) -> None:
    there = start(project)
    there.git("mv", "docs/plan.md", "docs/deep.md")
    there.commit()
    there.write("docs/plan.md", "See deep.md")
    there.commit()
    rows = read_rows(compare(project))
    assert rows["docs/plan.md"] == ["shortened", "3,000", "2"]
    assert rows["docs/deep.md"] == ["new", "", "3,000"]


def test_a_new_note_under_the_old_name_of_another_one_did_not_come_from_there(project: Repo) -> None:
    there = start(project)
    there.git("mv", "docs/plan.md", "docs/deep.md")
    there.commit()
    there.write("docs/plan.md", "other " * 500)
    there.commit()
    there.git("mv", "docs/plan.md", "docs/other.md")
    there.commit()
    rows = read_rows(compare(project, "--all"))
    assert rows["docs/deep.md"] == ["moved from docs/plan.md", "3,000", "3,000"]
    assert rows["docs/other.md"] == ["new", "", "500"]


def test_a_note_that_moved_and_became_shorter_counts_as_both(project: Repo) -> None:
    there = start(project)
    there.git("mv", "docs/plan.md", "docs/deep.md")
    there.write("docs/deep.md", "plan " * 2000)
    there.git("mv", "docs/how.md", "docs/way.md")
    there.commit()
    said = compare(project)
    assert read_rows(said)["docs/deep.md"] == ["moved, shortened", "3,000", "2,000"]
    assert read_rows(said)["docs/way.md"] == ["moved", "100", "100"]
    assert " 2 moved, 1 shortened" in said


def write_lines(start: int, end: int) -> str:
    return "".join(f"Step {number} of the work is to do part {number}.\n" for number in range(start, end))


@pytest.mark.parametrize(
    ("place", "text", "happened"),
    [
        ("docs/work/plan.md", write_lines(0, 60), "moved from docs/plan.md, shortened"),
        ("docs/deep.md", "# The plan\n\n" + write_lines(200, 260), "moved from docs/plan.md, shortened"),
        ("docs/deep.md", "# Another one\n\n" + write_lines(0, 60), "new"),  # it can be only a part of it
        ("docs/work/plan.md", "# The plan\n\n" + write_lines(900, 960), "new"),  # nothing was kept
        ("docs/work/plan.md", "# The plan\n\nSee the wiki.\n", "new"),  # too short to tell
    ],
)
def test_a_note_that_was_moved_and_cut_a_lot_in_one_commit_is_known_when_that_is_certain(
    project: Repo, place: str, text: str, happened: str
) -> None:
    """
    By its file name or its title, and only when at least half of what it says now was in the old one.
    """
    project.write("docs/plan.md", "# The plan\n\n" + write_lines(0, 300))
    project.commit()
    there = start(project)
    there.git("rm", "-q", "docs/plan.md")
    there.write(place, text)
    there.commit()
    rows = read_rows(compare(project, "--all"))
    assert rows[place][0] == happened
    assert ("docs/plan.md" in rows) == (happened == "new")


def test_with_two_that_it_can_be_a_note_did_not_move(project: Repo) -> None:
    project.write("docs/plan.md", "# The plan\n\n" + write_lines(0, 300))
    project.commit()
    there = start(project)
    there.git("rm", "-q", "docs/plan.md")
    there.write("docs/one/plan.md", "# The plan\n\n" + write_lines(0, 60))
    there.write("docs/two/plan.md", "# The plan\n\n" + write_lines(60, 120))
    there.commit()
    rows = read_rows(compare(project))
    assert [rows[path][0] for path in ("docs/plan.md", "docs/one/plan.md", "docs/two/plan.md")] == [
        "gone",
        "new",
        "new",
    ]


def test_after_newer_work_was_merged_in_the_moves_on_both_sides_are_known(project: Repo) -> None:
    there = start(project)
    there.git("mv", "docs/plan.md", "docs/deep.md")
    there.commit()
    project.git("mv", "docs/how.md", "docs/way.md")
    project.commit()
    there.git("merge", "-q", "--no-edit", "main")
    there.write("docs/deep.md", "x")
    there.commit()
    rows = read_rows(compare(project, "--all"))
    assert rows["docs/deep.md"] == ["moved from docs/plan.md, shortened", "3,000", "1"]
    assert rows["docs/way.md"] == ["moved from docs/how.md", "100", "100"]


def test_how_far_a_try_out_is_also_says_how_to_compare_it(project: Repo) -> None:
    start(project)
    assert "home_keeper.py try-out compare\n" in project.keeper("try-out").stdout
    starting_point = project.run("git", "for-each-ref", "--format=%(refname:short)", "refs/heads/before-*").stdout
    project.git("branch", "-q", "-D", starting_point.strip())
    assert "try-out compare" not in project.keeper("try-out").stdout  # which would only send them back here


# What it says first


def change_plan(there: Repo, words: int) -> None:
    """
    To this many words. With the other notes, agents are then sent to 107 more.
    """
    there.write("docs/plan.md", "other " * words)
    there.commit()


def say_first(repo: Repo) -> str:
    return compare(repo).partition("\n\n")[0]


@pytest.mark.parametrize(
    ("words", "is_little"),
    [(3000, True), (2688, True), (2687, False), (500, False)],  # the tenth part of 3,125 is 312.5
)
def test_it_says_first_when_little_changed(project: Repo, words: int, is_little: bool) -> None:
    """
    That is less than 10% less for agents to read, and no more notes that follow the rules.
    """
    project.write(".gitignore", "x\n")
    project.write("AGENTS.md", RULES + "\n" + KEEP_OUT + "\n")  # so that the setup adds no words of its own
    project.commit()
    there = start(project)
    before = 3125
    change_plan(there, words)
    better, not_better = say_first(project).splitlines()
    now = before - 3000 + words
    if is_little:
        assert better == NOTHING
        assert (
            not_better
            == f"Not better: {WHEN_NEEDED} about as much to read as before, {now:,} words now and {before:,} before."
        )
    else:
        assert better.startswith(f"Better: {WHEN_NEEDED} less to read, {now:,} words now and {before:,} before.")
        assert "as much to read" not in not_better


def test_it_says_first_how_much_less_is_loaded_in_every_conversation(bare_repo: Repo) -> None:
    """
    Rules that were split into notes are the main gain of a clean-up, also when there is no less to read in all.
    """
    bare_repo.write("AGENTS.md", "rule " * 2502)
    bare_repo.commit()
    there = start(bare_repo)
    there.write("AGENTS.md", "rule " * 304 + "docs/one.md docs/two.md")
    there.write("docs/one.md", "one " * 1100)
    there.write("docs/two.md", "two " * 1400)
    there.commit()
    better, not_better = say_first(bare_repo).splitlines()
    assert better.startswith(f"Better: The AI reads less {AT_THE_START}, 306 words now and 2,502 before. ")
    assert AT_THE_START not in not_better
    assert not_better.startswith(f"Not better: {WHEN_NEEDED} more to read, 2,806 words now and 2,502 before. ")


def test_it_says_first_when_more_is_loaded_in_every_conversation(project: Repo) -> None:
    there = start(project)
    there.write("AGENTS.md", RULES + "rule " * 50)
    there.write("docs/plan.md", "plan " * 500)
    there.commit()
    better, not_better = say_first(project).splitlines()
    assert AT_THE_START not in better
    assert f"{WHEN_NEEDED} less to read, 657 words now and 3,107 before." in better
    assert not_better == f"Not better: The AI reads more {AT_THE_START}, 57 words now and 7 before."


def test_when_everything_is_loaded_at_the_start_it_is_said_once(bare_repo: Repo) -> None:
    bare_repo.write("AGENTS.md", "rule " * 400)
    bare_repo.commit()
    there = start(bare_repo)
    there.write("AGENTS.md", "rule " * 300)
    there.commit()
    better = f"Better: The AI reads less {AT_THE_START}, 300 words now and 400 before."
    assert say_first(bare_repo) == f"{better}\nNot better: Nothing that can be counted."
    there.write("AGENTS.md", "rule " * 500)
    there.commit()
    not_better = f"Not better: The AI reads more {AT_THE_START}, 500 words now and 400 before."
    assert say_first(bare_repo) == f"{NOTHING}\n{not_better} It comes from longer notes (100 words)."


def test_it_is_not_little_when_more_notes_follow_the_rules(project: Repo) -> None:
    there = start(project)
    there.write("docs/how.md", "how " * 10 + "`lost.md`")
    there.commit()
    said = compare(project)
    assert read_rows(said)["Notes that follow the rules"] == ["3 of 4", "4 of 4"]
    assert "1 note no longer breaks a rule that it broke before." in say_first(project).splitlines()[0]
    assert "as much to read" not in said


def test_it_says_where_it_comes_from_when_the_ai_has_more_to_read(project: Repo) -> None:
    """
    A note that nobody found before is good news, and a note that only got longer isn't. So each has its own words.
    """
    there = start(project)
    change_plan(there, 9000)
    there.write("docs/how.md", "how " * 100 + "lost.md new.md")
    there.write("docs/new.md", "new " * 70)
    there.commit()
    better, not_better = say_first(project).splitlines()
    assert "The AI now finds 1 note that it didn't find before, 40 words." in better
    assert f" {WHEN_NEEDED} more to read, 9," in not_better
    assert " words now and 3,107 before. " in not_better
    came_from = "1 note found now (40 words), 1 new note (70 words) and longer notes (6,0"
    assert f"It comes from {came_from}" in not_better


def test_with_only_the_setup_nothing_is_better_yet(project: Repo) -> None:
    start(project)
    better, not_better = say_first(project).splitlines()
    assert better == NOTHING
    assert not_better.startswith(f"Not better: The AI reads more {AT_THE_START}, ")  # the line that setup adds
    assert f" {WHEN_NEEDED} about as much to read as before, 3,1" in not_better


def test_it_says_what_agents_can_find_now_and_what_they_no_longer_can(project: Repo) -> None:
    """
    Because more to read can be a note that nobody found, and less to read one that nobody finds any more.
    """
    there = start(project)
    there.write("AGENTS.md", RULES.replace("docs/plan.md", "docs/deep.md"))
    there.git("mv", "docs/lost.md", "docs/deep.md")
    there.commit()
    better, not_better = say_first(project).splitlines()
    assert "The AI now finds 1 note that it didn't find before, 40 words." in better
    assert "1 note is still there, but the AI no longer finds it, 3,000 words." in not_better
    details = compare(project, "--all")
    assert "  - docs/deep.md\n" in details
    assert "  - docs/plan.md\n" in details


def test_a_note_that_moved_is_named_by_the_place_where_it_is_now(project: Repo) -> None:
    there = start(project)
    there.write("AGENTS.md", "Read docs/how.md first.\n")
    there.git("mv", "docs/plan.md", "docs/deep.md")
    there.commit()
    assert "agents are no longer sent to it:\n  - docs/deep.md\n" in compare(project, "--all")


def test_one_word_is_no_words(project: Repo) -> None:
    project.write("docs/lost.md", "x")
    project.commit()
    there = start(project)
    there.write("AGENTS.md", RULES + "docs/lost.md\n")
    there.commit()
    assert "it didn't find before, 1 word. " in compare(project)


def test_it_says_first_when_more_notes_break_a_rule(project: Repo) -> None:
    there = start(project)
    there.write("docs/plan.md", "plan " * 100)
    there.write("docs/one.md", "x")
    there.write("docs/two.md", "x")
    there.commit()
    better, not_better = say_first(project).splitlines()
    assert better.startswith(f"Better: {WHEN_NEEDED} less to read")
    assert not_better.endswith(" 2 notes newly break a rule.")
    assert "docs/two.md: no other note links to it" in compare(project, "--all")


def test_it_says_how_many_notes_that_broke_a_rule_are_gone_also_when_little_changed(project: Repo) -> None:
    there = start(project)
    there.git("rm", "-q", "docs/lost.md")
    there.commit()
    better, not_better = say_first(project).splitlines()
    assert better == "Better: 1 note that broke a rule is gone."
    assert f"{WHEN_NEEDED} about as much to read" in not_better


def test_a_note_that_broke_a_rule_and_is_gone_does_not_hide_a_new_one_that_breaks_one(project: Repo) -> None:
    there = start(project)
    there.git("rm", "-q", "docs/lost.md")
    there.write("docs/loose.md", "other " * 40)
    there.commit()
    better, not_better = say_first(project).splitlines()
    assert better == "Better: 1 note that broke a rule is gone."
    assert not_better.endswith(" 1 note newly breaks a rule.")


def test_a_note_that_breaks_another_rule_than_before_is_said_on_both_sides(project: Repo) -> None:
    there = start(project)
    there.git("mv", "docs/lost.md", "lost.md")  # linked now, but in the root
    there.write("AGENTS.md", RULES + " lost.md")
    there.commit()
    better, not_better = say_first(project).splitlines()
    assert "1 note no longer breaks a rule that it broke before." in better
    assert "1 note newly breaks a rule." in not_better


def test_a_note_that_still_breaks_the_same_rule_after_a_move_is_no_news(project: Repo) -> None:
    there = start(project)
    there.git("mv", "docs/lost.md", "docs/deep.md")
    there.commit()
    assert "a rule" not in say_first(project)


def test_only_notes_that_broke_a_rule_and_are_gone_count_as_that(project: Repo) -> None:
    """
    Not one that followed the rules, and not one that moved. It is said too when more notes break a rule than before.
    """
    for name in ("old", "older", "moves"):
        project.write(f"docs/{name}.md", f"{name} " * 50)
    project.commit()
    there = start(project)
    there.git("rm", "-q", "docs/old.md", "docs/older.md", "docs/how.md")
    there.git("mv", "docs/moves.md", "docs/moved.md")
    for number in range(4):
        there.write(f"docs/loose-{number}.md", "x")
    there.commit()
    better, not_better = say_first(project).splitlines()
    assert better == "Better: 2 notes that broke a rule are gone."
    assert not_better.endswith(" 4 notes newly break a rule.")


def test_both_sides_are_judged_by_the_settings_of_the_try_out(project: Repo) -> None:
    there = start(project)
    limits = json.loads((there.path / ".home-keeper/config.json").read_text(encoding="utf-8"))
    limits["limits"]["docs/*"] = 200
    there.write(".home-keeper/config.json", json.dumps(limits))
    there.write("docs/plan.md", "plan " * 150)
    there.commit()
    assert read_rows(compare(project))["Notes that follow the rules"] == ["2 of 4", "3 of 4"]


def test_the_row_about_all_words_says_which_notes_it_leaves_out(project: Repo) -> None:
    there = start(project)
    (there.path / ".github").mkdir()
    there.git("mv", "docs/plan.md", ".github/plan.md")
    there.commit()
    before, after = read_rows(compare(project))["Words in the notes that the rules look at"]
    assert int(before.replace(",", "")) - int(after.replace(",", "")) > 2900


def test_settings_that_can_not_be_read_are_named(project: Repo) -> None:
    there = start(project)
    there.write(".home-keeper/config.json", "{")
    there.commit()
    done = project.keeper("try-out", "compare")
    assert (done.returncode, done.stdout) == (2, "")
    assert "not valid JSON" in done.stderr
    assert ".home-keeper/config.json" in done.stderr


# The same every time


def test_work_that_is_not_committed_changes_nothing_and_the_text_is_always_the_same(project: Repo) -> None:
    there = start(project)
    change_plan(there, 500)
    first, all_of_it = compare(project), compare(project, "--all")
    for repo in (project, there):
        repo.write("docs/plan.md", "word " * 9000)
        repo.write("docs/loose.md", "word " * 9000)
        repo.write("AGENTS.md", "docs/loose.md")
        repo.write(".home-keeper/config.json", "{")
    project.git("add", "docs")
    for setting in ("diff.renames=false", "diff.renameLimit=1", "color.ui=always", "log.showSignature=true"):
        project.git("config", *setting.split("="))
    assert compare(project) == compare(there) == first
    assert compare(project.at(project.path / "docs")) == first
    shutil.rmtree(there.path)
    assert compare(project, "--all") == all_of_it


def test_it_changes_nothing_itself(project: Repo) -> None:
    there = start(project)
    change_plan(there, 500)
    before = look(project)
    compare(project)
    assert look(project) == before


def look(project: Repo) -> tuple[list[str], dict[Path, bytes]]:
    asked = (["for-each-ref"], ["status", "--porcelain", "--ignored"])
    files = {path: path.read_bytes() for path in project.path.parent.rglob("*") if path.is_file()}
    return [project.run("git", *args).stdout for args in asked], files


# How long it is


def test_the_short_form_fits_on_one_screen_and_names_the_way_to_the_rest(project: Repo) -> None:
    there = start(project)
    there.write("AGENTS.md", "docs/lost.md " + " ".join(f"docs/part-{number}.md" for number in range(40)))
    for number in range(40):
        there.write(f"docs/part-{number}.md", "part " * (number + 1) * 10)
    there.write("docs/loose.md", "x")
    there.write("docs/other.md", "x")
    there.commit()
    said = compare(project)
    assert sum(len(line) // 80 + 1 for line in said.splitlines()) <= 24
    assert "docs/part-39.md" in said
    assert "docs/part-0.md" not in said
    more = said.splitlines()[-1].partition(": ")[2]
    assert more == "home_keeper.py try-out compare --all"
    assert "docs/part-0.md" in compare(project, "--all")


def test_long_paths_and_all_that_can_be_said_fit_on_one_screen_too(project: Repo) -> None:
    long = "a-very-long-name-for-a-folder/" * 3
    there = start(project)
    there.write("AGENTS.md", "docs/lost.md " + " ".join(f"{long}part-{number}.md" for number in range(9)))
    for number in range(9):
        there.write(f"{long}part-{number}.md", "part " * (number + 1) * 1000)
    there.commit()
    said = compare(project)
    assert sum(len(line) // 80 + 1 for line in said.splitlines()) <= 24
    assert "part-8.md |" in said
    assert long not in said
    assert f"| {long}part-8.md |" in compare(project, "--all")


# Links and names


@NEEDS_LINKS
def test_a_note_that_became_a_link_to_another_one_is_still_read(project: Repo) -> None:
    project.write("CLAUDE.md", RULES)
    project.commit()
    there = start(project)
    (there.path / "CLAUDE.md").unlink()
    (there.path / "CLAUDE.md").symlink_to("AGENTS.md")
    there.commit()
    said = compare(project, "--all")
    assert read_rows(said)["CLAUDE.md"] == ["now a link", "7", ""]
    assert "no longer sent" not in said


@NEEDS_LINKS
@pytest.mark.parametrize("commits", [1, 2])
def test_a_note_that_left_a_link_in_its_old_place_moved(project: Repo, commits: int) -> None:
    there = start(project)
    there.git("mv", "docs/plan.md", "docs/deep.md")
    if commits == 2:
        there.commit()
    (there.path / "docs/plan.md").symlink_to("deep.md")
    there.commit()
    said = compare(project, "--all")
    assert read_rows(said)["docs/deep.md"] == ["moved from docs/plan.md", "3,000", "3,000"]
    assert "docs/plan.md" not in read_rows(said)
    assert "no longer sent" not in said


@NEEDS_LINKS
def test_two_notes_that_became_links_to_one_new_note_did_not_move(project: Repo) -> None:
    there = start(project)
    there.write("docs/all.md", "all " * 50)
    for name in ("plan.md", "how.md"):
        (there.path / "docs" / name).unlink()
        (there.path / "docs" / name).symlink_to("all.md")
    there.commit()
    rows = read_rows(compare(project))
    assert [rows[f"docs/{name}.md"][0] for name in ("all", "plan", "how")] == ["new", "now a link", "now a link"]


@NEEDS_LINKS
def test_a_link_that_became_a_note_was_read_before_too(project: Repo) -> None:
    (project.path / "CLAUDE.md").symlink_to("AGENTS.md")
    project.commit()
    there = start(project)
    (there.path / "CLAUDE.md").unlink()
    there.write("CLAUDE.md", "@AGENTS.md\n")
    there.commit()
    said = compare(project)
    assert "there already" not in said
    assert read_rows(said)["CLAUDE.md"] == ["new", "", "1"]


@NEEDS_LINKS
def test_rules_outside_the_project_are_named_and_not_denied(project: Repo) -> None:
    (project.path.parent / "shared.md").write_text("Read docs/plan.md", encoding="utf-8")
    (project.path / "AGENTS.md").unlink()
    (project.path / "AGENTS.md").symlink_to("../shared.md")
    project.commit()
    there = start(project)
    said = compare(project)
    assert "no rules for agents" not in said
    assert "words aren't counted: AGENTS.md" in said
    (there.path / "AGENTS.md").unlink()
    there.write("AGENTS.md", RULES)
    there.commit()
    said = compare(project)
    assert "there were no rules" not in said
    assert "words aren't counted: AGENTS.md (only before)" in said


@NEEDS_LINKS
def test_notes_outside_the_project_and_in_a_submodule_are_named(project: Repo) -> None:
    library = project.at(project.path / "library")
    library.write("guide.md", "guide " * 50)
    library.git("init", "-q")
    library.commit()
    for number in range(4):
        (project.path / f"docs/out-{number}.md").symlink_to("../../out.md")
    project.write("docs/unread.md", "x")
    (project.path / "docs/unread-link.md").symlink_to("../../out.md")
    outside = ["library/guide.md", *(f"docs/out-{number}.md" for number in range(4))]
    project.write("AGENTS.md", f"{RULES}{' '.join(outside)} ../plain.md docs/none.md\n")
    project.commit()
    start(project)
    said = compare(project)
    assert "words aren't counted: docs/out-0.md, docs/out-1.md and 3 more." in said
    details = compare(project, "--all").rpartition("words aren't counted:\n")[2]
    assert [line[4:] for line in details.split("\n\n")[0].splitlines()] == sorted(outside)
    assert "aren't counted" not in compare_without_links(project)


def compare_without_links(project: Repo) -> str:
    """
    A new try-out from the same project, in which the rules name nothing outside.
    """
    project.keeper("try-out", "remove", "--apply")
    project.write("AGENTS.md", RULES)
    project.commit()
    start(project)
    return compare(project)


@NEEDS_LINKS
def test_links_count_as_they_do_for_the_reading_map(project: Repo) -> None:
    (project.path / "CLAUDE.md").symlink_to("docs/rules/agents.md")
    (project.path / "more").symlink_to("docs/rules")
    (project.path / "ring.md").symlink_to("ring.md")
    project.write(
        "docs/rules/agents.md", "\ufefffour words @near.md more/far.md @../../data.json ring.md ../../../out.md"
    )
    project.write("docs/rules/near.md", "x x x")
    project.write("docs/rules/far.md", "x x x x")
    project.write("data.json", "x" * 800)
    project.write("picture.md", "\0")
    project.write("README.md", "docs/lost.md")
    project.write("docs/how.md", "../README.md ../picture.md how")
    project.commit()
    before = count_with_reading_map(project)
    there = start(project)
    after = count_with_reading_map(there)
    rows = read_rows(compare(project))
    assert rows["Words that load by themselves"] == [before["Loads by itself"], after["Loads by itself"]]
    assert rows["Words that agents are sent to read"] == [before["Together"], after["Together"]]


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("data.json", b'{"a":1}\r\n' * 3000),
        ("data.txt", ("\u00e9" * 5000 + "\0").encode()),  # its first 8000 letters are more bytes than Git looks at
        ("data.txt", b"\xe9" * 7000 + b"\0"),  # no UTF-8
    ],
)
def test_other_files_count_as_they_do_for_the_reading_map(project: Repo, name: str, content: bytes) -> None:
    (project.path / name).write_bytes(content)
    project.write("AGENTS.md", f"{RULES}@{name}\n")
    project.commit()
    before = count_with_reading_map(project)
    start(project)
    assert read_rows(compare(project))["Words that load by themselves"][0] == before["Loads by itself"]


def test_an_accent_that_is_written_in_two_ways_leads_to_the_same_note(project: Repo) -> None:
    project.write("docs/caf\u00e9.md", "x " * 500)
    project.write("AGENTS.md", f"{RULES}`docs/cafe\u0301.md`\n")
    project.commit()
    before = count_with_reading_map(project)["Together"]
    start(project)
    assert before == "3,608"
    assert read_rows(compare(project))["Words that agents are sent to read"][0] == before


def test_a_link_with_wrong_capitals_leads_nowhere_on_every_computer(project: Repo) -> None:
    project.write("AGENTS.md", RULES.replace("docs/plan.md", "docs/Plan.md"))
    project.commit()
    start(project)
    assert read_rows(compare(project))["Words that agents are sent to read"][0] == "107"


def test_a_name_with_an_accent_and_a_space_is_shown_as_it_is(project: Repo) -> None:
    there = start(project)
    there.write("docs/mein café.md", "x")
    there.commit()
    assert read_rows(compare(project, "--all"))["docs/mein café.md"] == ["new", "", "1"]


@pytest.mark.skipif(os.name == "nt", reason="Windows has no such names")
def test_a_name_can_not_break_the_table(project: Repo) -> None:
    there = start(project)
    there.write("docs/one|two\nthree.md", "x")
    there.commit()
    assert "\n| docs/one\\|two three.md | new |  | 1 |\n" in compare(project, "--all")


# When there is nothing to compare


def test_without_a_try_out_it_says_how_to_start_one(project: Repo) -> None:
    said = compare(project)
    assert "There is no try-out here" in said
    assert "try-out start" in said


@pytest.mark.parametrize("name", ["home-keeper-try-out", "before-home-keeper"])
def test_a_branch_that_is_gone_is_named(project: Repo, name: str) -> None:
    there = start(project)
    branches = project.run("git", "for-each-ref", "--format=%(refname:short)", f"refs/heads/{name}-*").stdout.split()
    there.git("switch", "-q", "--detach")
    project.git("branch", "-q", "-D", *branches)
    done = project.keeper("try-out", "compare")
    assert (done.returncode, done.stdout) == (2, "")
    assert f"{branches[0]} is gone" in done.stderr


def test_a_try_out_that_was_stopped_has_nothing_to_compare(project: Repo) -> None:
    start(project)
    mark = project.run("git", "for-each-ref", "--format=%(refname)", "refs/home-keeper").stdout.strip()
    project.git("update-ref", mark, "HEAD")  # where it is until the setup is in
    done = project.keeper("try-out", "compare")
    assert (done.returncode, done.stdout) == (2, "")
    assert "stopped while it was being made" in done.stderr
    assert "try-out remove" in done.stderr


def test_a_project_without_rules_for_agents_can_be_compared(project: Repo) -> None:
    project.git("rm", "-q", "AGENTS.md")
    project.commit()
    there = start(project)
    better, not_better = say_first(project).splitlines()
    assert better == NOTHING
    assert not_better == "Not better: There are still no rules for agents, so nothing leads the AI to a note."
    there.write("AGENTS.md", "Read docs/how.md")
    there.commit()
    better, not_better = say_first(project).splitlines()
    assert "There are rules for agents now." in better
    assert "The AI now finds 1 note that it didn't find before, 100 words." in better
    assert not_better.startswith(f"Not better: The AI reads more {AT_THE_START}, 2 words now and 0 before.")
    assert f"{WHEN_NEEDED} more to read, 102 words now and 0 before. It comes from" in not_better
