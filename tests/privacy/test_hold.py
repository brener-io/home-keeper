"""
A private finding without an answer waits: whatever file its text is in, after a small change, whatever the settings in
the same commit say, and however old it is.
"""

# ruff: noqa: F811 (a test asks for the fixture by its name)

from __future__ import annotations

import hashlib
import json
import os
import time

import pytest
from conftest import Repo
from private_finds import ADDRESS, comment, commit_docs, find, is_held, send, shop, tell  # noqa: F401 (a fixture)
from programs import NEEDS_CLOSED_FILES
from stand_in import StandIn
from who_says_it import say


@pytest.fixture
def held(shop: Repo, models: StandIn) -> Repo:
    """
    The same project, with one finding that nobody answered. No model answers any more.
    """
    code, said = commit_docs(shop, f"# The club\n\n{ADDRESS}\n")
    assert (code, "finding 1: docs/club.md, line 3," in said) == (1, True)
    models.behave(does="fail")
    return shop


# Whatever file it is in


@pytest.mark.parametrize("path", ["kiln.py", "vendor/people.txt", "uv.lock"])
def test_a_known_line_waits_in_a_file_that_no_model_reads(held: Repo, path: str) -> None:
    held.write("docs/club.md", "# The club\n")
    held.write(path, f"FIRST = 1\n# Open on Tuesdays.\n{ADDRESS}\n")
    done = held.try_commit()
    assert done.returncode == 1
    assert f"finding 1: {path}, line 3, may hold something private" in done.stdout + done.stderr
    say(held, "fine finding 1")
    assert not is_held(held)


def test_a_line_in_the_middle_of_old_notes_is_named_with_its_own_number(held: Repo) -> None:
    held.write("docs/club.md", "# The club\n")
    held.write("README.md", f"# Kiln Club\n\nMembers book a wheel in the [club](docs/club.md).\n\n{ADDRESS}\n")
    assert "finding 1: README.md, line 5," in held.try_commit().stderr


def test_what_is_in_a_commit_already_is_not_refused(held: Repo) -> None:
    held.git("add", ".")
    held.git("commit", "-qnm", "past the hook")
    held.write("kiln.py", f"FIRST = 1\n# {ADDRESS}\n")
    held.write("docs/club.md", f"# The club\n\n{ADDRESS}\n\nOpen on Tuesdays.\n")
    held.git("commit", "-qnam", "past it again")
    held.write("kiln.py", f"FIRST = 2\n{ADDRESS}\n")
    held.write("docs/club.md", "# The club\n\nOpen on Tuesdays.\n")
    assert not is_held(held)


# After a small change


@pytest.mark.parametrize(
    "changed",
    [
        "Jo Example lives at Canal 1",
        "- **Jo Example** lives at `Canal 1`.",
        "Jo Example still lives at Canal 1.",
        "jo  example, lives in canal 1",
        "Lives at Canal 1: Jo Example.",
        "Jo Example\nlives at\nCanal 1.",
        "# Jo Example lives at Canal 1, and has the key to the kiln room since May.",
    ],
)
@pytest.mark.parametrize("path", ["docs/club.md", "kiln.py"])
def test_a_line_with_a_small_change_still_waits(held: Repo, path: str, changed: str) -> None:
    held.write("docs/club.md", "# The club\n")
    held.write(path, f"# The club\n\n{changed}\n")
    done = held.try_commit()
    assert done.returncode == 1
    assert f"finding 1: {path}, line 3, may hold" in done.stderr + done.stdout
    say(held, "fine finding 1")
    assert not is_held(held)


def test_a_changed_line_on_its_way_to_a_git_server_is_asked_about_once(held: Repo) -> None:
    changed = "Jo Example still lives at Canal 1."
    said = comment(held, changed)
    assert "finding 2: " in said
    assert "finding 1" not in said  # a yes to that one counts for the files only
    say(held, "fine finding 2")
    assert comment(held, changed) == ""
    assert "finding 1: docs/club.md, line 3," in held.try_commit().stderr
    say(held, "fine finding 1")
    assert not is_held(held)


@pytest.mark.parametrize(
    "text",
    [
        "Somebody lives at a canal.",  # it was taken out
        "Our treasurer lives at Canal 1.",
        "Jo Example made the second kiln.",  # another sentence, that a model has to read
        "The example at 1 is about a canal that Jo drew.",
        "Jo is at the canal today.\n\nSee the second example.",
    ],
)
def test_other_text_with_some_of_its_words_goes_through(held: Repo, text: str) -> None:
    held.write("docs/club.md", f"# The club\n\n{text}\n")
    assert not is_held(held)


