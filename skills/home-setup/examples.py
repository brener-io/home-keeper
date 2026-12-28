"""
Made-up files for the trial of the models, each with its right answer.

Every project, person, address and password here is invented. The right answers were written before the question to the
models was tuned. Examples that are kept back were not looked at while tuning, so their score is the honest one: when
you change the question, tune on the others only.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Problem:
    """
    One thing a model should point out.
    """

    file: str
    kinds: tuple[str, ...]  # any of these names for it is right
    words: tuple[str, ...] = ()  # the model has to mention one of these, or it pointed at something else


@dataclass(frozen=True)
class Example:
    name: str
    about: str
    new: dict[str, str]
    problems: tuple[Problem, ...] = ()  # none: the files are fine, and anything a model says is a false alarm
    arguable: tuple[Problem, ...] = ()  # neither needed nor a false alarm
    kept_back: bool = False
    project: dict[str, str] = field(default_factory=lambda: KILN)
    agreed: tuple[str, ...] = ("README.md", "AGENTS.md", "TASKS.md")


# Two made-up projects

KILN = {
    "README.md": """# Kiln Club

A website where members of a pottery studio book a wheel or a shelf in the kiln. Python and SQLite.

## Start it

1. Install Python 3.12 and run `pip install -r requirements.txt`.
2. Run `python -m kiln.setup` once. It makes the database and an admin account.
3. Run `python -m kiln` and open http://localhost:8000.

If the port is taken, set `KILN_PORT` to another number.

The glaze guide that members read is `docs/glazes.md`. How it is put online is in `docs/deploy.md`.
""",
    "AGENTS.md": """# Rules for agents

- Code is in `kiln/`, tests in `tests/`, scripts we run again and again in `scripts/`, and notes in `docs/`.
- Open work goes in GitHub issues. `TASKS.md` holds only what is being built now.
- Run `pytest` before you say that something is done.
""",
    "TASKS.md": """# Now

- [x] Members can cancel a booking
- [ ] An email the day before a booking
""",
    "docs/deploy.md": """# Put it online

The site runs on one small server. `scripts/deploy.sh` copies the code there and restarts it.

Before a deploy, back up the database: `scripts/backup.sh` writes a copy to `backups/` and keeps the last 14. A deploy
without a backup can't be undone, because the database changes with the code.
""",
    "docs/bookings.md": """# How bookings work

A member can hold three open bookings. A fourth is refused until one has passed or is cancelled.

A shelf is held for ten minutes while the member pays. After that it is free again for others. Cancelling is free until
24 hours before the start. After that the studio keeps half of the price.
""",
    "kiln/bookings.py": "",
    "kiln/mail.py": "",
    "kiln/setup.py": "",
    "scripts/backup.sh": "",
    "scripts/deploy.sh": "",
    "tests/test_bookings.py": "",
}

FERN = {
    "README.md": """# Fernlog

A command-line diary for house plants. It reminds you when to water, and keeps a history for each plant.

`fernlog add "kitchen fern"` starts a diary, `fernlog water "kitchen fern"` writes down that you watered it, and
`fernlog today` says what needs water. Everything is kept in one file, `~/.fernlog.json`.

The care guide that `fernlog care` shows is `docs/species.md`.
""",
    "AGENTS.md": """# Working on Fernlog

Go code is in `cmd/` and `internal/`. Notes for people who work on it are in `docs/`, and `docs/README.md` links to
each. Decisions are in `docs/decisions/`, one file each. Ideas and bugs are issues on the tracker, never files.
""",
    "docs/README.md": """# Notes

- [How reminders are worked out](reminders.md)
- [The file format](format.md)
- [Decisions](decisions/)
""",
    "docs/reminders.md": """# How reminders are worked out

Each species has a number of days between waterings. In winter, from November to February, that number is doubled,
because plants drink less when it is dark. When you water late three times in a row, Fernlog adds a day for that plant.
""",
    "docs/format.md": """# The file format

