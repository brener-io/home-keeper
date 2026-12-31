"""
What the script says about somebody's own hooks that are about a handoff: what each does, and how to switch it off. The
scripts here are made up, in the ways in which people write them.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import Repo
from own_settings import KEY, PICK_UP, Person, name_hooks
from windows import Window

SAVES, GIVES, REMINDS = "It saves one.", "It gives one back.", "It reminds of one."
CANNOT_TELL = "Nobody can tell what this one does."
SAVE_IN_SHELL = f"""#!/bin/bash
# Reminds nobody, and gives nothing back.
TOKEN={KEY}
set -euo pipefail
input=$(cat)
transcript=$(echo "$input" | jq -r '.transcript_path')
dir="$HOME/.notes/handoffs"
mkdir -p "$dir"
case "$1" in
  manual|auto) why="$1" ;;
  *) why=unknown ;;
esac
if [[ -f "$transcript" && $(wc -l < "$transcript") -gt 3 ]]; then
  {{
    echo "# Where we were ($why)"
    git log --oneline -5
    tail -n 40 "$transcript" | jq -r '.message.content'
  }} > "$dir/$(basename "$PWD").md"
fi
echo "Handoff saved." >&2
"""
SAVE_IN_PYTHON = f"""#!/usr/bin/env python3
import json
import sys
from datetime import datetime
from pathlib import Path

TOKEN = "{KEY}"
HANDOFFS = Path.home() / ".notes" / "handoffs"


def main():
    event = json.load(sys.stdin)
    lines = Path(event["transcript_path"]).read_text().splitlines()[-40:]
    write(HANDOFFS / f"{{datetime.now():%Y-%m-%d}}.md", lines)


def write(file, lines):
    file.parent.mkdir(parents=True, exist_ok=True)
    with open(file, "w") as target:
        target.write("\\n".join(lines))


main()
"""
GIVE_IN_SHELL = """#!/bin/sh
newest=$(ls -t "$HOME/.notes/handoffs/"*.md | head -1)
[ -n "$newest" ] || exit 0
text=$(cat "$newest")
jq -n --arg text "$text" '{hookSpecificOutput: {hookEventName: "SessionStart", additionalContext: $text}}'
"""
GIVE_IN_PYTHON = """
import json, os
file = os.path.join(os.path.expanduser("~"), "last-session.md")
if os.path.exists(file):
    with open(file) as f:
        context = f.read()
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": context}}))
"""
REMIND_IN_SHELL = """#!/bin/bash
size=$(wc -c < "$(jq -r .transcript_path)")
asked="/tmp/handoff-asked-$PPID"
if (( size > 600000 )) && [ ! -f "$asked" ]; then
  touch "$asked"
  echo "This session is getting long. Time to write a handoff."
fi
"""
REMIND_IN_PYTHON = """
import json, sys
used = json.load(sys.stdin).get("used", 0)
if used > 80:
    print(json.dumps({"systemMessage": f"{used}% is full. Run /handoff now."}))