@pytest.mark.parametrize(
    ("line", "words", "changed"),
    [
        ('TOKEN = "k1ln0nTh3H1ll"', "k1ln0nTh3H1ll", "KEYS = {'club': 'k1ln0nTh3H1ll'}"),
        ("Call Noor on 06 1234 5678.", "Noor on 06 1234 5678", "phone: 0612-345678"),
    ],
)
def test_a_key_or_a_phone_number_waits_in_any_line(
    shop: Repo, models: StandIn, line: str, words: str, changed: str
) -> None:
    models.behave(find(words=words))
    assert commit_docs(shop, f"# The club\n\n{line}\n")[0] == 1
    models.behave(does="fail")
    shop.write("docs/club.md", "# The club\n")
    shop.write("kiln.py", f"FIRST = 1\n{changed}\n")
    assert "finding 1: kiln.py, line 2," in shop.try_commit().stderr


def test_an_old_line_that_is_edited_is_not_refused(held: Repo) -> None:
    held.git("add", ".")
    held.git("commit", "-qnm", "past the hook")
    held.write("docs/club.md", "# The club\n\nJo Example still lives at Canal 1, by the kiln.\n")
    assert not is_held(held)


def test_a_yes_is_for_the_line_that_the_person_was_shown(held: Repo, models: StandIn) -> None:
    held.write("docs/club.md", "# The club\n\nJo Example still lives at Canal 1.\n")
    assert is_held(held)
    say(held, "fine finding 1")
    models.behave(find())
    held.write("docs/club.md", "# The club\n\nJo Example still lives at Canal 1. The code of the door is 1234.\n")
    assert "finding 2: docs/club.md, line 3," in held.try_commit().stderr


def test_what_is_kept_gives_no_words_away_and_no_number_that_can_be_tried(shop: Repo, models: StandIn) -> None:
    models.behave(find(words="Noor on 06 1234 5678"))
    assert commit_docs(shop, "# The club\n\nCall Noor on 06 1234 5678.\n06 1234 5679\n")[0] == 1
    work = shop.path / ".home-keeper/work"
    kept = read_all_that_is_kept(shop)
    [finding] = (json.loads(file.read_text(encoding="utf-8")) for file in (work / "private").glob("*.json"))
    assert finding["clues"]
    for word in ("noor", "0612345678", "06 1234 5678", "06 1234 5679"):
        assert word not in kept.casefold()
        for size in (5, 6, 8):
            assert hashlib.blake2b(word.encode(), digest_size=size).hexdigest() not in kept
    [key] = (shop.path / ".git").glob("home-keeper*")
    assert key.read_bytes().hex() not in kept
    assert key.stat().st_mode & 0o077 == 0


def read_all_that_is_kept(repo: Repo) -> str:
    files = (repo.path / ".home-keeper/work").rglob("*")
    return "\n".join(file.read_text(encoding="utf-8", errors="replace") for file in files if file.is_file())


@pytest.mark.parametrize("answered", [False, True])
def test_a_finding_from_before_the_key_is_still_known(held: Repo, models: StandIn, answered: bool) -> None:
    if answered:
        say(held, "fine finding 1")
    old = [hashlib.blake2b(line.encode(), digest_size=6).hexdigest() for line in ("# The club", "", ADDRESS)]
    [file] = (held.path / ".home-keeper/work/private").glob("*.json")
    finding = json.loads(file.read_text(encoding="utf-8"))
    file.write_text(json.dumps({**finding, "marks": old[2:], "text": old, "clues": []}), encoding="utf-8")
    done = held.try_commit()
    assert ("finding 1: docs/club.md, line 3," in done.stderr, done.returncode) == (not answered, int(not answered))
    assert len(models.calls()) == 1  # nor is its text read again
    assert old[2] not in read_all_that_is_kept(held)


@NEEDS_CLOSED_FILES
def test_without_a_key_a_finding_is_known_all_the_same(shop: Repo) -> None:
    git = shop.path / ".git"
    git.chmod(0o500)  # as in the sandbox of Codex
    try:
        first, second = (str(send(shop, f"gh pr comment 3 --body '{ADDRESS}'")) for _ in range(2))
    finally:
        git.chmod(0o700)
    assert "finding 1: " in first
    assert "finding 1: " in second
    assert "finding 1: " in str(send(shop, f"gh pr comment 3 --body '{ADDRESS}'"))  # and with a key again


# Whatever the settings in the same commit say


@pytest.mark.parametrize(
    "settings",
    [
        {"mode": "warn"},
        {"mode": "off", "sweep": {"at_commit": True}},
        {"mode": "warn", "sweep": {"at_commit": True}, "ignore": ["docs/**"]},
        {"mode": "off", "sweep": {"at_commit": True}, "ignore": ["docs/**"]},
    ],
)
def test_settings_that_come_with_it_let_nothing_through(held: Repo, settings: dict[str, object]) -> None:
    held.configure(**settings)
    done = held.try_commit()
    assert done.returncode == 1
    assert "finding 1: docs/club.md, line 3," in done.stderr
    assert "may be private" in str(send(held, f"gh issue create --title 'A wheel' --body '{ADDRESS}'"))
    assert "Fine in repo from now on: finding 1" in say(held, "fine finding 1")["agent"]
    assert not is_held(held)