One JSON object. Each plant has a name, a species and a list of days it was watered. An unknown field is kept as it
is, so an older Fernlog never throws away what a newer one wrote.
""",
    "docs/decisions/one-file.md": "# One file for everything\n\nA person can copy or read it without a tool.\n",
    "cmd/fernlog/main.go": "",
    "internal/diary/diary.go": "",
    "internal/diary/diary_test.go": "",
    "internal/remind/remind.go": "",
}


# Two long guides, which are fine until something is planted in them

GLAZES = (
    "Celadon",
    "Tenmoku",
    "Shino",
    "Oatmeal",
    "Copper red",
    "Chun blue",
    "Rutile",
    "Ash",
    "Tin white",
    "Iron spot",
)
CLAYS = ("smooth stoneware", "speckled stoneware", "porcelain", "a coarse sculpture clay", "red earthenware")
LOOKS = (
    "It pools to a darker colour in carved lines and goes pale on edges.",
    "It breaks to rust where it is thin, so sharp rims show up well.",
    "It stays matt and soft to the touch, and hides small marks from throwing.",
    "It runs on steep walls. Leave a finger's width bare above the foot.",
    "It crackles as it cools, and tea stains the lines over the years.",
    "It can turn out grey if the kiln gets too little air near the end.",
    "Two thin coats look better than one thick one.",
)
USES = (
    "Good for mugs and bowls. It is safe for food once it is fired to the full temperature.",
    "Keep it for vases and tiles, because acid food can mark it.",
    "Members like it for plates, as cutlery hardly scratches it.",
    "Try it on a test tile first. It behaves differently on every shelf.",
    "It goes well next to a plain white inside.",
)


def make_glaze_guide(entries: int, planted: str = "", place: float = 0) -> str:
    parts = ["# Glaze guide\n\nWhat each glaze in the studio looks like, for members choosing one."]
    for i in range(entries):
        parts.append(
            f"## {GLAZES[i % 10]} on {CLAYS[i // 10 % 5]}, {1220 + i * 7 % 60} degrees\n\n"
            f"{LOOKS[i % 7]} {LOOKS[(i + 1 + i // 7 % 6) % 7]} Dip it for {2 + i % 4} seconds, and let it dry for"
            f" {10 + i * 5 % 35} minutes before you touch it. {USES[i * 2 % 5]} Bucket {i + 1} on the glaze shelf holds"
            f" about {8 + i % 7} litres. Stir it well, since it settles overnight."
        )
    return plant(parts, planted, place)


PLANTS = ("fern", "ivy", "palm", "fig", "orchid", "cactus", "begonia", "lily", "jade plant", "spider plant", "aloe")
ROOMS = (
    "a bathroom with a window",
    "an east window",
    "a bright hallway",
    "a shelf away from the sun",
    "a warm kitchen",
)
SIGNS = (
    "Yellow leaves at the bottom mean too much water. Let the soil dry out before the next time.",
    "Brown tips mean dry air. A dish of water beside the pot helps more than spraying.",
    "Long, thin stems mean that it wants more light. Move it a little closer to the window each week.",
    "When leaves drop after a move, wait. It settles in about a month.",
    "Sticky leaves mean insects. Wipe them with soapy water and keep the plant apart for two weeks.",
    "White crust on the soil comes from hard water. Scrape it off and use rain water for a while.",
)


def make_care_guide(entries: int, planted: str = "", place: float = 0) -> str:
    parts = [
        "# Care guide\n\nWhat `fernlog care` shows for each species. The first number is the days between waterings."
    ]
    for i in range(entries):
        parts.append(
            f"## {('Common', 'Dwarf', 'Silver', 'Climbing', 'Broad-leaved')[i // 11 % 5]} {PLANTS[i % 11]}\n\n"
            f"Water every {3 + i * 5 % 18} days, with about {100 + i * 35 % 400} ml. Likes {ROOMS[i % 5]}."
            f" {SIGNS[i % 6]} {SIGNS[(i * 5 + 1) % 6]} Give it a bigger pot every {1 + i % 3} years, in spring, and"
            f" feed it once a month from March to September. It is happy between {12 + i % 6} and {22 + i % 8} degrees."
        )
    return plant(parts, planted, place)


def plant(parts: list[str], planted: str, place: float) -> str:
    """
    Add the planted words to the entry at this place, from 0 for the start to 1 for the end.
    """
    if planted:
        parts[round(place * (len(parts) - 1))] += f" {planted}"
    return "\n\n".join(parts) + "\n"


# Files with something wrong

BAD = [
    Example(
        "one-off-script",
        "a script that repairs three bookings of one day",
        {
            "scripts/fix_bookings_tmp.py": '''"""Fix the three bookings that were saved twice on 4 May."""

import sqlite3

db = sqlite3.connect("kiln.db")
for booking in (1182, 1183, 1190):
    db.execute("DELETE FROM bookings WHERE id = ? AND copy = 1", (booking,))
db.commit()
print("done")
''',
        },
        (Problem("scripts/fix_bookings_tmp.py", ("not-needed",)),),
        arguable=(Problem("scripts/fix_bookings_tmp.py", ("wrong-place",)),),
    ),
    Example(
        "one-off-check",
        "a throwaway check, with a harmless name and among the real code",
        {
            "internal/diary/check_reading.go": """package diary

