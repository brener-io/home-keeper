"""
The two screens of a try-out: the plan before anything is made, and what came of it.
"""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path

import pytest
from conftest import Repo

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
    repo.write("PLAN.md", "plan " * 3000)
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