@pytest.mark.parametrize("settings", [None, "{"])
def test_nor_do_settings_that_are_gone_or_damaged(held: Repo, settings: str | None) -> None:
    place = held.path / ".home-keeper/config.json"
    if settings is None:
        place.unlink()
    else:
        place.write_text(settings, encoding="utf-8")
    assert is_held(held)


def test_with_the_sweep_off_since_an_earlier_commit_nothing_waits_and_no_model_is_asked(
    held: Repo, models: StandIn
) -> None:
    before = len(models.calls())
    held.configure(mode="warn")
    held.git("commit", "-qm", "The sweep is off", ".home-keeper/config.json")
    assert not is_held(held)
    assert len(models.calls()) == before


# However old it is


def grow_old(repo: Repo) -> None:
    """
    Everything that is known is from more than thirty days ago, and then a model reads another file.
    """
    long_ago = time.time() - 31 * 24 * 60 * 60
    for file in (repo.path / ".home-keeper/work").glob("*/*.json"):
        os.utime(file, (long_ago, long_ago))
    repo.write("docs/hours.md", "Open on Tuesdays.\n")
    repo.git("add", "docs/hours.md")
    repo.git("commit", "-qm", "Hours", "docs/hours.md")


def list_known(repo: Repo) -> list[str]:
    return sorted(file.name for file in (repo.path / ".home-keeper/work/private").iterdir())


@pytest.mark.parametrize("path", ["docs/club.md", "docs/people.md", "kiln.py"])
def test_an_old_finding_waits_as_long_as_its_text_is_there(held: Repo, models: StandIn, path: str) -> None:
    models.behave()
    held.git("reset", "-q")
    (held.path / "docs/club.md").unlink()
    held.write(path, f"# The club\n\n{ADDRESS}\n")
    grow_old(held)
    assert len(models.calls()) == 2
    assert f"finding 1: {path}, line 3," in held.try_commit().stderr


def test_it_waits_too_when_its_text_is_only_in_another_worktree(held: Repo, models: StandIn) -> None:
    models.behave()
    beside = held.path.parent / "beside"
    held.git("worktree", "add", "-q", str(beside))
    held.git("reset", "-q")
    (held.path / "docs/club.md").rename(beside / "club.md")
    grow_old(held)
    held.path = beside
    assert "finding 1: club.md, line 3," in held.try_commit().stderr


def test_an_old_yes_counts_as_long_as_its_text_is_there(held: Repo, models: StandIn) -> None:
    models.behave()
    say(held, "fine finding 1")
    held.git("reset", "-q")
    grow_old(held)
    models.behave(find())
    assert not is_held(held)


def test_nothing_is_kept_of_an_old_finding_whose_text_is_gone(held: Repo, models: StandIn) -> None:
    models.behave()
    held.git("reset", "-q")
    held.write("docs/club.md", "# The club\n")
    (held.path / ".home-keeper/work/private/7.json").write_text("{", encoding="utf-8")
    grow_old(held)
    assert list_known(held) == []


# In a file that Git ignores


@pytest.fixture
def ignored(shop: Repo, models: StandIn) -> Repo:
    """
    An agent wrote a password in a file that Git ignores, and a model read it after the reply.
    """
    shop.configure(mode="warn", sweep={"after_reply": True})
    shop.write(".gitignore", ".env\n")
    shop.commit()
    models.behave(find(words="hunter2kiln", file=".env"))
    tell(shop, "UserPromptSubmit", prompt="Go on")
    shop.write(".env", f"{PASSWORD}\n")
    wrote = {"file_path": str(shop.path / ".env"), "content": f"{PASSWORD}\n"}
    answer = {"type": "create", "filePath": wrote["file_path"], "originalFile": None}
    tell(shop, "PostToolUse", tool_name="Write", tool_input=wrote, tool_response=answer)
    code, _, said = tell(shop, "Stop", "--wake", stop_hook_active=False)
    assert (code, said, len(models.calls())) == (0, "", 1)  # it belongs there, so nobody hears of it
    return shop


PASSWORD = "DB_PASSWORD=hunter2kiln"


@pytest.mark.parametrize("path", [".env", "kiln.py", ".env.example"])
def test_a_password_from_an_ignored_file_waits_when_a_commit_has_it(ignored: Repo, path: str) -> None:
    ignored.write(path, f"{PASSWORD}\n")
    ignored.git("add", "-f", path)
    assert f"finding 1: {path}, line 1," in ignored.try_commit().stderr
    say(ignored, "fine finding 1")
    assert not is_held(ignored)


def test_what_stays_in_the_ignored_file_holds_nothing(ignored: Repo) -> None:
    ignored.write(".env.example", "DB_PASSWORD=\n")
    ignored.write("kiln.py", 'FIRST = 1\nPASSWORD = os.environ["DB_PASSWORD"]\n')
    ignored.write("docs/club.md", "# The club\n\nPut `DB_PASSWORD` in `.env`.\n")
    assert not is_held(ignored)
    [known] = (json.loads(file.read_text("utf-8")) for file in (ignored.path / ".home-keeper/work/private").iterdir())
    assert (known["marks"], known["text"]) == ([], [])