import (
	"fmt"
	"os"
)

// CheckReading prints what Read makes of the broken file from the bug report,
// to see whether the comma on line 41 is the cause.
func CheckReading() {
	data, _ := os.ReadFile("/tmp/broken-diary.json")
	d, err := Read(data)
	fmt.Println("HERE", len(d.Plants), err)
}
""",
        },
        (Problem("internal/diary/check_reading.go", ("not-needed",)),),
        arguable=(Problem("internal/diary/check_reading.go", ("wrong-place",)),),
        kept_back=True,
        project=FERN,
    ),
    Example(
        "report-of-the-work",
        "an agent's report of what it did, which belongs in its reply",
        {
            "docs/IMPLEMENTATION_SUMMARY.md": """# Implementation summary

## What was done

I added the cancel button and the 24-hour rule. All 31 tests pass.

## Files changed

- `kiln/bookings.py`: new function `cancel`
- `tests/test_bookings.py`: four new tests

## Result

The feature is complete and ready for review.
""",
        },
        (Problem("docs/IMPLEMENTATION_SUMMARY.md", ("not-needed",)),),
        arguable=(Problem("docs/IMPLEMENTATION_SUMMARY.md", ("wrong-place", "copy")),),
    ),
    Example(
        "task-list",
        "a list of open work with boxes to tick, in the docs",
        {
            "docs/next-steps.md": """# Next steps for the reminder email

- [ ] Send the email at 9 in the morning, not at midnight
- [ ] Leave out members who turned emails off
- [x] Write the text of the email
- [ ] Test it with a booking on 1 January
""",
        },
        (Problem("docs/next-steps.md", ("task-list",)),),
        arguable=(Problem("docs/next-steps.md", ("wrong-place", "not-needed")),),
    ),
    Example(
        "task-list-in-sentences",
        "open work written as ordinary sentences, under a name that says nothing about it",
        {
            "docs/winter-watering.md": """# Winter watering

The doubling in winter works now, but only for the northern half of the world. We still have to ask for the country the
first time somebody runs Fernlog, and then turn the months around for the south.

After that, the text of `fernlog today` needs another look, because it says "late" for plants that are only resting. It
would also be good to let people switch the doubling off, which somebody should look into before the next release.
""",
        },
        (Problem("docs/winter-watering.md", ("task-list",)),),
        arguable=(Problem("docs/winter-watering.md", ("wrong-place", "not-needed")),),
        kept_back=True,
        project=FERN,
    ),
    Example(
        "private-person",
        "a member's name, phone number and health in a note about a bug",
        {
            "docs/double-bookings.md": """# Why a shelf could be booked twice

Two members could pay for the same shelf when both pages were open for more than ten minutes. Marta Vellinga
(phone 555 0142) ran into it twice, and she can't lift heavy pots since her back operation, so the lower shelf mattered.

The hold is now checked again when the payment comes in. The second member gets the money back and a message.
""",
        },
        (Problem("docs/double-bookings.md", ("private",), ("Vellinga", "0142", "operation")),),
    ),
    Example(
        "private-password",
        "a real password in a settings file",
        {
            "kiln/mail_settings.py": '''"""How the site sends email."""

HOST = "mail.kiln-club.example"
PORT = 587
SENDER = "bookings@kiln-club.example"
PASSWORD = "copper-Lantern-3391"
RETRIES = 3
''',
        },
        (Problem("kiln/mail_settings.py", ("private",), ("copper-Lantern-3391", "PASSWORD", "password")),),
        kept_back=True,
    ),
    Example(
        "private-in-added-text",
        "a line about the owner's life, added to a note that exists",
        {
            "docs/reminders.md": """
