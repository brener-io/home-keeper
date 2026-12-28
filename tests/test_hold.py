"""
A private finding without an answer waits: whatever file its text is in, after a small change, whatever the settings in
the same commit say, and however old it is.
"""

from __future__ import annotations

import pytest
from conftest import Repo
from stand_in import StandIn
from test_private import ADDRESS, commit_docs, is_held, shop  # noqa: F401
from test_yes import say


@pytest.fixture
def held(shop: Repo, models: StandIn) -> Repo:  # noqa: F811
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
