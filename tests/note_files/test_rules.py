from __future__ import annotations

import subprocess

import pytest
from conftest import Repo


def words(count: int) -> str:
    return "word " * count


def assert_passes(done: subprocess.CompletedProcess[str]) -> None:
    assert done.returncode == 0, done.stdout + done.stderr


def assert_refused(done: subprocess.CompletedProcess[str], *mentions: str) -> None:
    assert done.returncode == 1, done.stdout + done.stderr
    for text in mentions:
        assert text in done.stdout


# Size limits


def test_a_file_at_its_limit_passes(repo: Repo) -> None:
    repo.write("STATUS.md", words(10))
    assert_passes(repo.check_staged())


def test_one_word_over_is_refused(repo: Repo) -> None:
    repo.write("STATUS.md", words(11))
    assert_refused(repo.check_staged(), "STATUS.md", "11 words", "limit 10")


@pytest.mark.parametrize("text", [words(19), "other " * 20])
def test_a_file_already_over_may_shrink_or_stay_the_same_size(repo: Repo, text: str) -> None:
    repo.write("STATUS.md", words(20))
    repo.commit()
    repo.write("STATUS.md", text)
    assert_passes(repo.check_staged())


def test_a_file_already_over_may_not_grow(repo: Repo) -> None:
    repo.write("STATUS.md", words(20))
    repo.commit()
    repo.write("STATUS.md", words(21))
    assert_refused(repo.check_staged(), "STATUS.md")


def test_a_file_within_its_limit_cannot_go_over(repo: Repo) -> None:
    repo.write("STATUS.md", words(9))
    repo.commit()
    repo.write("STATUS.md", words(11))
    assert_refused(repo.check_staged(), "STATUS.md")


def test_the_commit_check_reads_what_is_staged_not_what_is_on_disk(repo: Repo) -> None:
    repo.write("STATUS.md", words(11))
    repo.git("add", "-A")
    repo.write("STATUS.md", words(1))
    assert_refused(repo.keeper("check", "--staged"), "STATUS.md")


# Root files


def test_a_new_root_file_off_the_list_is_refused(repo: Repo) -> None:
    repo.write("IDEAS.md", "x")
    assert_refused(repo.check_staged(), "IDEAS.md", "root")


def test_a_root_file_that_was_already_there_can_still_be_edited(repo: Repo) -> None:
    repo.write("IDEAS.md", "x")
    repo.commit()
    repo.write("IDEAS.md", "more words here")
    assert_passes(repo.check_staged())


def test_files_that_are_not_markdown_are_left_alone(repo: Repo) -> None:
    repo.write("notes.txt", words(5000))
    assert_passes(repo.check_staged())


# Linked notes


def test_a_new_note_nobody_links_is_refused(repo: Repo) -> None:
    repo.write("docs/plan.md", "x")
    assert_refused(repo.check_staged(), "docs/plan.md", "links to it")


@pytest.mark.parametrize(
    "text",
    [
        "[plan](docs/plan.md)",
        "[plan](./docs/plan.md#part-two)",
        "See `docs/plan.md`.",
        "Read docs/plan.md.",
        "@docs/plan.md",
        "Plans are in `docs/`.",
    ],
)
def test_ways_to_link_a_note(repo: Repo, text: str) -> None:
    repo.write("docs/plan.md", "x")
    repo.write("README.md", text)
    assert_passes(repo.check_staged())


@pytest.mark.parametrize("name", ["Q&A.md", "c++.md", "it's.md", "p,q.md", "my note.md"])
@pytest.mark.parametrize("link", ["[x](<docs/{}>)", "`docs/{}`"])
def test_a_name_with_unusual_letters_can_be_linked(repo: Repo, name: str, link: str) -> None:
    repo.write(f"docs/{name}", "x")
    repo.write("README.md", link.format(name))
    assert_passes(repo.check_staged())


@pytest.mark.parametrize("text", ["yes / no", "./", "a // b"])
def test_a_stray_slash_is_not_a_link_to_the_folder(repo: Repo, text: str) -> None:
    repo.write("README.md", "docs/index.md")
    repo.write("docs/index.md", text)
    repo.write("docs/plan.md", "x")
    assert_refused(repo.check_staged(), "docs/plan.md")


def test_a_link_is_read_from_the_folder_of_the_file_that_holds_it(repo: Repo) -> None:
    repo.write("README.md", "docs/index.md")
    repo.write("docs/index.md", "[plan](plan.md) [up](../notes/up.md)")
    repo.write("docs/plan.md", "x")
    repo.write("notes/up.md", "x")
    assert_passes(repo.check_staged())


def test_a_note_cannot_link_itself(repo: Repo) -> None:
    repo.write("docs/plan.md", "This is docs/plan.md")
    assert_refused(repo.check_staged(), "docs/plan.md")


def test_linking_one_note_does_not_cover_its_neighbours(repo: Repo) -> None:
    repo.write("README.md", "docs/plan.md")
    repo.write("docs/plan.md", "x")
    repo.write("docs/other.md", "x")
    done = repo.check_staged()
    assert_refused(done, "docs/other.md")
    assert "docs/plan.md" not in done.stdout


def test_naming_a_folder_does_not_cover_the_folders_inside_it(repo: Repo) -> None:
    repo.write("README.md", "docs/")
    repo.write("docs/deep/plan.md", "x")
    assert_refused(repo.check_staged(), "docs/deep/plan.md")


def test_removing_the_only_link_is_refused(repo: Repo) -> None:
    repo.write("README.md", "docs/plan.md")
    repo.write("docs/plan.md", "x")
    repo.commit()
    repo.write("README.md", "nothing")
    assert_refused(repo.check_staged(), "docs/plan.md")


@pytest.mark.parametrize("text", ["~/docs/plan.md", "`~/docs/plan.md`", "<project>/docs/plan.md"])
def test_a_path_that_starts_somewhere_else_is_no_link(repo: Repo, text: str) -> None:
    repo.write("AGENTS.md", text)
    repo.write("docs/plan.md", "x")
    assert_refused(repo.check_staged(), "docs/plan.md", "links to it")


def test_a_note_that_was_already_unlinked_can_still_be_edited(repo: Repo) -> None:
    repo.write("docs/plan.md", "x")
    repo.commit()
    repo.write("docs/plan.md", "more")
    assert_passes(repo.check_staged())


@pytest.mark.parametrize("path", ["vendor/deep/thing.md", "app/AGENTS.md", "app/CLAUDE.md"])
def test_ignored_folders_and_nested_agent_files_need_no_link(repo: Repo, path: str) -> None:
    repo.write(path, "x")
    assert_passes(repo.check_staged())


def test_names_with_accents_and_spaces(repo: Repo) -> None:
    repo.write("docs/café plan.md", "x")
    assert_refused(repo.check_staged(), "docs/café plan.md")
    repo.write("README.md", "[p](docs/café%20plan.md)")
    assert_passes(repo.check_staged())