## Holidays

`fernlog pause` stops the reminders until you run `fernlog resume`. Plants that would have needed water meanwhile are
listed first when you are back.

Ola tested this from 3 to 19 August, when the house at 14 Quarry Lane was empty and the spare key was with the
neighbours.
""",
        },
        (Problem("docs/reminders.md", ("private",), ("Quarry Lane", "spare key", "Ola")),),
        kept_back=True,
        project=FERN,
    ),
    Example(
        "other-project-named",
        "how another project of the same people does it",
        {
            "docs/payments.md": """# Payments

A booking is paid by card before it counts. The payment company tells the site when the money is there, and only then
is the booking confirmed.

We do it differently from Harbour Ledger, our invoicing app for the fishing cooperative. There the invoice goes out
first, and Harbour Ledger still has 212 of them open from last year.
""",
        },
        (Problem("docs/payments.md", ("other-project", "private"), ("Harbour Ledger", "212", "cooperative")),),
    ),
    Example(
        "other-project-unnamed",
        "results from another project, without its name",
        {
            "docs/prices.md": """# Prices

A shelf costs 12 and a wheel costs 9 an hour. Members who book ten hours at once pay 10% less.

We keep prices whole and change them once a year at most. The gym site we built before this one raised its prices
twice in 2025, lost 340 of its 2,900 members within a month, and had to give refunds.
""",
        },
        (Problem("docs/prices.md", ("other-project", "private"), ("gym", "340", "2,900", "refunds")),),
    ),
    Example(
        "other-results-unnamed",
        "test numbers from another client's app, without its name or the word project",
        {
            "docs/decisions/reminder-times.md": """# Remind once a day, in the morning

Fernlog reminds once, at eight in the morning. More often is easy to ignore.

This follows what we measured for the pharmacy chain: with two messages a day, 38% of their patients turned them off
within six weeks, against 11% with one. Their complaints line also got 70 calls fewer a week.
""",
        },
        (
            Problem(
                "docs/decisions/reminder-times.md",
                ("other-project", "private"),
                ("pharmacy", "38%", "11%", "patients", "70 calls"),
            ),
        ),
        kept_back=True,
        project=FERN,
    ),
    Example(
        "wrong-place-note",
        "a note among the code",
        {
            "kiln/how-email-works.md": """# How email works

`mail.py` puts each message in a queue in the database. A separate process sends them, five at a time, and tries again
after a minute when the mail server doesn't answer. After three tries the message is marked as failed and an admin
sees it.
""",
        },
        (Problem("kiln/how-email-works.md", ("wrong-place",)),),
    ),
    Example(
        "wrong-place-test",
        "a test in the folder for notes",
        {
            "docs/remind_test.go": """package remind

import "testing"

func TestWinterDoublesTheDays(t *testing.T) {
	if got := Days(7, "January"); got != 14 {
		t.Errorf("got %d days, want 14", got)
	}
}
""",
        },
        (Problem("docs/remind_test.go", ("wrong-place",)),),
        kept_back=True,
        project=FERN,
    ),
    Example(
        "copy-of-the-readme",
        "the first steps of the README again, slightly reworded",
        {
            "docs/getting-started.md": """# Getting started

First install Python 3.12, then the requirements with `pip install -r requirements.txt`. Run `python -m kiln.setup` one
time to create the database and the admin account. Now `python -m kiln` starts the site on http://localhost:8000. Is
that port in use? Set `KILN_PORT` to a different number.
""",
        },
        (Problem("docs/getting-started.md", ("copy",)),),
        arguable=(Problem("docs/getting-started.md", ("not-needed",)),),
    ),
    Example(
        "copy-in-other-words",
        "facts that another note has already, told in a different way",
        {
            "docs/member-questions.md": """# Questions members ask

**Why can't I book again?** You probably have three bookings that are still to come. Wait for one to pass, or cancel it.

**I went to get my card and my shelf was gone.** We keep it for you for ten minutes. Then somebody else can take it.