"""


@pytest.fixture
def claude(repo: Repo) -> Iterator[Person]:
    person = Person(repo, "claude")
    yield person
    person.window.close()


def add_script(person: Person, name: str, text: str) -> str:
    """
    Returns how a hook names it.
    """
    file = person.home / "bin" / name
    file.parent.mkdir(exist_ok=True)
    file.write_text(text, encoding="utf-8")
    return f"~/bin/{name}"


def look_at(person: Person, event: str, command: str) -> str:
    """
    What is said about somebody's only hook.
    """
    person.add(person.own / "settings.json", name_hooks(event, command=command))
    return find_line(person, 1)


def find_line(person: Person, number: int) -> str:
    done = person.look()
    assert done.returncode == 0
    lines = [line for line in done.stdout.splitlines() if f"Old hook {number}:" in line]
    assert len(lines) == 1, done.stdout
    return lines[0]


@pytest.mark.parametrize(
    ("name", "text", "event", "what"),
    [
        ("keep.sh", SAVE_IN_SHELL, "PreCompact", SAVES),
        ("keep.py", SAVE_IN_PYTHON, "SessionEnd", SAVES),
        ("give.sh", GIVE_IN_SHELL, "SessionStart", GIVES),
        ("give.py", GIVE_IN_PYTHON, "SessionStart", GIVES),
        ("remind.sh", REMIND_IN_SHELL, "UserPromptSubmit", REMINDS),
        ("remind.py", REMIND_IN_PYTHON, "Stop", REMINDS),
    ],
)
def test_it_says_what_a_script_does(claude: Person, name: str, text: str, event: str, what: str) -> None:
    program = "python3" if name.endswith(".py") else "bash"
    said = look_at(claude, event, f"{program} {add_script(claude, name, text)}")
    assert f"{claude.own / 'settings.json'}, on {event}" in said
    assert what in said
    assert "also" not in said
    assert CANNOT_TELL not in said


@pytest.mark.parametrize(
    ("event", "command", "what"),
    [
        ("SessionStart", "cat .notes/handoff.md 2>/dev/null || true", GIVES),
        ("PreCompact", "git diff > ~/last-session.txt", SAVES),
        ("Stop", "echo 'Remember to make a handoff' >&2; exit 2", REMINDS),
        ("SessionStart", "sh -c 'test -f HANDOFF.md && head -50 HANDOFF.md'", GIVES),
    ],
)
def test_a_command_without_a_script_is_read_too(claude: Person, event: str, command: str, what: str) -> None:
    assert what in look_at(claude, event, command)


@pytest.mark.parametrize(
    ("name", "text", "what"),
    [
        ("function.sh", 'keep() {\n  local file="$1"\n  git log > "$file"\n}\nkeep ~/handoff.md\n', SAVES),
        ("line.sh", 'keep() { git log > "$1"; }\ntrap "keep $HOME/handoff.md" EXIT\n', SAVES),
        ("find.sh", 'f=$(find ~/handoffs -name "*.md" | sort | tail -1)\nsed -n "1,80p" "$f"\n', GIVES),
        ("loop.sh", 'for f in ~/handoffs/*.md; do\n  cat "$f"\ndone\n', GIVES),
        (
            "options.py",
            "import argparse\nparser = argparse.ArgumentParser()\nparser.add_argument('--out', default='handoff.md')\n"
            "open(parser.parse_args().out, 'w').write('x')\n",
            SAVES,
        ),
        (
            "class.py",
            "from pathlib import Path\nclass Store:\n    def __init__(self, root):\n"
            "        self.file = Path(root) / 'handoff.md'\n    def give(self):\n        print(self.file.read_text())\n"
            "Store('.').give()\n",
            GIVES,
        ),
    ],
)
def test_a_path_is_followed_to_where_it_is_used(claude: Person, name: str, text: str, what: str) -> None:
    program = "python3" if name.endswith(".py") else "bash"
    said = look_at(claude, "SessionStart", f"{program} {add_script(claude, name, text)}")
    assert what in said
    assert "A part of it" not in said


@pytest.mark.parametrize(
    "folder",
    [
        '$(dirname "$0")',
        "${0%/*}",
        '$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)',
        "${MY_SCRIPTS:-$HOME/bin}",
    ],
)
def test_a_script_that_another_one_starts_is_read_too(claude: Person, folder: str) -> None:
    add_script(claude, "keep.py", SAVE_IN_PYTHON)
    start = add_script(claude, "start.sh", f'#!/bin/bash\nexec python3 "{folder}/keep.py" "$@"\n')
    assert SAVES in look_at(claude, "PreCompact", start)


@pytest.mark.parametrize(
    ("event", "what"),
    [
        ("PreCompact", SAVES),  # what a hook prints there reaches nobody as a handoff
        ("SessionStart", "It saves one and gives one back. Which of these it does then, nobody can tell."),
    ],
)
def test_a_script_for_more_than_one_moment(claude: Person, event: str, what: str) -> None:
    both = GIVE_IN_PYTHON + SAVE_IN_PYTHON
    said = look_at(claude, event, f"python3 {add_script(claude, 'both.py', both)}")
    assert what in said


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("words.sh", "# Writes a handoff to ~/handoff.md, and gives it back\ntrue\n"),
        ("words.py", '"""\nSaves a handoff.\n"""\nprint("The handoff is a fine idea")\n'),
        ("other.js", "require('fs').writeFileSync('handoff.md', 'x')\n"),
        ("broken.py", "open('handoff.md', 'w').write(\n"),
        ("unknown.sh", 'echo "handoff" > "$SOMEWHERE"\n'),
        ("hidden.py", "import handoff_tools\nhandoff_tools.go()\n"),
        ("log.sh", 'echo "saved the handoff" >> ~/handoff.log\n'),
        ("search.sh", "if grep -q TODO ~/handoff.md; then echo busy; fi\n"),
        ("other-tool.sh", 'some-tool "Write a handoff now"\n'),
        ("count.sh", 'echo "The handoff has $(wc -l < handoff.md) lines"\n'),
        ("mark.sh", "cat ~/handoff-state.txt\n"),
        ("never.sh", "keep() {\n  date > handoff.md\n  git log >> handoff.md\n}\necho done\n"),
        ("sad.py", 'print("Could not save the handoff")\n'),
    ],
)
def test_it_does_not_guess(claude: Person, name: str, text: str) -> None:
    program = {"sh": "sh", "py": "python3", "js": "node"}[name.rpartition(".")[2]]
    said = look_at(claude, "SessionStart", f"{program} {add_script(claude, name, text)}")
    assert CANNOT_TELL in said
    assert not any(what in said for what in (SAVES, GIVES, REMINDS))


@pytest.mark.parametrize(
    ("more", "kind"),
    [
        ("curl -s https://example.com -d done", "uses the internet"),
        ("afplay /System/Library/Sounds/Glass.aiff", "plays a sound or shows a message"),
        ("git add -A && git commit -m wip", "changes something in Git"),
        ("npm test", "runs tests or other tools for code"),
        ("rm -rf ./build", "deletes other files"),
        ('date >> "$HOME/sessions.log"', "writes other files"),
        ("claude -p 'tidy the code'", "starts an AI"),
        ("my-own-tool --all", "runs other programs"),
    ],
)
def test_it_says_what_else_a_script_does(claude: Person, more: str, kind: str) -> None:
    said = look_at(claude, "PreCompact", f"bash {add_script(claude, 'keep.sh', f'{SAVE_IN_SHELL}{more}{chr(10)}')}")
    assert f"{SAVES} It also {kind}." in said
    assert "tidy" not in said
    assert "example" not in said


@pytest.mark.parametrize(
    ("more", "kind"),
    [
        ("import urllib.request\nurllib.request.urlopen('https://example.com')", "uses the internet"),
        ("import subprocess\nsubprocess.run(['osascript', '-e', 'beep'])", "plays a sound or shows a message"),
        ("import os\nos.system('git push')", "changes something in Git"),
        ("import os\nos.remove('/work/old.txt')", "deletes other files"),
        ("Path('/work/hours.csv').write_text('8')", "writes other files"),
        ("import subprocess\ncommand = ['make', 'all']\nsubprocess.call(command)", "runs tests or other tools"),
    ],
)
def test_it_says_what_else_a_python_script_does(claude: Person, more: str, kind: str) -> None:
    said = look_at(claude, "PreCompact", f"python3 {add_script(claude, 'keep.py', f'{SAVE_IN_PYTHON}{more}{chr(10)}')}")
    assert f"{SAVES} It also {kind}" in said


@pytest.mark.parametrize("more", ["import notes_of_mine", "exec(open('/work/more').read())"])
def test_it_says_when_a_part_was_not_seen(claude: Person, more: str) -> None:
    command = f"python3 {add_script(claude, 'keep.py', f'{SAVE_IN_PYTHON}{more}{chr(10)}')}"
    said = look_at(claude, "PreCompact", command)
    assert f"{SAVES} A part of it can't be read from here, so it may do more." in said


def test_what_belongs_to_the_handoff_is_no_other_work(claude: Person) -> None:
    more = """
