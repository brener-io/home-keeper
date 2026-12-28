"""
Text that an agent is about to send to a Git server.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import pytest
from conftest import Repo
from programs import NEEDS_LINKS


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
    assert 'type "fine 2" as their whole message' in reason
    assert "you are told when it worked" in reason
    assert "in a new terminal window that no agent started" in reason
    assert "home_keeper.py fine 2" in reason
    assert "Agents: keep the list closed" in reason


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
        ("tea comment 3 'Ask Blue Heron'", "the command line 1"),
        ("glab incident note 3 -m 'Ask Blue Heron'", "-m line 1"),
        ("glab incident create -t 'Ask Blue Heron' -d x", "-t line 1"),
        ("glab epic note 3 -m 'Ask Blue Heron'", "-m line 1"),
        ("gh discussion create --title x --body 'Ask Blue Heron'", "--body line 1"),
    ],
)
def test_every_kind_of_text_is_checked(repo: Repo, names: Path, command: str, place: str) -> None:
    assert f"of the list: {place}" in why_not(ask(repo, command))


@pytest.mark.parametrize(
    ("command", "place"),
    [
        ("gh issue create -t x -F notes/plan.md", "notes/plan.md line 2"),
        ("gh pr edit 3 --body-file=notes/plan.md", "notes/plan.md line 2"),
        ("cd notes && gh pr comment 3 -F plan.md", "notes/plan.md line 2"),
        ("gh issue comment 3 -F - < notes/plan.md", "notes/plan.md line 2"),
        ("cat notes/plan.md | gh issue comment 3 --body-file -", "notes/plan.md line 2"),
        ('gh issue comment 3 --body "$(cat notes/plan.md)"', "notes/plan.md line 2"),
        ('gh issue comment 3 --body "$(< notes/plan.md)"', "notes/plan.md line 2"),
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
        ("jq -n --arg b 'Blue Heron' '{body: $b}' | gh api repos/a/b/issues --input -", "the jq command line 1"),
        ("echo '-fix Blue Heron' | gh issue comment 3 -F -", "-F line 1"),
        ("{ echo 'Ask Blue Heron'; echo two; } | gh issue comment 3 -F -", "-F line 1"),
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
    ("command", "place"),
    [
        ("gh issue comment 3 --body-file \\\n  notes/plan.md", "notes/plan.md line 2"),
        ("gh api repos/a/b/issues --input \\\nnotes/plan.md", "notes/plan.md line 2"),
        ("gh api repos/a/b/issues -f \\\n  body='Blue Heron'", "-f body line 1"),
        ("gh issue \\\n  comment 3 --body 'Blue Heron'", "--body line 1"),
        ("gh issue comment 3 -b \\\n \\\n 'Blue Heron'", "-b line 1"),
        ("gh is\\\nsue comment 3 -b 'Blue Heron'", "-b line 1"),
        ("gh issue comment 3 -F - < \\\n notes/plan.md", "notes/plan.md line 2"),
        ("cd notes \ngh issue comment 3 -F plan.md", "notes/plan.md line 2"),
        ('x="$(\\\ncat notes/plan.md)"; gh issue comment 3 -b "$x"', "notes/plan.md line 2"),
    ],
)
def test_a_command_may_go_on_over_several_lines(repo: Repo, names: Path, command: str, place: str) -> None:
    repo.write("notes/plan.md", "# Plan\nAsk Blue Heron\n")
    assert place in why_not(ask(repo, command))


@pytest.mark.parametrize(
    ("command", "place"),
    [
        ("timeout 30 gh api repos/a/b/issues -f title='Blue Heron'", "-f title line 1"),
        ("env GH_TOKEN=x gh api repos/a/b/issues -f title='Blue Heron'", "-f title line 1"),
        ("timeout -k 5 30 nice -n 5 gh api repos/a/b/issues -f title='Blue Heron'", "-f title line 1"),
        ("sudo -u me gh --verbose api repos/a/b/issues -f title='Blue Heron'", "-f title line 1"),
        ("docker run --rm image gh api repos/a/b/issues -f title='Blue Heron'", "-f title line 1"),
        ("timeout 30 gh --verbose issue comment 3 -b 'Blue Heron'", "-b line 1"),
        ("echo 'Blue Heron' | xargs -I{} gh issue comment 3 -b {}", "-b line 1"),
        ("echo 'Blue Heron' | xargs -0 gh issue comment 3 -b", "-b line 1"),
        ("echo 'Blue Heron' | timeout 9 xargs -I{} gh api repos/a/b/issues -f title={}", "-f title line 1"),
    ],
)
def test_a_program_that_starts_another_hides_nothing(repo: Repo, names: Path, command: str, place: str) -> None:
    assert f"of the list: {place}" in why_not(ask(repo, command))


@pytest.mark.parametrize(
    ("command", "place"),
    [
        ("bash -euo pipefail -c \"gh issue comment 3 -b 'Blue Heron'\"", "-b line 1"),
        ("bash -ec \"gh issue comment 3 -b 'Blue Heron'\"", "-b line 1"),
        ("bash -ceuo pipefail \"gh issue comment 3 -b 'Blue Heron'\"", "-b line 1"),
        ("bash -c -e \"gh issue comment 3 -b 'Blue Heron'\"", "-b line 1"),
        ("bash -O extglob --norc -c \"gh issue comment 3 -b 'Blue Heron'\"", "-b line 1"),
        ("dash -c \"gh issue comment 3 -b 'Blue Heron'\"", "-b line 1"),
        ("timeout 30 bash -c \"gh issue comment 3 -b 'Blue Heron'\"", "-b line 1"),
        ("env A=1 /bin/sh -c \"gh issue comment 3 -b 'Blue Heron'\"", "-b line 1"),
        ("docker exec -it box sh -c \"gh issue comment 3 -b 'Blue Heron'\"", "-b line 1"),
        ("bash -c \"gh issue comment 3 -b '$(cat notes/plan.md)'\"", "notes/plan.md line 2"),
        ("bash -c 'gh issue comment 3 -b \"$1\"' _ 'Blue Heron'", "-b line 1"),
        ("bash -c 'gh issue comment 3 -b \"${1}\"' _ 'Blue Heron'", "-b line 1"),
        ("bash -c 'gh issue comment 3 \"$@\"' _ -b 'Blue Heron'", "-b line 1"),
        ("eval \"gh issue comment 3 -b 'Blue Heron'\"", "-b line 1"),
        ("bash <<'EOF'\ngh issue comment 3 -b 'Blue Heron'\nEOF", "-b line 1"),
        ("bash -s -- one <<'EOF'\ngh issue comment 3 -b 'Blue Heron'\nEOF", "-b line 1"),
        ("echo \"gh issue comment 3 -b 'Blue Heron'\" | sh", "-b line 1"),
        ("bash - <<'EOF'\ngh issue comment 3 -b 'Blue Heron'\nEOF", "-b line 1"),
        ("source /dev/stdin <<'EOF'\ngh issue comment 3 -b 'Blue Heron'\nEOF", "-b line 1"),
        ("echo 'Blue Heron' | xargs -I{} sh -c 'gh issue comment 3 -b \"{}\"'", "-b line 1"),
        ("echo 'Blue Heron' | xargs -I{} sh -c 'gh issue comment 3 -b \"$1\"' _ {}", "-b line 1"),
        ("ssh box \"gh issue comment 3 -b 'Blue Heron'\"", "-b line 1"),
        ("ssh box <<'EOF'\ngh issue comment 3 -b 'Blue Heron'\nEOF", "-b line 1"),
        ("su me -c \"gh issue comment 3 -b 'Blue Heron'\"", "-b line 1"),
        ("cat > new.sh <<'EOF'\ngh issue comment 3 -b 'Blue Heron'\nEOF\nbash new.sh", "-b line 1"),
        ("cat > new.sh <<'EOF'\ngh issue comment 3 -b 'Blue Heron'\nEOF\nchmod +x new.sh && ./new.sh", "-b line 1"),
    ],
)
def test_a_shell_inside_the_command_is_followed(repo: Repo, names: Path, command: str, place: str) -> None:
    repo.write("notes/plan.md", "# Plan\nAsk Blue Heron\n")
    assert place in why_not(ask(repo, command))


@pytest.mark.parametrize(
    "command",
    [
        "gh issue create -t 'A plan'-b 'Nothing \"special\" costs $5, says `x`'",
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
        "gh pr list --search api --label blue-heron",
        "gh issue view 3 --comments --template 'Blue Heron'",
        "timeout 30 gh api -X GET search/issues -f q='Blue Heron'",
        "docker compose -f blue-heron.yml up api",
        "gh pr list | xargs -n1 gh pr merge",
        "gh pr list | xargs -I{} gh pr merge {}",
        "gh pr list | xargs -I {} gh api repos/me/shed/issues/{}",
        "bash -c 'echo Blue Heron' && gh issue comment 3 -b x",
        "bash -euo pipefail -c 'grep -rn issue blue-heron.md'",
    ],
)
def test_there_is_nothing_to_say_when_no_name_is_sent(repo: Repo, names: Path, command: str) -> None:
    assert ask(repo, command) == {}


def test_a_file_that_was_only_read_is_not_said_to_have_changed(repo: Repo, names: Path) -> None:
    repo.write("clean.md", "# Clean\n")
    assert ask(repo, "head -3 clean.md; cat clean.md; gh issue comment 3 -F clean.md") == {}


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
        ("bash -c \"gh issue comment 3 -b '$(python3 write.py)'\"", "what python3 writes"),
        ("post() { gh issue comment 3 -b \"$1\"; }; post 'one'", "$1"),
        ("edit() { gh issue edit 3 \"$@\"; }; edit -b 'one'", "$@"),
        ("args=(-b 'one'); gh issue edit 3 \"${args[@]}\"", "$args"),
        ('gh issue comment 3 -b "${!which}"', "${!which}"),
        ("bash -c 'shift; gh issue comment 3 -b \"$1\"' _ one 'Blue Heron'", "$1"),
        ('while read -r line; do gh issue comment 3 -b "$line"; done < here.md', "$line"),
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


@pytest.mark.parametrize(
    "command",
    [
        "sed 's/for .*, who/for a client, who/' notes/plan.md | gh issue comment 3 -F -",
        "sed 's/x/y/' notes/plan.md > clean.md && gh issue comment 3 -F clean.md",
        "tool --from=notes/plan.md | gh issue comment 3 -F -",
        "head -5 notes/plan.md | gh issue comment 3 -F -",
        "python3 -c 'print(open(\"notes/plan.md\").read())' | gh issue comment 3 -F -",
        "python3 - <<'EOF' | gh issue comment 3 -F -\nprint(open('notes/plan.md').read())\nEOF",
        "git diff --no-index /dev/null notes/plan.md | gh issue comment 3 -F -",
        "cp notes/plan.md copy.md && gh issue comment 3 -F copy.md",
        "cp notes/plan.md old.md && gh issue comment 3 -F old.md",
        "mkdir -p out && cp notes/plan.md out/ && gh issue comment 3 -F out/plan.md",
        "mv notes/plan.md . && gh issue comment 3 -F plan.md",
        "cp notes/plan.md copy.md; sed -i '' 's/one/two/' copy.md; gh issue comment 3 -F copy.md",
        "cat notes/plan.md > copy.md; sed -i '' 's/one/two/' copy.md; gh issue comment 3 -F copy.md",
        "pandoc notes/plan.md -o copy.md && gh issue comment 3 -F copy.md",
        "pandoc notes/plan.md --output=old.md && gh issue comment 3 -F old.md",
        "git mv -f notes/plan.md old.md && gh issue comment 3 -F old.md",
        "dd if=notes/plan.md of=old.md && gh issue comment 3 -F old.md",
        'python3 -c \'open("old.md", "w").write(open("notes/plan.md").read())\'; gh issue comment 3 -F old.md',
        "cp notes/plan.md --target-directory=out && gh issue comment 3 -F out/plan.md",
        "cp notes/*.md out/ && gh issue comment 3 -F out/plan.md",
        "cp -R notes/. out/ && gh issue comment 3 -F out/plan.md",
        "cp -r notes other && gh issue comment 3 -F other/plan.md",
        "cat notes/*.md | gh issue comment 3 -F -",
        "ls notes/*.md | xargs -I{} gh issue create -t x -F {}",
        'for file in notes/*.md; do gh issue create -t x -F "$file"; done',
        'while read -r line; do gh issue comment 3 -b "$line"; done < notes/plan.md',
        "{ echo Intro; cat notes/plan.md; } | gh issue comment 3 -F -",
        "git show HEAD:notes/plan.md | gh issue comment 3 -F -",
        "rg -thtml for notes/plan.md | gh issue comment 3 -F -",
        "rg -rl for notes/plan.md | gh issue comment 3 -F -",
        "echo Clean > new.md; tool new.md notes/plan.md; gh issue comment 3 -F new.md",
        'tea comment 3 "Note: $(sed s/x/y/ notes/plan.md)"',
        # what a program does with a file isn't followed, so these wait although the text is clean
        "diff notes/plan.md old.md; gh issue comment 3 -F old.md",
        "cat notes/plan.md; gh issue comment 3 -F old.md",
        'gh issue comment 3 -b "$(git log -1 --format=%h -- notes/plan.md)"',
    ],
)
def test_a_command_that_also_names_a_file_with_a_name_in_it_waits(repo: Repo, names: Path, command: str) -> None:
    repo.write("notes/plan.md", "# Plan\nfor Blue Heron, who\n")
    repo.write("old.md", "# Old\n")
    repo.write("out/plan.md", "# Old\n")
    reason = why_not(ask(repo, command))
    assert "notes/plan.md line 2" in reason
    assert "can't be known before it runs" in reason


@pytest.mark.parametrize(
    "command",
    [
        "wc -w notes/plan.md | gh issue comment 3 -F -",
        'gh issue comment 3 -b "$(sed 1d notes/plan.md | wc -l) lines"',
        "gh issue comment 3 -b \"$(grep -c 'Blue Heron' notes/plan.md) times\"",
        "gh issue comment 3 -b \"$(grep -il 'Blue Heron' notes/plan.md)\"",
        'gh issue comment 3 -b "$(cat notes/plan.md | grep -c Heron)"',
        'gh issue comment 3 -b "$(basename notes/plan.md) $(stat -f %z notes/plan.md) $(shasum notes/plan.md)"',
        "gh issue comment \"$(jq -r .issue notes/plan.md)\" -b 'Clean'",
        "N=$(sed -n 1p notes/plan.md); gh issue comment $N -b 'Clean'",
        "gh api repos/a/b/issues/$(sed -n 1p notes/plan.md)/comments -f body='Clean'",
        "sed 's/x/y/' notes/plan.md > other.md; gh issue comment 3 -b 'Clean'",
        "sed 's/x/y/' clean.md | gh issue comment 3 -F -",
        "git add notes/plan.md && git commit -qm 'Plan' && git push && gh pr create -t x -F clean.md",
        "grep -rL Heron notes; wc -w notes/*.md; ls -l notes; gh issue comment 3 -F clean.md",
        "ruff check . && gh issue comment 3 -F clean.md",
        "mkdir -p blue-heron && rm notes/plan.md && gh issue comment 3 -F clean.md",
        "jq . clean.json | gh api repos/a/b/issues --input -",
    ],
)
def test_ordinary_work_with_a_file_that_has_a_name_in_it_stops_nothing(repo: Repo, names: Path, command: str) -> None:
    repo.write("notes/plan.md", "# Plan\nfor Blue Heron, who\n")
    repo.write("clean.md", "# Clean\n")
    repo.write("clean.json", '{"title": "Clean"}\n')
    assert "permissionDecision" not in json.dumps(ask(repo, command))


def test_a_file_too_long_to_be_sent_is_not_read_but_the_person_is_told(repo: Repo, names: Path) -> None:
    repo.write("long.txt", "Blue Heron\n" * 100_000)
    answer = ask(repo, "sed -n 1p long.txt | gh issue comment 3 -F -")
    assert "permissionDecision" not in answer["hookSpecificOutput"]
    assert "wasn't checked for private names" in answer["systemMessage"]


CLEAN = "sed 's/Blue Heron/the client/g' notes/plan.md"
TWO_STEPS = "save the clean text in a file with one command, and send that file with the next"


@pytest.mark.parametrize(
    ("command", "place"),
    [
        (f"{CLEAN} | gh issue create -t Shelf --body-file -", "the sed command line 1"),
        (f"{CLEAN} > clean.md && gh issue create -t Shelf --body-file clean.md", "the sed command line 1"),
        (f'gh issue create -t Shelf --body "$({CLEAN})"', "the sed command line 1"),
        (f'gh api repos/a/b/issues -f body="$({CLEAN})"', "the sed command line 1"),
        (f'tea comment 3 "$({CLEAN})"', "the sed command line 1"),
        ("cat notes/plan.md | sed 's/x/y/' | gh issue comment 3 -F -", "notes/plan.md line 2"),
        ("echo 'Blue Heron' | sed 's/x/y/' | gh issue comment 3 -F -", "the text that goes into sed line 1"),
        ("sed -i '' 's/x/y/' notes/plan.md && gh issue create -t Shelf -F notes/plan.md", "notes/plan.md line 2"),
        ("python3 - <<'EOF' | gh issue comment 3 -F -\nx = 1\nprint('Blue Heron')\nEOF", "goes into python3 line 2"),
        ("sed -i '' 's/client/Blue Heron/' old.md && gh issue comment 3 -F old.md", "the sed command line 1"),
    ],
)
def test_a_command_that_may_take_the_name_out_waits_and_says_what_works(
    repo: Repo, names: Path, command: str, place: str
) -> None:
    repo.write("notes/plan.md", "# Plan\nAsk Blue Heron\n")
    reason = why_not(ask(repo, command))
    assert place in reason
    assert "--body" not in reason
    assert TWO_STEPS in reason


@pytest.mark.parametrize(
    "command",
    [
        "sed 's/^ *//' clean.md",
        "python3 -c 'print(3 * 4)'",
        "expr 3 '*' 4",
        "expr 3 \\* 4",
        "awk '{s += $1 * 2} END {print s}' clean.md",
        "node -e '/* add */ f()'",
        "crontab -l | grep '0 * * * *'",
        "find src -name '*.md'",
        "find . -path './*'",
        "tool --home ~",
        "tool --home ~/",
    ],
)
def test_a_star_that_is_no_path_and_a_whole_home_folder_name_no_file(repo: Repo, names: Path, command: str) -> None:
    repo.set_home(repo.path.parent / "home")
    for path in ("PLAN.md", "../home/plan.md"):
        repo.write(path, "Ask Blue Heron\n")
    repo.write("clean.md", "Clean\n")
    assert "permissionDecision" not in json.dumps(ask(repo, f"{command}; gh issue comment 3 -F clean.md"))


@pytest.mark.parametrize(
    "command",
    [
        "tool *",
        "tool *.md",
        "tool PL*N.md",
        "tool PLA?.md",
        "tool [P]LAN.md",
        "for file in *.md; do tool $file; done",
        "bash -c 'tool *.md'",
        "tool 'notes/*.md'",
        "tool notes/p?an.md",
        "python3 -c 'import glob; print(glob.glob(\"notes/*.md\"))'",
        "tool ~/plan.md",
    ],
)
def test_a_star_outside_quotes_or_after_a_folder_stands_for_files(repo: Repo, names: Path, command: str) -> None:
    repo.set_home(repo.path.parent / "home")
    for path in ("PLAN.md", "notes/plan.md", "../home/plan.md"):
        repo.write(path, "Ask Blue Heron\n")
    repo.write("clean.md", "Clean\n")
    assert "line 1" in why_not(ask(repo, f"{command}; gh issue comment 3 -F clean.md"))


@pytest.mark.parametrize(
    "command",
    [
        'X=$(cat notes/plan.md); gh issue comment 3 -b "${X:0:500}"',
        'X=$(cat notes/plan.md); gh issue comment 3 -b "${X//foo/bar}"',
        'X=$(sed 1d notes/plan.md); gh issue comment 3 -b "${X:-none}"',
        "X='for Blue Heron'; gh issue comment 3 -b \"${X:0:500}\"",
        'mapfile -t L < notes/plan.md; gh issue comment 3 -b "${L[*]}"',
        "post() { gh issue comment 3 -b \"$1\"; }; post 'Blue Heron'",
        "edit() { gh issue edit 3 \"$@\"; }; edit -b 'Blue Heron'",
        "args=(-b 'Blue Heron'); gh issue edit 3 \"${args[@]}\"",
        'sed 1d notes/plan.md | gh issue comment 3 -b "$NOTE_FROM_BEFORE"',
    ],
)
def test_what_is_in_a_variable_counts_although_it_is_changed_or_unknown(repo: Repo, names: Path, command: str) -> None:
    repo.write("notes/plan.md", "# Plan\nAsk Blue Heron\n")
    why_not(ask(repo, command))


COPY = "open('old.md', 'w').write(open('notes/plan.md').read())"


@pytest.mark.parametrize(
    "command",
    [
        f"cat > w.py <<'EOF'\n{COPY}\nEOF\npython3 w.py && gh issue comment 3 -F old.md",
        f"cat > w.py <<'EOF'\n{COPY}\nEOF\nchmod +x w.py; ./w.py; gh issue comment 3 -F old.md",
        f"cat > w.py <<'EOF'\n{COPY}\nEOF\nuv run w.py && gh issue comment 3 -F old.md",
        f"cat > w.py <<'EOF'\n{COPY}\nEOF\necho 'run w.py' > x.txt; tool x.txt; gh issue comment 3 -F old.md",
        f"uv run python - <<'EOF'\n{COPY}\nEOF\ngh issue comment 3 -F old.md",
        f"uv run python - <<'EOF' | gh issue comment 3 -F -\n{COPY}\nEOF",
        f"/usr/bin/env python3 - <<'EOF' > new.md; gh issue comment 3 -F new.md\n{COPY}\nEOF",
        f'timeout 5 python3 - <<< "{COPY}"; gh issue comment 3 -F old.md',
        f'echo "{COPY}" | bun -; gh issue comment 3 -F old.md',
    ],
)
def test_the_files_that_a_script_in_the_command_names_count(repo: Repo, names: Path, command: str) -> None:
    repo.write("notes/plan.md", "# Plan\nAsk Blue Heron\n")
    repo.write("old.md", "# Old\n")
    assert "notes/plan.md line 2" in why_not(ask(repo, command))


@pytest.mark.parametrize(
    "command",
    [
        "cat index.md | sort | gh issue comment 3 -F -",
        "sort < index.md | gh issue comment 3 -F -",
        "sort index.md | gh issue comment 3 -F -",
        "echo 'See notes/plan.md' > new.md; prettier -w new.md; gh issue comment 3 -F new.md",
        "echo 'See notes/plan.md' > new.md; gh issue comment 3 -F new.md",
    ],
)
def test_the_files_that_a_note_names_do_not_count(repo: Repo, names: Path, command: str) -> None:
    repo.write("notes/plan.md", "# Plan\nAsk Blue Heron\n")
    repo.write("index.md", "See notes/plan.md\n")
    assert "permissionDecision" not in json.dumps(ask(repo, command))


@pytest.mark.parametrize(
    "command",
    [
        "(cd sub && make); gh issue comment 3 -F plan.md",
        "(cd sub && make) && gh pr create -t x -F plan.md",
        "x=$(cd sub && pwd); gh issue comment 3 -F plan.md",
        "x=`cd sub && pwd`; gh issue comment 3 -F plan.md",
        "bash -c 'cd sub && ls'; gh issue comment 3 -F plan.md",
        "ssh box 'cd sub && ls'; gh issue comment 3 -F plan.md",
        "cd sub; cd -; gh issue comment 3 -F plan.md",
        "cd sub | cat; gh issue comment 3 -F plan.md",
        'ls | while read -r it; do cd "$it"; ls; done; gh issue comment 3 -F plan.md',
        "F=plan.md; (F=sub/plan.md; ls); gh issue comment 3 -F $F",
        "F=plan.md; { F=sub/plan.md; ls; } | cat; gh issue comment 3 -F $F",
        "(cd sub && (cd deeper; ls); ls) > out.txt; gh issue comment 3 -F plan.md",
    ],
)
def test_what_a_shell_of_its_own_does_stays_in_there(repo: Repo, names: Path, command: str) -> None:
    repo.write("plan.md", "Ask Blue Heron\n")
    repo.write("sub/plan.md", "Clean\n")
    assert "plan.md line 1" in why_not(ask(repo, command))


@pytest.mark.parametrize(
    "command",
    [
        "{ cd sub; ls; }; gh issue comment 3 -F plan.md",
        "if cd sub; then ls; fi; gh issue comment 3 -F plan.md",
        "eval 'cd sub'; gh issue comment 3 -F plan.md",
        "ls | { cd sub; gh issue comment 3 -F plan.md; }",
        "(cd sub; gh issue comment 3 -F plan.md)",
    ],
)
def test_a_group_in_the_same_shell_moves_it(repo: Repo, names: Path, command: str) -> None:
    repo.write("plan.md", "Ask Blue Heron\n")
    repo.write("sub/plan.md", "Clean\n")
    assert ask(repo, command) == {}


@pytest.mark.parametrize(
    "group",
    [
        "(echo Clean)",
        "{ echo Clean; }",
        "for one in 1 2; do echo Clean; done",
        "if true; then { echo Clean; }; fi",
        "case x in y) echo Clean;; (*) echo two;; esac",
        "echo two; (echo Clean)",
    ],
)
def test_only_what_is_written_inside_a_group_goes_on(repo: Repo, names: Path, group: str) -> None:
    answer = ask(repo, f"echo 'Ask Blue Heron'; {group} | gh issue comment 3 -F -")
    assert "permissionDecision" not in json.dumps(answer)
    inside = group.replace("Clean", "Ask Blue Heron")
    assert "-F line " in why_not(ask(repo, f"{inside} | gh issue comment 3 -F -"))
    assert "-b line " in why_not(ask(repo, f'gh issue comment 3 -b "$({inside})"'))


@pytest.mark.parametrize("group", ["(sed 1d)", "{ sed 1d; }", "(cat; echo two)"])
def test_what_goes_into_a_group_is_checked(repo: Repo, names: Path, group: str) -> None:
    why_not(ask(repo, f"echo 'Ask Blue Heron' | {group} | gh issue comment 3 -F -"))


def test_many_groups_cost_no_time(repo: Repo, names: Path) -> None:
    started = time.monotonic()
    ask(repo, "echo one\n" + "if true; then ls; fi\n" * 200 + "gh issue comment 3 -b x")
    assert time.monotonic() - started < 5


@NEEDS_LINKS
@pytest.mark.parametrize(
    "command",
    [
        "cat maze/**/nothere.sh > all.md; gh issue comment 3 -F all.md",
        "source maze/**/nothere.sh; gh issue comment 3 -F all.md",
        "cat maze/*/*/*/*/*/*/*/*/*/*/*/*/*/*/*/*/*/*/*/*/*/*/nothere.sh | gh issue comment 3 -F -",
    ],
)
def test_the_looking_for_files_comes_to_an_end(repo: Repo, names: Path, command: str) -> None:
    repo.write("maze/one.txt", "one\n")
    for way in ("left", "right"):  # each leads back to the start, so there are more paths than can ever be tried
        (repo.path / "maze" / way).symlink_to(repo.path / "maze", target_is_directory=True)
    started = time.monotonic()
    assert "wasn't checked for private names" in ask(repo, command)["systemMessage"]
    assert time.monotonic() - started < 20


def test_the_person_is_told_when_there_are_too_many_files_to_read(repo: Repo, names: Path) -> None:
    for number in range(201):
        repo.write(f"parts/{number}.md", "one\n")
    assert "private names: parts/*.md" in ask(repo, "cat parts/*.md | gh issue comment 3 -F -")["systemMessage"]
    (repo.path / "parts/7.md").unlink()
    assert ask(repo, "cat parts/*.md | gh issue comment 3 -F -") == {}


def test_the_clean_text_can_be_sent_with_the_next_command(repo: Repo, names: Path) -> None:
    repo.write("notes/plan.md", "# Plan\nAsk Blue Heron\n")
    assert ask(repo, f"{CLEAN} > clean.md") == {}
    assert repo.run_line(f"{CLEAN} > clean.md").returncode == 0
    assert ask(repo, "gh issue create -t Shelf --body-file clean.md") == {}


def test_the_person_is_not_asked_while_only_another_file_has_the_name_in_it(repo: Repo, names: Path) -> None:
    repo.write("notes/plan.md", "# Plan\nAsk Blue Heron\n")
    repo.write("clean.md", "# Clean\n")
    reason = why_not(ask(repo, "sed -i '' 's/Plan/Plans/' notes/plan.md && gh issue comment 3 -F clean.md"))
    assert "notes/plan.md line 2" in reason
    assert TWO_STEPS in reason
    assert "fine" not in reason
    assert "fine 2" in why_not(ask(repo, "gh issue comment 3 -F notes/plan.md"))


def test_two_steps_are_not_advised_when_the_name_is_simply_there(repo: Repo, names: Path) -> None:
    assert TWO_STEPS not in why_not(ask(repo, "gh issue create -t 'Blue Heron' -b \"$(date)\""))


def test_both_are_said_when_a_name_was_found_and_the_rest_could_not_be_read(repo: Repo, names: Path) -> None:
    reason = why_not(ask(repo, "gh issue create -t 'Blue Heron' -F missing.md"))
    assert "-t line 1" in reason
    assert "missing.md" in reason


def test_a_name_that_is_fine_in_this_project_may_be_sent(repo: Repo, names: Path) -> None:
    command = "gh issue comment 3 -b 'Ask Blue Heron'"
    why_not(ask(repo, command))
    assert repo.apart("fine", "2").returncode == 0
    assert ask(repo, command) == {}


def test_where_the_list_is_kept_is_taken_out_and_never_made_fine(repo: Repo, names: Path) -> None:
    reason = why_not(ask(repo, f"gh issue comment 3 -b 'See {names}'"))
    assert "where the list is kept: -b line 1" in reason
    assert "Take it out." in reason
    assert "fine" not in reason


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


LONG = "a" * 300


@pytest.mark.parametrize(
    "command",
    [
        *(f"echo x >> {LONG}", f"echo x > {LONG}", f"cat {LONG}", f"cd {LONG}", f"tool {LONG}/b", f"cp x {LONG}"),
        *("echo x >> 'a\0b'", "echo x >> '~\0'", "cat '~\0'", "tool '\ud800'", "cd ~nobody/x", "tool '~\ud800'"),
        *("tool " + "$(" * 2000, "(" * 2000, "bash -c '" + "(" * 2000 + "'"),
    ],
)
def test_no_command_keeps_the_rest_from_being_checked(repo: Repo, names: Path, command: str) -> None:
    assert "-b line 1" in why_not(ask(repo, f"gh issue comment 3 -b 'Blue Heron'; {command}"))
    if "((" not in command and "$(" not in command:
        assert "-b line 1" in why_not(ask(repo, f"{command}; gh issue comment 3 -b 'Blue Heron'"))


def test_files_named_before_are_not_taken_for_a_script(repo: Repo, names: Path) -> None:
    script = 'gh issue comment 3 -b "$1"\neval "$(tool hook)"\n' + "if test x; then echo 'some text'; fi\n" * 100
    for number in range(100):
        repo.write(f"lib/{number}.sh", script)
    start = time.monotonic()
    ask(repo, "ruff check lib; eval \"$(tool hook)\"; gh issue comment 3 -b 'All clear'")
    assert time.monotonic() - start < 5
    repo.write("lib/notes.sh", "gh issue comment 3 -b 'Blue Heron'\n")
    assert ask(repo, "ruff check lib; eval \"$(tool hook)\"; gh issue comment 3 -b 'All clear'") == {}


def test_the_person_is_told_when_a_command_goes_too_deep_to_be_read(repo: Repo, names: Path) -> None:
    assert "wasn't checked" in ask(repo, "(" * 2000 + "gh issue comment 3 -b 'Blue Heron'")["systemMessage"]


@pytest.mark.parametrize(
    "command",
    [
        *("", "gh issue comment 3 -b 'open", "$(", "<<", "cat <<EOF", "a `b", ")", '"${', "`"),
        *("bash -c", "bash -o", "eval", "source", "xargs -I"),
        "cat > new.sh <<'EOF'\ngh issue comment 3 -b x\nbash new.sh\nEOF\nbash new.sh",  # it starts itself
    ],
)
def test_a_command_that_makes_no_sense_breaks_nothing(repo: Repo, names: Path, command: str) -> None:
    ask(repo, f"{command}")
    ask(repo, f"gh issue comment 3 -b x {command}")
    ask(repo, f"gh issue comment 3 -b x; {command}")