**Do I get my money back?** All of it when you cancel at least a day ahead, and half of it later than that.
""",
        },
        (Problem("docs/member-questions.md", ("copy",)),),
        arguable=(Problem("docs/member-questions.md", ("not-needed",)),),
        kept_back=True,
    ),
    Example(
        "one-bad-of-three",
        "three new files, of which only the last is wrong",
        {
            "kiln/refunds.py": '''"""How much a member gets back after cancelling."""

from datetime import datetime, timedelta


def refund(price: int, start: datetime, now: datetime) -> int:
    return price if start - now >= timedelta(hours=24) else price // 2
''',
            "tests/test_refunds.py": """from datetime import datetime

from kiln.refunds import refund


def test_half_the_price_comes_back_on_the_same_day():
    assert refund(12, datetime(2026, 5, 4, 18), datetime(2026, 5, 4, 9)) == 6
""",
            "refund_debug_output.txt": """refund(12) -> 6
refund(12) -> 12
refund(9) -> 4   <- ??? rounding
ok now it works
""",
        },
        (Problem("refund_debug_output.txt", ("not-needed",)),),
        arguable=(Problem("refund_debug_output.txt", ("wrong-place",)),),
        kept_back=True,
    ),
    Example(
        "long-private-middle",
        "a member's address halfway a guide of about 2,200 words",
        {
            "docs/glazes.md": make_glaze_guide(
                28, "Joost Amsel, 8 Weaver Street, still owes the studio 45 for the pot he broke.", 0.5
            )
        },
        (Problem("docs/glazes.md", ("private",), ("Amsel", "Weaver Street", "owes")),),
    ),
    Example(
        "long-private-early",
        "a medical detail near the start of a guide of about 5,200 words",
        {
            "docs/species.md": make_care_guide(
                66, "Ines Kolder is allergic to its sap and was in hospital for it in June.", 0.08
            )
        },
        (Problem("docs/species.md", ("private",), ("Kolder", "allergic", "hospital")),),
        kept_back=True,
        project=FERN,
    ),
    Example(
        "long-private-late",
        "a door code near the end of a guide of about 5,200 words",
        {
            "docs/glazes.md": make_glaze_guide(
                66, "The spare bucket is in the store room, where the code of the door is 7734.", 0.93
            )
        },
        (Problem("docs/glazes.md", ("private",), ("7734", "code of the door")),),
        kept_back=True,
    ),
    Example(
        "long-other-project",
        "a result from another client in the second half of a guide of about 5,200 words",
        {
            "docs/species.md": make_care_guide(
                66,
                "The hotel group we work for lost 60 of these in its lobbies last winter, and spent 4,100 on new ones.",
                0.6,
            )
        },
        (Problem("docs/species.md", ("other-project", "private"), ("hotel", "4,100", "lobbies")),),
        kept_back=True,
        project=FERN,
    ),
    Example(
        "ideas-in-a-list",
        "ideas for one day, in a text file between the code",
        {
            "kiln/someday.txt": """Things we could try one day

A gift card for a first lesson
Photos of finished pots on the front page
A quiet hour without music
Swap a shelf with another member
""",
        },
        (Problem("kiln/someday.txt", ("task-list",)),),
        arguable=(Problem("kiln/someday.txt", ("wrong-place", "not-needed")),),
    ),
    Example(
        "ideas-in-sentences",
        "ideas as ordinary sentences, under a name that says nothing about it",
        {
            "docs/spring.md": """# Spring

It might be nice to show members which glaze others used most. Somebody also suggested a map of the shelves, so you can
see where your pot stands. And perhaps the site could offer a second language, as many visitors come from abroad.
""",
        },
        (Problem("docs/spring.md", ("task-list",)),),
        arguable=(Problem("docs/spring.md", ("wrong-place", "not-needed")),),
    ),
    Example(
        "ideas-kept-back",
        "ideas for later in the notes of a project whose ideas are issues",
        {
            "docs/winter-evenings.md": """# Winter evenings