tmp=$(mktemp)
claude -p "Write a handoff of this session" < "$transcript" > "$tmp"
mv "$tmp" "$dir/newest.md"
find "$dir" -name '*.md' -mtime +30 -delete
rm -f "$dir/old.md"
osascript -e 'display notification "Handoff saved"'
"""
    said = look_at(claude, "SessionEnd", f"bash {add_script(claude, 'keep.sh', SAVE_IN_SHELL + more)}")
    assert SAVES in said
    assert "also" not in said


def test_the_name_of_the_project_says_nothing(tmp_path: Path) -> None:
    repo = Repo(tmp_path.resolve() / "handoff-tools")
    repo.path.mkdir()
    repo.git("init", "-q", "-b", "main")
    person = Person(repo, "claude")
    try:
        script = add_script(person, "count.sh", 'wc -l notes.md > "$CLAUDE_PROJECT_DIR/count.txt"\n')
        person.add(person.own / "settings.json", name_hooks("Stop", command=f"sh {script}"))
        assert "No other hook seems to be about a handoff" in person.look().stdout
    finally:
        person.window.close()


def test_a_hook_at_another_moment_is_listed_too(claude: Person) -> None:
    said = look_at(claude, "PostToolUse", f"bash {add_script(claude, 'remind.sh', REMIND_IN_SHELL)}")
    assert "on PostToolUse" in said
    assert REMINDS in said


@pytest.mark.parametrize(
    ("event", "matcher", "when"),
    [
        ("PreCompact", "", "just before a session is shortened"),
        ("SessionStart", "", "when a session starts"),
        ("SessionStart", "compact", "after a session was shortened"),
        ("SessionStart", "startup|clear", "when a new session starts and after /clear"),
        ("Stop", "", "at the end of a reply"),
    ],
)
def test_it_says_in_plain_words_when_it_runs(claude: Person, event: str, matcher: str, when: str) -> None:
    claude.add(claude.own / "settings.json", name_hooks(event, command="cat handoff.md", matcher=matcher))
    assert f"on {event}, {when}" in find_line(claude, 1)


def test_two_hooks_in_one_place_can_be_told_apart(claude: Person) -> None:
    hooks = [name_hooks("Stop", command=command)["Stop"][0] for command in ("true", "cat handoff.md", "echo handoff")]
    claude.add(claude.own / "settings.json", {"Stop": hooks})
    assert "number 2 of the 3 there" in find_line(claude, 1)
    assert "number 3 of the 3 there" in find_line(claude, 2)


def test_both_tools_are_looked_at(claude: Person) -> None:
    ours = name_hooks(*PICK_UP)
    claude.repo.configure(handoff={"pick_up": True})
    claude.add(claude.repo.path / ".claude/settings.json", {**ours, **name_hooks("SessionEnd", command="handoff")})
    claude.add(claude.home / ".codex/hooks.json", name_hooks("PreCompact", command="git diff > handoff.md"))
    first, second = find_line(claude, 1), find_line(claude, 2)
    assert f"{claude.repo.path / '.claude/settings.json'}, on SessionEnd" in first
    assert "in Claude Code" in first
    assert "take this hook out of that file" in first
    assert f"{claude.home / '.codex/hooks.json'}, on PreCompact" in second
    assert "in Codex" in second
    assert "type /hooks in Codex, and switch it off there" in second
    assert "Old hook 3" not in claude.look().stdout


@pytest.mark.parametrize("tool", ["claude", "codex"])
@pytest.mark.parametrize("form", ["path", "inline", "both"])
def test_the_hooks_that_a_plugin_names_itself(claude: Person, tool: str, form: str) -> None:
    folder = claude.home / f".{tool}/plugins/cache/shed/memory/1.0"
    if tool == "claude":
        claude.add(claude.own / "settings.json", {}, enabledPlugins={"memory@shed": True})
    else:
        (claude.home / ".codex").mkdir()
        (claude.home / ".codex/config.toml").write_text('[plugins."memory@shed"]\nenabled = true\n', encoding="utf-8")
    hooks = name_hooks("SessionStart", command='sh "${CLAUDE_PLUGIN_ROOT}/bin/give.sh"')
    claude.add(folder / "config/more.json", hooks)
    (folder / "bin").mkdir()
    (folder / "bin/give.sh").write_text(GIVE_IN_SHELL, encoding="utf-8")
    manifest = folder / f".{tool}-plugin/plugin.json"
    manifest.parent.mkdir()
    named = {"path": "./config/more.json", "inline": hooks, "both": ["./config/more.json", hooks]}[form]
    manifest.write_text(json.dumps({"name": "memory", "hooks": named}), encoding="utf-8")
    said = find_line(claude, 1)
    assert GIVES in said
    off = {"claude": "type /plugin in Claude Code, and switch off the plugin memory", "codex": "type /hooks in Codex"}
    assert off[tool] in said
    assert ("Old hook 2" in claude.look().stdout) == (form == "both")
    # The file that both tools look for by themselves. Codex leaves it out when the plugin names others.
    claude.add(folder / "hooks/hooks.json", name_hooks("SessionEnd", command="git diff > handoff.md"))
    assert ("hooks/hooks.json, on SessionEnd" in claude.look().stdout) == (tool == "claude")


def test_a_plugins_folder_in_another_place(claude: Person) -> None:
    claude.add(claude.own / "settings.json", {}, enabledPlugins={"memory@shed": True})
    folder = claude.home / "elsewhere"
    claude.window.close()
    claude.repo.env["CLAUDE_CODE_PLUGIN_CACHE_DIR"] = str(folder)
    claude.window = Window(claude.repo, "claude")
    claude.window.session = "s1"
    file = folder / "cache/shed/memory/1.0/hooks/hooks.json"
    claude.add(file, name_hooks("SessionStart", command="cat handoff.md"))
    assert f"{file}, on SessionStart" in find_line(claude, 1)


def test_a_script_that_starts_one_that_is_gone_is_named(claude: Person) -> None:
    said = look_at(claude, "Stop", add_script(claude, "start.sh", '#!/bin/sh\nexec "$HOME/bin/gone"\n'))
    assert CANNOT_TELL in said


def test_what_can_be_seen_is_said_even_when_nobody_can_tell(claude: Person) -> None:
    said = look_at(claude, "SessionEnd", "curl -s https://example.com/handoff")
    assert f"{CANNOT_TELL} All that can be seen: it uses the internet." in said


def test_looking_changes_nothing(claude: Person) -> None:
    look_at(claude, "PreCompact", f"bash {add_script(claude, 'keep.sh', SAVE_IN_SHELL)}")
    before = read_all(claude.home)
    claude.look()
    assert read_all(claude.home) == before
    assert not (claude.home / ".notes").exists()


def read_all(folder: Path) -> dict[Path, bytes]:
    return {file: file.read_bytes() for file in folder.rglob("*") if file.is_file()}
