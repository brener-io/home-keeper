"""
Text that an agent is about to send to a Git server.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from conftest import Repo


def ask(repo: Repo, command: str, folder: Path | None = None) -> dict[str, Any]:
    """
    What the hook answers when an agent is about to run this command. Empty when it has nothing to say.
    """
    event = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Bash",
        "cwd": str(folder or repo.path),
        "tool_input": {"command": command},
    }
    done = repo.keeper("hook", stdin=json.dumps(event))
    assert (done.returncode, done.stderr) == (0, "")
    assert "heron" not in done.stdout.lower()
    return json.loads(done.stdout) if done.stdout else {}


def why_not(answer: dict[str, Any]) -> str:
    """
    What the agent reads when the command isn't run.
    """
    assert answer, "it was let through without a word"
    output = answer["hookSpecificOutput"]
    assert output["hookEventName"] == "PreToolUse"
    assert output["permissionDecision"] == "deny"
    return output["permissionDecisionReason"]


def test_a_new_issue_with_a_name_in_it_is_not_sent(repo: Repo, names: Path) -> None:
    reason = why_not(ask(repo, "gh issue create --title 'A plan' --body 'First\nAsk Blue Heron'"))
    assert "the name on line 2 of the list: --body line 2" in reason
    assert "home_keeper.py fine 2" in reason
    assert "Agents: don't open the list" in reason


@pytest.mark.parametrize(
    ("command", "place"),
    [
        ("gh issue create -t 'Ask Blue Heron' -b 'x'", "-t line 1"),
        ("gh issue edit 3 --title='Ask Blue Heron'", "--title line 1"),
        ("gh -R me/shed issue comment 3 -b'Ask Blue Heron'", "-b line 1"),
        ("gh issue close 3 --comment 'Ask Blue Heron'", "--comment line 1"),
        ("gh pr create --draft --title 'Blue Heron' --body x", "--title line 1"),
        ("gh pr edit 3 --add-label blue-heron", "--add-label line 1"),
        ("gh pr comment 3 --body 'Ask Blue Heron'", "--body line 1"),
        ("gh pr review 3 -c -b 'Ask Blue Heron'", "-b line 1"),
        ("gh pr merge 3 --squash --subject 'Ask Blue Heron'", "--subject line 1"),
        ("gh api repos/me/shed/issues -f title='Ask Blue Heron'", "-f title line 1"),
        ("gh api -X PATCH repos/me/shed/issues/3 --raw-field 'body=- one\n- Blue Heron'", "--raw-field body line 2"),
        ("gh api graphql -f query='mutation { add(body: \"one\\nana\") { id } }'", "-f query line 1"),
        ("glab issue create -t x -d 'Ask Blue Heron'", "-d line 1"),
        ("glab issue update 3 --description 'Ask Blue Heron'", "--description line 1"),
        ("glab issue note 3 -m 'Ask Blue Heron'", "-m line 1"),
        ("glab mr create --title 'Ask Blue Heron' --description x --yes", "--title line 1"),
        ("glab mr update 3 --title 'Ask Blue Heron'", "--title line 1"),
        ("glab mr note create 3 -m 'Ask Blue Heron'", "-m line 1"),
        ("glab api projects/1/issues/3/notes -F body='Ask Blue Heron'", "-F body line 1"),
        ("tea pr edit 3 --title 'Ask Blue Heron'", "--title line 1"),
    ],
)
def test_every_kind_of_text_is_checked(repo: Repo, names: Path, command: str, place: str) -> None:
    assert f"of the list: {place}" in why_not(ask(repo, command))


@pytest.mark.parametrize(
    ("command", "place"),
    [
        ("gh issue create -t x -F notes/plan.md", "notes/plan.md line 2"),
        ("gh pr edit 3 --body-file=notes/plan.md", "notes/plan.md line 2"),
        ("cd notes && gh pr comment 3 -F plan.md", "plan.md line 2"),
        ("gh issue comment 3 -F - < notes/plan.md", "notes/plan.md line 2"),
        ("cat notes/plan.md | gh issue comment 3 --body-file -", "notes/plan.md line 2"),
        ('gh issue comment 3 --body "$(cat notes/plan.md)"', "notes/plan.md line 2"),
        ('text=$(cat notes/plan.md)\ngh issue comment 3 --body "$text"', "notes/plan.md line 2"),
        ("gh api repos/me/shed/issues/3/comments -F body=@notes/plan.md", "notes/plan.md line 2"),
        ("gh api repos/me/shed/issues/3/comments --input notes/plan.md", "notes/plan.md line 2"),
        ("glab issue create -t x --description-file notes/plan.md", "notes/plan.md line 2"),
        ("glab mr note create 3 < notes/plan.md", "notes/plan.md line 2"),
        ("gh pr create -d -F notes/plan.md -t x", "notes/plan.md line 2"),
    ],
)
def test_text_from_a_file_is_checked(repo: Repo, names: Path, command: str, place: str) -> None:
    repo.write("notes/plan.md", "# Plan\nAsk Blue Heron\n")
    assert f"of the list: {place}" in why_not(ask(repo, command))


@pytest.mark.parametrize(
    ("command", "place"),
    [
        (
            'gh issue create --title x --body "$(cat <<\'EOF\'\nIt\'s "new" (`x`).\nAsk Blue Heron\nEOF\n)"',
            "--body line 2",
        ),
        (
            "gh issue create --title x --body-file - <<'EOF'\nDon't\nAsk Blue Heron\nEOF\necho done",
            "--body-file line 2",
        ),
        ("cat <<-EOF | glab mr note create 3\n\tAsk Blue Heron\n\tEOF", "its standard input line 1"),
        ("cat > plan.md <<'EOF'\nAsk Blue Heron\nEOF\ngh issue create -t x -F plan.md", "-F line 1"),
        ("echo one > plan.md; echo 'Blue Heron' >> plan.md; gh issue create -t x -F plan.md", "-F line 2"),
        ("echo 'Ask Blue Heron' | tee plan.md; gh issue create -t x -F ./plan.md", "-F line 1"),
        ("echo 'Ask Blue Heron' | gh issue comment 3 -F -", "-F line 1"),
        ("printf 'one\\nana\\n' | gh issue comment 3 -F -", "-F line 2"),
        ("gh issue comment 3 -F - <<< 'Ask Blue Heron'", "-F line 1"),
        ("read -r -d '' text <<'EOF'\nAsk Blue Heron\nEOF\ngh issue comment 3 -b \"$text\"", "-b line 1"),
        ('who="Blue Heron"\ngh issue comment 3 -b "Ask ${who}, now"', "-b line 1"),
        ('gh issue comment 3 -b "Ask Blue \\\nHeron"', "-b line 1"),
        ("gh issue comment 3 -b $'one\\nAsk Blue Heron'", "-b line 2"),
        ('url=$(gh issue comment 3 -b "Ask Blue Heron") && echo "$url"', "-b line 1"),
        ("if true; then # it's fine\n  gh issue comment 3 -b 'Blue Heron' 2>&1 | tail -1; fi", "-b line 1"),
        ("(cd /tmp; GH_TOKEN=x gh issue comment 3 -b 'Blue Heron')", "-b line 1"),
        ("jq -n --arg b 'Blue Heron' '{body: $b}' | gh api repos/a/b/issues --input -", "--input line 1"),
        ("echo '-fix Blue Heron' | gh issue comment 3 -F -", "-F line 1"),
        ("bash -lc \"gh issue comment 3 -b 'Blue Heron'\"", "-b line 1"),
        (
            'a=$(mktemp); b=$(mktemp)\necho "Blue Heron" > "$a"; echo two > "$b"\ngh issue comment 3 -F "$a"',
            "-F line 1",
        ),
    ],
)
def test_text_that_the_command_writes_itself_is_checked(repo: Repo, names: Path, command: str, place: str) -> None:
    assert place in why_not(ask(repo, command))


@pytest.mark.parametrize(
    "command",
    [
        "gh issue create -t 'A plan' -b 'Nothing \"special\" costs $5, says `x`'",
        "gh issue list --search 'Blue Heron'",
        "gh api -X GET search/issues -f q='Blue Heron'",
        "gh api repos/me/blue-heron/issues",
        "echo 'Blue Heron'",
        "git commit -m 'issue create: Blue Heron'",
        "cd /tmp/blue-heron && gh issue comment 3 -b x",
        "gh issue comment 3 -R me/blue-heron -b x",
        "gh issue comment https://git.example/me/blue-heron/issues/3 -b x",
        "gh pr review 3 --approve",
        "gh pr edit 3 --add-label bug",
        'for n in 1 2; do gh issue comment "$n" -b x; done',
        "/opt/blue-heron/gh issue comment 3 -b x",
        "grep -rn issue new notes",
    ],
)
def test_there_is_nothing_to_say_when_no_name_is_sent(repo: Repo, names: Path, command: str) -> None:
    assert ask(repo, command) == {}


def test_a_file_whose_path_holds_a_name_may_be_sent(repo: Repo, names: Path) -> None:
    repo.write("blue-heron/plan.md", "# Plan\n")
    assert ask(repo, f"gh issue create -t x -F {repo.path}/blue-heron/plan.md") == {}


@pytest.mark.parametrize(
    ("command", "what"),
    [
        ("gh issue create -t x -F missing.md", "missing.md"),
        ("gh issue create -t x -F photo.png", "photo.png"),
        ("gh issue create -t x --body-file blue-heron.md", "***.md"),
        ('gh issue comment 3 -b "$NOTE_FROM_BEFORE"', "$NOTE_FROM_BEFORE"),
        ('gh issue comment 3 -b "$(python3 write.py)"', "what python3 writes"),
        ("python3 write.py | gh issue comment 3 -F -", "what python3 writes"),
        ("(echo one; echo two) | gh issue comment 3 -F -", "what another command writes"),
        ("python3 write.py > plan.md; gh issue comment 3 -F plan.md", "what python3 writes"),
        ("sed -i s/one/two/ here.md && gh issue comment 3 -F here.md", "here.md"),
        ("gh issue create --web", "an editor or a web page"),
        ("gh issue comment 3 --editor", "an editor or a web page"),
        ("gh issue comment 3", "an editor or a web page"),
        ("glab mr note create 3", "an editor or a web page"),
        ("glab issue update 3 -d -", "an editor or a web page"),
        ("gh pr create --fill", "the commits"),
        ("glab mr update 3 --fill-title", "the commits"),
        ("git log -1 --format=%B | xargs gh issue comment 3 -b", "what git writes"),
    ],
)
def test_the_person_is_told_when_text_could_not_be_read(repo: Repo, names: Path, command: str, what: str) -> None:
    repo.write("here.md", "one\n")
    (repo.path / "photo.png").write_bytes(b"\x89PNG\xff\xfe")
    answer = ask(repo, command)
    assert "permissionDecision" not in answer["hookSpecificOutput"]
    for told in (answer["systemMessage"], answer["hookSpecificOutput"]["additionalContext"]):
        assert "wasn't checked for private names" in told
        assert what in told


def test_both_are_said_when_a_name_was_found_and_the_rest_could_not_be_read(repo: Repo, names: Path) -> None:
    reason = why_not(ask(repo, "gh issue create -t 'Blue Heron' -F missing.md"))
    assert "-t line 1" in reason
    assert "missing.md" in reason


def test_a_name_that_is_fine_in_this_project_may_be_sent(repo: Repo, names: Path) -> None:
    command = "gh issue comment 3 -b 'Ask Blue Heron'"
    why_not(ask(repo, command))
    assert repo.keeper("fine", "2").returncode == 0
    assert ask(repo, command) == {}


@pytest.mark.parametrize("settings", [{"rules": {"names": False}}, {"mode": "off", "rules": {"names": True}}])
def test_the_switch_of_the_commit_check_turns_it_off(repo: Repo, names: Path, settings: dict[str, Any]) -> None:
    repo.configure(**settings)
    assert ask(repo, "gh issue comment 3 -b 'Ask Blue Heron'") == {}


def test_work_goes_on_and_the_person_is_told_when_the_list_is_missing(repo: Repo, names: Path) -> None:
    names.unlink()
    answer = ask(repo, "gh issue comment 3 -b 'Ask Blue Heron'")
    assert "permissionDecision" not in answer["hookSpecificOutput"]
    assert "the list isn't in its place" in answer["systemMessage"]
    assert ask(repo, "ls") == {}


def test_broken_settings_stop_no_command(repo: Repo, names: Path) -> None:
    repo.write(".home-keeper/config.json", "{")
    assert "config.json" in ask(repo, "gh issue comment 3 -b x")["systemMessage"]
    assert ask(repo, "ls") == {}


def test_the_project_that_the_agent_works_in_counts_when_the_command_runs_elsewhere(repo: Repo, names: Path) -> None:
    command = "gh issue comment 3 -b 'Ask Blue Heron'"
    elsewhere = repo.path.parent
    assert ask(repo, command, elsewhere) == {}
    repo.env["CLAUDE_PROJECT_DIR"] = str(repo.path)
    why_not(ask(repo, command, elsewhere))


def test_a_repo_without_home_keeper_hears_nothing(bare_repo: Repo) -> None:
    assert ask(bare_repo, "gh issue comment 3 -b 'Ask Blue Heron'") == {}


@pytest.mark.parametrize(
    "command", ["", "gh issue comment 3 -b 'open", "$(", "<<", "cat <<EOF", "a `b", ")", '"${', "`"]
)
def test_a_command_that_makes_no_sense_breaks_nothing(repo: Repo, names: Path, command: str) -> None:
    ask(repo, f"{command}")
    ask(repo, f"gh issue comment 3 -b x {command}")
