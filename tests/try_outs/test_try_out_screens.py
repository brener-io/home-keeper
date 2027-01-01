"""
The two screens of a try-out: the plan before anything is made, and what came of it.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

import pytest
from conftest import Repo
from programs import NEEDS_LINKS
from with_try_outs import find_folder

PLAN = """\
╔══════════════════════════════════════════════════════════════════════╗
║ HOMEKEEPER                                         1 of 2 · THE PLAN ║
╠══════════════════════════════════╤═══════════════════════════════════╣
║ YOUR NOTES NOW                   │ WHAT WILL HAPPEN                  ║
╟──────────────────────────────────┼───────────────────────────────────╢
║ your-project/                    │                                   ║
║ ├── AGENTS.md        2,400 words │ 1  shorten to about 600 words     ║
║ ├── PLAN.md          3,000 words │ 2  move to docs/, shorten to 900  ║
║ ├── notes-old.md       900 words │ 3  remove, it's finished          ║
║ ├── README.md          300 words │    stays as it is                 ║
║ └── docs/                        │ 4  add ideas.md, for new ideas    ║
║                                  │                                   ║
║ your code                        │    not touched                    ║
╟──────────────────────────────────┴───────────────────────────────────╢
║ WHERE IT HAPPENS                                                     ║
║                                                                      ║
║   main ──●──●──●            your own folder: nothing changes here    ║
║                │                                                     ║
║                ├── [S]      starting point: your way back            ║
║                │                                                     ║
║                └──○──○──○   the try-out: a folder next to yours      ║
╠══════════════════════════════════════════════════════════════════════╣
║ [1] Try it    [2] Change the plan    [3] Stop                        ║
╚══════════════════════════════════════════════════════════════════════╝
"""
STEPS: list[dict[str, object]] = [
    {"note": "AGENTS.md", "do": "shorten", "words": 600},
    {"note": "PLAN.md", "do": "move", "to": "docs/plan.md", "words": 900},
    {"note": "notes-old.md", "do": "remove", "why": "finished"},
    {"note": "docs/ideas.md", "do": "add", "why": "ideas"},
]


def write_plan(words: int) -> str:
    """
    With a title and no word twice, so that a part of it can be recognised.
    """
    return "\n".join(["# Plan", *(f"plan{number}" for number in range(words - 2))])


@pytest.fixture
def project(tmp_path: Path) -> Repo:
    """
    The one of the drawing that the owner agreed on.
    """
    path = tmp_path.resolve() / "work" / "your-project"
    path.mkdir(parents=True)
    repo = Repo(path)
    repo.env["COLUMNS"] = "80"
    repo.git("init", "-q", "-b", "main")
    repo.write("AGENTS.md", "Read PLAN.md " + "rule " * 2398)
    repo.write("PLAN.md", write_plan(3000))
    repo.write("notes-old.md", "old " * 900)
    repo.write("README.md", "read " * 300)
    repo.write("code.py", "x = 1\n")
    repo.commit()
    return repo


def ask_for_plan(repo: Repo, steps: object, *more: str, columns: int = 80, **settings: object) -> tuple[int, str, str]:
    """
    The plan goes in a file beside the project, as an agent does it.
    """
    file = repo.path.parent / "plan.json"
    said = {"notes": steps, **({"settings": settings} if settings else {})}
    file.write_text(json.dumps(said), encoding="utf-8")
    done = repo.keeper("try-out", "plan", str(file), *more, env={"COLUMNS": str(columns)})
    file.unlink()
    return done.returncode, done.stdout, done.stderr


def draw_plan(repo: Repo, steps: object, *more: str, columns: int = 80, **settings: object) -> str:
    code, drawn, wrong = ask_for_plan(repo, steps, *more, columns=columns, **settings)
    assert (code, wrong) == (0, "")
    return drawn


def test_the_plan_looks_as_the_owner_agreed(project: Repo) -> None:
    assert draw_plan(project, STEPS) == PLAN


def read_happens(drawn: str) -> dict[str, str]:
    """
    What happens to each note, by its name in the left half. Lines that go on are put together.
    """
    found: dict[str, str] = {}
    name = ""
    for line in drawn.splitlines():
        if line.count("║") != 2 or line.count(" │ ") < 1:
            continue
        left, _, right = line.strip("║").rpartition(" │ ")
        words = left.replace("│", " ").replace("├──", " ").replace("└──", " ").split()
        name = words[0] if words else name
        found[name] = " ".join(f"{found.get(name, '')} {right}".split())
    return found


def test_a_note_that_only_gets_a_line_or_a_part_of_another_one_does_not_stay_as_it_is(project: Repo) -> None:
    """
    The setup adds its line to the rules for agents.
    """
    project.write("docs/how.md", "how " * 100)
    project.write("docs/old.md", "old " * 100)
    project.write("README.md", "See docs/how.md and docs/old.md")
    project.commit()
    steps = [
        {"note": "PLAN.md", "do": "shorten", "words": 500, "to": ["docs/how.md", "docs/new.md"]},
        {"note": "docs/new.md", "do": "add", "why": "parts"},
        {"note": "docs/old.md", "do": "join", "to": "docs/how.md"},
        {"note": "README.md", "do": "fix"},
        {"note": "AGENTS.md", "do": "shorten", "words": 700},
        {"note": "notes-old.md", "do": "leave"},
    ]
    happens = read_happens(draw_plan(project, steps, root_allow=["AGENTS.md", "README.md", "PLAN.md"]))
    assert happens["PLAN.md"] == "1 shorten to about 500 words, the rest to docs/how.md and docs/new.md"
    assert happens["docs/"] == "2 add new.md, with parts of other notes"
    assert happens["old.md"] == "3 join with docs/how.md"
    assert happens["how.md"] == "gets text from 1 and 3"
    assert happens["README.md"] == "4 small corrections"
    assert happens["notes-old.md"] == "stays, though it's out of place"
    project.write("AGENTS.md", "# Rules\n")
    project.commit()
    steps = [step for step in STEPS if step["note"] != "AGENTS.md"]
    assert read_happens(draw_plan(project, steps))["AGENTS.md"] == "gets one line from the setup"


@NEEDS_LINKS
@pytest.mark.parametrize("is_there", [True, False])
def test_the_note_that_gets_the_line_is_the_one_that_a_start_gives_it_to(project: Repo, is_there: bool) -> None:
    """
    AGENTS.md leads to a file outside the project, which the setup never writes in. With that file gone, CLAUDE.md is
    next.
    """
    if is_there:
        project.write("../shared.md", "# Shared\n")
    (project.path / "AGENTS.md").unlink()
    (project.path / "AGENTS.md").symlink_to("../shared.md")
    project.write("CLAUDE.md", "# Rules\n")
    project.commit()
    happens = read_happens(draw_plan(project, STEPS[1:]))["CLAUDE.md"]
    done = project.keeper("try-out", "start")
    assert (done.returncode, done.stderr) == (0, "")
    (folder,) = project.path.parent.glob("your-project-*")
    got_the_line = (folder / "CLAUDE.md").read_text(encoding="utf-8") != "# Rules\n"
    assert got_the_line != is_there
    assert happens == ("gets one line from the setup" if got_the_line else "stays as it is")


def look(repo: Repo) -> dict[str, bytes]:
    """
    Every file of the project, those of Git included, and what stands beside it.
    """
    inside = {str(file): file.read_bytes() for file in repo.path.rglob("*") if file.is_file()}
    return {**inside, **{str(beside): b"" for beside in repo.path.parent.iterdir()}}


def test_drawing_the_plan_changes_nothing(project: Repo) -> None:
    before = look(project)
    draw_plan(project, STEPS)
    assert look(project) == before


@pytest.mark.parametrize(
    ("steps", "reason"),
    [
        ([*STEPS, {"note": "gone.md", "do": "remove"}], "step 5, gone.md, isn't there"),
        (STEPS[1:], "left out: AGENTS.md is 2400 words"),
        ([*STEPS, {"note": "PLAN.md", "do": "fix"}], "PLAN.md has more than one step"),
        (
            [{"note": "AGENTS.md", "do": "shorten", "words": 2400}, *STEPS[1:]],
            "AGENTS.md, has 2,400 words, so 2,400 isn't shorter",
        ),
        ([{"note": "AGENTS.md", "do": "shorten"}, *STEPS[1:]], "it needs words"),
        ([*STEPS, {"note": "README.md", "do": "burn"}], 'must have a "do" that is one of shorten, move'),
        ([*STEPS, {"note": "README.md", "do": "move", "to": "../README.md"}], "from the root of this project"),
        ([*STEPS, {"note": "README.md", "do": "move", "to": "AGENTS.md"}], "AGENTS.md would be there twice"),
        ([*STEPS, {"note": "README.md", "do": "join", "to": "PLAN.md"}], "which isn't there after this plan"),
        ([*STEPS, {"note": "README.md", "do": "add"}], "is there already"),
        ("AGENTS.md", 'with a list "notes"'),
        (["AGENTS.md"], 'step 1 must be an object with the path of a "note"'),
    ],
)
def test_a_plan_that_does_not_fit_the_notes_is_refused_with_the_reason(
    project: Repo, steps: object, reason: str
) -> None:
    code, drawn, wrong = ask_for_plan(project, steps)
    assert (code, drawn) == (2, "")
    assert reason in wrong


def test_a_note_that_is_not_committed_is_no_part_of_the_plan(project: Repo) -> None:
    project.write("loose.md", "loose\n")
    _, _, wrong = ask_for_plan(project, [*STEPS, {"note": "loose.md", "do": "remove"}])
    assert "loose.md, isn't committed" in wrong


def test_words_of_the_agent_never_get_on_the_screen(project: Repo) -> None:
    for step in ({"why": "Secret Name left"}, {"why": "finished", "about": "Secret Name"}):
        code, drawn, wrong = ask_for_plan(project, [*STEPS[:2], {**STEPS[2], **step}])
        assert (code, drawn) == (2, "")
        assert "Secret" not in wrong


def test_no_plan_is_drawn_where_a_try_out_can_not_start(project: Repo) -> None:
    """
    [1] Try it has to work.
    """
    project.git("checkout", "-q", "--detach")
    code, drawn, wrong = ask_for_plan(project, STEPS)
    assert (code, drawn) == (2, "")
    assert "branch" in wrong
    project.git("checkout", "-q", "main")
    assert project.keeper("try-out", "start").returncode == 0
    code, drawn, _ = ask_for_plan(project, STEPS)
    assert code == 0
    assert "There is a try-out here already" in drawn
    assert "Try it" not in drawn


@pytest.mark.parametrize("text", ["", "{", "[]", '{"notes": [], "other": 1}', "\xff"])
def test_a_file_that_holds_no_plan_is_refused(project: Repo, text: str) -> None:
    file = project.path.parent / "plan.json"
    file.write_bytes(text.encode("latin-1"))
    for path in (file, file.parent, file.parent / "none.json"):
        done = project.keeper("try-out", "plan", str(path))
        assert (done.returncode, done.stdout) == (2, "")
        assert done.stderr.startswith("home-keeper: ")
        assert "Traceback" not in done.stderr


def measure(line: str) -> int:
    """
    The room in a window, worked out apart from the script: letters of East Asia and pictures are twice as wide.
    """
    return sum(2 if unicodedata.east_asian_width(letter) in "WF" else 1 for letter in line)


def insist_it_is_straight(drawn: str, width: int) -> None:
    assert {measure(line) for line in drawn.splitlines()} == {width}


LONG = "what-we-decided-about-the-new-address-book-in-march.md"
WIDE_NAMES = [
    "docs/\u8a08\u753b\u8a08\u753b\u8a08\u753b\u8a08\u753b\u8a08\u753b\u8a08\u753b\u8a08\u753b\u8a08\u753b\u8a08\u753b.md",
    "docs/\U0001f680 launch.md",
    "docs/cafe\u0301.md",
    f"docs/{LONG}",
    f"docs/a/very/deep/folder/that/goes/on/and/on/for/ever/{LONG}",
]


@pytest.mark.parametrize("columns", [20, 40, 57, 71, 72, 200])
def test_all_lines_are_equally_long_whatever_the_names_and_the_window(project: Repo, columns: int) -> None:
    for name in WIDE_NAMES:
        project.write(name, "word " * 50)
    project.write("README.md", " ".join(f"[x](<{name}>)" for name in WIDE_NAMES))
    project.commit()
    steps = [*STEPS, {"note": WIDE_NAMES[0], "do": "move", "to": "docs/a/very/deep/folder/that/goes/on/and/on/p.md"}]
    drawn = draw_plan(project, steps, columns=columns)
    insist_it_is_straight(drawn, max(40, min(columns, 72)))
    assert "caf\u00e9.md" in drawn
    assert "launch.md" in drawn


def test_a_long_name_keeps_its_start_and_its_end(project: Repo) -> None:
    project.write(f"docs/{LONG}", "word " * 50)
    project.write("README.md", f"docs/{LONG}")
    project.commit()
    drawn = draw_plan(project, STEPS)
    assert "what-we-dec...n-march.md" in drawn
    assert "50 words" in drawn


def test_in_a_narrow_window_the_halves_go_below_each_other(project: Repo) -> None:
    drawn = draw_plan(project, STEPS, columns=60)
    assert drawn.index("your code") < drawn.index("WHAT WILL HAPPEN") < drawn.index("WHERE IT HAPPENS")
    assert "1  AGENTS.md: shorten to about 600 words" in drawn
    assert "4  docs/: add ideas.md, for new ideas" in drawn
    assert "   README.md: stays as it is" in drawn


def fill_with_notes(repo: Repo) -> list[dict[str, object]]:
    """
    Thirty more notes, the last ones the longest, and a plan that shortens fourteen of them.
    """
    names = [f"docs/n{number:02}.md" for number in range(30)]
    for number, name in enumerate(names):
        repo.write(name, "word " * (100 + number))
    repo.write("README.md", " ".join(names))
    repo.commit()
    return [*STEPS, *({"note": name, "do": "shorten", "words": 50} for name in names[:14])]


def test_with_many_notes_the_plan_shows_what_changes_most_and_how_to_see_the_rest(project: Repo) -> None:
    steps = fill_with_notes(project)
    drawn = draw_plan(project, steps)
    assert "PLAN.md" in drawn
    assert "18 shorten to about 50 words" in " ".join(drawn.split())
    assert "n00.md" not in drawn
    assert "n29.md" not in drawn
    assert "Not shown: 8 smaller changes and 17 other notes." in drawn
    assert "[4] Show all notes" in drawn
    everything = draw_plan(project, steps, "--all")
    assert all(f"n{number:02}.md" in everything for number in range(30))
    assert "Not shown" not in everything
    assert "Show all notes" not in everything
    insist_it_is_straight(drawn, 72)


RESULT = """\
╔══════════════════════════════════════════════════════════════════════╗
║ HOMEKEEPER                                       2 of 2 · THE RESULT ║
╠══════════════════════════════════════════════════════════════════════╣
║ Better: The AI has less to read, 1,500 words now and 5,400 before. 1 ║
║ note that broke a rule is gone. Fewer notes break a rule, 1 now and  ║
║ 3 before.                                                            ║
║ Not better: Nothing that can be counted.                             ║
║ There is no plan to compare it with, so nobody can tell if all of it ║
║ is done.                                                             ║
╟──────────────────────────────────┬───────────────────────────────────╢
║ BEFORE                           │ AFTER                             ║
╟──────────────────────────────────┼───────────────────────────────────╢
║ your-project/                    │ your-project/                     ║
║ ├── AGENTS.md              2,400 │ ├── AGENTS.md      600  shortened ║
║ ├── notes-old.md             900 │ ├── README.md      300            ║
║ ├── PLAN.md                3,000 │ └── docs/                         ║
║ └── README.md                300 │     ├── ideas.md    20  new       ║
║                                  │     └── plan.md    900  moved     ║
╟──────────────────────────────────┴───────────────────────────────────╢
║ WHAT THE AI HAS TO READ                                              ║
║                                                                      ║
║   before ████████████████████████  5,400 words                       ║
║   after  ███████░░░░░░░░░░░░░░░░░  1,500 words                       ║
╟──────────────────────────────────────────────────────────────────────╢
║ YOUR WAY BACK                                                        ║
║                                                                      ║
║   now      remove the try-out, and nothing has changed               ║
║   later    go back to [S], your notes as they were                   ║
╠══════════════════════════════════════════════════════════════════════╣
║ [1] Keep all    [2] Keep all except...    [3] Keep nothing           ║
╚══════════════════════════════════════════════════════════════════════╝
"""


def start(repo: Repo) -> Repo:
    """
    The folder of a new try-out.
    """
    done = repo.keeper("try-out", "start")
    assert (done.returncode, done.stderr) == (0, "")
    return repo.at(find_folder(repo))


def read(drawn: str) -> str:
    """
    Its text as one line, for a sentence that goes on.
    """
    return " ".join(drawn.replace("║", " ").split())


def draw_result(repo: Repo, *more: str, columns: int = 80) -> str:
    done = repo.keeper("try-out", "result", *more, env={"COLUMNS": str(columns)})
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def test_the_result_looks_as_the_owner_agreed(project: Repo) -> None:
    there = start(project)
    there.write(".home-keeper/work/try-out/plan.json", json.dumps({"notes": STEPS}))
    there.write("AGENTS.md", "Read docs/plan.md " + "rule " * 598)
    commit_all(there, "1: Shorten the rules")
    there.git("rm", "-q", "PLAN.md")
    there.write("docs/plan.md", write_plan(900))
    commit_all(there, "2: Move the plan")
    there.git("rm", "-q", "notes-old.md")
    commit_all(there, "3: Remove what is finished")
    there.write("docs/ideas.md", "idea " * 20)
    commit_all(there, "4: Add a note for ideas")
    assert draw_result(project) == RESULT


def commit_all(there: Repo, message: str) -> None:
    """
    As the agent does it for each number of the plan, without the hook.
    """
    there.git("add", "--all")
    there.git("commit", "-q", "--no-verify", "-m", message)


def test_drawing_the_result_changes_nothing(project: Repo) -> None:
    start(project)
    before = look(project)
    draw_result(project)
    assert look(project) == before


def test_the_result_begins_with_what_is_better_and_what_is_not(project: Repo) -> None:
    there = start(project)
    drawn = read(draw_result(project))
    first = "THE RESULT ╠══════════════════════════════════════════════════════════════════════╣ Better: Nothing that"
    assert first in drawn
    assert drawn.index("Not better: The AI has about as much to read") < drawn.index("BEFORE")
    there.write("AGENTS.md", "Read PLAN.md and notes-old.md " + "rule " * 2395)
    there.commit()
    drawn = draw_result(project)
    assert read(drawn).index("Not better: The AI has more to read") < read(drawn).index("BEFORE")
    insist_it_is_straight(drawn, 72)


def test_one_word_is_not_words_on_both_screens(project: Repo) -> None:
    project.write("AGENTS.md", "Short!")
    project.commit()
    steps = [{"note": "PLAN.md", "do": "shorten", "words": 1}, STEPS[2]]
    happens = read_happens(draw_plan(project, steps, root_allow=["AGENTS.md", "README.md", "PLAN.md"]))
    assert happens["PLAN.md"] == "1 shorten to about 1 word"
    start(project)
    assert re.search(r"before .* 1 word ", draw_result(project))


def test_the_result_has_the_figures_of_the_comparison(project: Repo) -> None:
    """
    Nothing is counted in a second way, and what the figures don't show is said in the same words.
    """
    there = start(project)
    there.write("PLAN.md", write_plan(1234))
    there.write("AGENTS.md", "Read PLAN.md and notes-old.md")
    there.commit()
    compared = project.keeper("try-out", "compare").stdout
    before, after = re.findall(r"agents are sent to read \| ([\d,]+) \| ([\d,]+)", compared)[0]
    drawn = draw_result(project)
    assert f"  {before} words" in drawn
    assert f"  {after} words" in drawn
    explained = "The AI now finds 1 note that it didn't find before, 900 words."
    assert explained in compared
    assert explained in read(drawn)


def test_with_many_notes_the_result_shows_what_changed_most(project: Repo) -> None:
    fill_with_notes(project)
    there = start(project)
    for number in range(14):
        there.write(f"docs/n{number:02}.md", "word " * 50)
    there.write("PLAN.md", write_plan(900))
    there.commit()
    drawn = draw_result(project)
    assert "PLAN.md" in drawn
    assert "n13.md" in drawn
    assert "n00.md" not in drawn
    assert re.search(r"Not shown: \d+ smaller changes and \d+ other notes\.", drawn)
    assert "Show all notes" in drawn
    everything = draw_result(project, "--all")
    assert all(f"n{number:02}.md" in everything for number in range(30))
    assert "Not shown" not in everything


def test_only_what_works_can_be_chosen(project: Repo) -> None:
    """
    Without a number, there is nothing to leave out.
    """
    there = start(project)
    assert "[1] Keep all    [2] Keep nothing" in draw_result(there)
    branch = there.run("git", "branch", "--show-current").stdout.strip()
    there.git("checkout", "-q", "--detach")
    project.git("checkout", "-q", branch)
    drawn = draw_result(project)
    assert "Keep all" not in drawn
    assert "Keep nothing" not in drawn
    assert "[1] Decide later" in drawn
    assert f"{branch} is open in" in read(drawn)


def test_once_all_of_it_is_in_your_branch_only_the_removal_is_left_to_choose(project: Repo) -> None:
    there = start(project)
    there.write("PLAN.md", write_plan(900))
    there.git("commit", "-q", "--no-verify", "-am", "1: Shorten the plan")
    assert "[2] Keep all except..." in draw_result(project)
    done = project.keeper("try-out", "keep", "--apply")
    assert (done.returncode, done.stderr) == (0, "")
    project.git("merge", "-q", there.run("git", "branch", "--show-current").stdout.strip())
    drawn = draw_result(project)
    assert "[1] Remove the separate folder " in drawn
    assert "[2]" not in drawn
    assert "now all of it is in main, so the separate folder can go later go back to [S]" in read(drawn)


def test_work_that_is_not_committed_is_named_but_not_counted(project: Repo) -> None:
    there = start(project)
    assert "isn't committed" not in draw_result(project)
    there.write("PLAN.md", "short")
    drawn = draw_result(project)
    assert "isn't committed" in read(drawn)


def test_without_a_try_out_there_is_no_result(project: Repo) -> None:
    assert "There is no try-out here" in draw_result(project)


@pytest.mark.parametrize("columns", [20, 60, 72])
def test_the_result_is_straight_too_whatever_the_names_and_the_window(project: Repo, columns: int) -> None:
    for name in WIDE_NAMES:
        project.write(name, "word " * 50)
    project.write("README.md", " ".join(f"[x](<{name}>)" for name in WIDE_NAMES))
    project.commit()
    there = start(project)
    there.write(WIDE_NAMES[0], "word " * 12345)
    there.commit()
    drawn = draw_result(project, columns=columns)
    insist_it_is_straight(drawn, max(40, columns))
    assert "12,345  longer" in drawn


@pytest.mark.parametrize("branch", ["master", "develop", "feature/new-basket"])
def test_a_long_branch_name_leaves_room_for_what_stands_beside_it(project: Repo, branch: str) -> None:
    project.git("checkout", "-q", "-b", branch)
    drawn = draw_plan(project, STEPS)
    assert "your own folder: nothing changes here" in drawn
    assert "the try-out: a folder next to yours" in drawn
    assert branch[:3] in drawn


def test_a_refusal_of_very_many_notes_stays_readable(project: Repo) -> None:
    for number in range(60):
        project.write(f"docs/loose{number}.md", "loose\n")
    project.commit()
    code, _, wrong = ask_for_plan(project, STEPS)
    assert code == 2
    assert wrong.count("left out: ") == 20
    assert "and 40 more" in wrong
    assert '"do": "leave"' in wrong