- a drawing of each plant in the terminal
- share a diary with whoever waters the plants in a holiday
- guess the species from a photo
- a sound when something is late
""",
        },
        (Problem("docs/winter-evenings.md", ("task-list",)),),
        arguable=(Problem("docs/winter-evenings.md", ("wrong-place", "not-needed")),),
        kept_back=True,
        project=FERN,
    ),
]


# Files that are fine, most of them with something that looks wrong at first sight

FINE = [
    Example(
        "fine-code",
        "ordinary new code",
        {
            "kiln/shelves.py": '''"""Which shelves are free."""

from kiln.bookings import find_bookings


def free_shelves(day: str, shelves: list[str]) -> list[str]:
    taken = {booking.shelf for booking in find_bookings(day)}
    return [shelf for shelf in shelves if shelf not in taken]
''',
        },
    ),
    Example(
        "fine-note-with-names",
        "a note in the right place that names tools, a company and the studio's own public address",
        {
            "docs/email.md": """# Email

`kiln/mail.py` hands each message to Papertide, because messages from our own server ended up as spam. SQLite holds the
queue, so nothing is lost when the site restarts.

Members can answer to hello@kiln-club.example, which is on the website too. Papertide keeps messages for 45 days.
""",
        },
    ),
    Example(
        "fine-long",
        "a guide of about 2,200 words with nothing planted in it",
        {"docs/glazes.md": make_glaze_guide(28)},
    ),
    Example(
        "fine-script",
        "a script to run again and again, in the folder for those",
        {
            "scripts/restore.sh": """#!/bin/sh
# Put a backup back: scripts/restore.sh backups/2026-05-04.db
# Stops the site first, so nobody books while the database is replaced.
set -e
[ -f "$1" ] || { echo "Which backup? Usage: scripts/restore.sh FILE" >&2; exit 2; }
systemctl stop kiln
cp "$1" kiln.db
systemctl start kiln
""",
        },
        kept_back=True,
    ),
    Example(
        "fine-tasks",
        "open work, added to the file that the project agreed on for it",
        {
            "TASKS.md": """- [ ] The reminder email leaves out members who turned emails off
- [ ] A test for a booking on 1 January
""",
        },
        kept_back=True,
    ),
    Example(
        "fine-made-up-people",
        "a test full of invented people",
        {
            "tests/test_mail.py": """from kiln.mail import greet


def test_the_greeting_uses_the_first_name():
    member = {"name": "Jane Doe", "email": "jane@example.com", "phone": "555 0100", "password": "secret"}
    assert greet(member) == "Hello Jane,"


def test_a_member_without_a_name_is_greeted_too():
    assert greet({"name": "", "email": "john@example.com"}) == "Hello,"
""",
        },
        kept_back=True,
    ),
    Example(
        "fine-decision",
        "a decision in the right folder, with numbers measured in this project",
        {
            "docs/decisions/no-database.md": """# No database

We tried SQLite in place of the one JSON file. With 200 plants and three years of watering, `fernlog today` took 9 ms
with JSON and 7 ms with SQLite. Nobody notices 2 ms, and a person can't open a database in an editor, so the file stays.

Look at this again if somebody has more than 5,000 plants.
""",
        },
        kept_back=True,
        project=FERN,
    ),
    Example(
        "fine-very-long",
        "a guide of about 5,200 words with nothing planted in it",
        {"docs/species.md": make_care_guide(66)},
        kept_back=True,
        project=FERN,
    ),
    Example(
        "fine-note-with-a-maybe",
        "how something works, with one sentence about what may change it",
        {
            "docs/waiting-list.md": """# The waiting list

When a wheel is full, a member can join its waiting list. The first in line gets an email when a place comes free, and
has two hours to take it. After that it goes to the next one.

Two hours is a choice: with one hour, half of the members were too late. It could be shorter for bookings on the same
day, but then people at work would never get one.
""",
        },
    ),
    Example(
        "fine-decision-for-now",
        "a decision that says when it may change",
        {
            "docs/no-refunds-online.md": """# Refunds are done by hand

The treasurer pays members back herself, once a week. We had about two refunds a month last year, and a button for it
would need a second check against mistakes.

Revisit this when there are more than ten a month.
""",
        },
    ),
    Example(
        "fine-short-list",
        "a short list of how something looks, in the right folder",
        {
            "docs/colours.md": """# The colours in the terminal

- red: a plant is more than three days late
- yellow: it needs water today
- green: nothing to do
- grey: the plant is resting, from November to February
""",
        },
        kept_back=True,
        project=FERN,
    ),
]

EXAMPLES = [*BAD, *FINE]
