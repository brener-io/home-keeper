"""
Reads what a shell script does with files, programs and its output, without running it.
"""

from __future__ import annotations

import posixpath
import re
from collections.abc import Mapping

from keeper.agent_hooks.script_work import HARMLESS, Part, Seen
from keeper.shell import (
    AFTER_A_GROUP,
    ASSIGNED,
    COUNTS,
    FLAG,
    SHELLS,
    SHELLS_DEEP,
    Command,
    Shell,
    Text,
    find_program_name,
    join,
)

# What the reader of commands doesn't know, and what stands for the same here.
SUMS = re.compile(r"\$\(\([^\n]*?\)\)")
CONDITIONS = re.compile(r"(?<![$(])\(\([^\n]*?\)\)|\[\[\s[^\n]*?\s\]\]")
LISTS = re.compile(r"\b(\w+\+?=)\(([^()]*)\)")
OWN_FOLDER = re.compile(r"\$\{(\w+)(?:\[0\])?%/\*\}")
FIRST_OF_A_LIST = re.compile(r"\$\{(\w+)\[0\]\}")
OR_ELSE = re.compile(r"\$\{(\w+):?-([^{}]*)\}")  # a variable, and what counts when it isn't set
FUNCTION = re.compile(  # to a "}" as far to the right as its first line, or on the same line
    r"^([ \t]*)(?:function[ \t]+([\w:-]+)[ \t]*(?:\(\))?|([\w:-]+)[ \t]*\(\))\s*"
    r"\{(?:[ \t]*(?:#[^\n]*)?\n(.*?)^\1\}|([^\n]*)\})[ \t]*$",
    re.MULTILINE | re.DOTALL,
)
CASE = re.compile(r"(?:\bin\b|;;|;&|\n)\s*\(?([^()\n;]+)\)")

SETS_VARIABLES = ("export", "local", "declare", "readonly", "typeset")
LOOKS_FOR = ("grep", "egrep", "rg", "sed", "awk", "gawk", "jq")  # the first word is no file
READS_FILES = (*LOOKS_FOR, "head", "tail", "tac", "nl", "cut", "sort", "uniq", "fold", "fmt", "rev")
SEEMS_A_FILE = re.compile(r"\S*/\S*|[\w-]*\.?[\w-]+\.\w{1,5}")
SAYS_NOTHING = (
    *("true", "false", ":", "test", "[", "exit", "return", "break", "continue", "set", "shopt", "unset", "wait"),
    *("export", "umask", "sleep", "mkdir", "touch", "chmod", "case", "select"),
)
READ_AS_BEFORE = ("cd", "cat", "tee", "read", "echo", "printf", "mktemp", "shift", "set", "eval")
COUNTING = ("wc", "stat", "du", "file", "cmp", "md5", "md5sum", "shasum", "sha1sum", "sha256sum")  # and no more
MOST_CALLS = 200  # of the script's own functions
SOMETHING = Text(missing=("what a program writes",))


def read_shell_script(text: str, place: str, seen: Seen, variables: Mapping[str, str]) -> None:
    own = {"0": place, "BASH_SOURCE": place} if place else {}
    script = Script(text, seen, {**variables, **own})
    try:
        output = script.read_commands()
    except RecursionError:
        seen.is_all_read = False
        return
    seen.add_output(output.written, any(seen.is_handoff(file) for file, _ in output.files))


class Script(Shell):
    """
    Follows a whole script. It opens no file: what it reads is only known by its path.
    """

    def __init__(self, text: str, seen: Seen, variables: Mapping[str, str]) -> None:
        text = CONDITIONS.sub("true", SUMS.sub("0", text))
        text = LISTS.sub(lambda found: f'{found[1]}"{re.sub(chr(34), "", found[2])}"', text)
        text = FIRST_OF_A_LIST.sub(r"${\1}", OWN_FOLDER.sub(r'$(dirname "$\1")', text))
        self.functions = {found[2] or found[3]: found[4] or found[5] or "" for found in FUNCTION.finditer(text)}
        super().__init__(FUNCTION.sub("", text), seen.root, variables)
        self.seen = seen
        self.calls = 0
        self.no_programs: set[str] = set()
        if re.search(r"\bcase\b", text):
            self.no_programs = {one.strip(" \t\"'") for found in CASE.findall(text) for one in found.split("|")}
        self.inside: list[Text] = []  # what the commands write in the group that ends

    def read_live(self) -> Text:
        found = OR_ELSE.match(self.text, self.at)
        if not found:
            return super().read_live()
        self.at = found.end()
        known = self.variables.get(found[1])
        return known if known and known.written else self.read_apart(found[2], self.read_quoted)

    def finish(self, command: Command) -> Text:
        first = next((at for at, word in enumerate(command.words) if word.written in SETS_VARIABLES), None)
        if first is not None:
            command.words = [word for word in command.words[first:] if ASSIGNED.fullmatch(word.written)]
        self.inside = list(command.inside)
        output = super().finish(command)
        if command.saved_in is not None:
            command.inside.clear()
        return output

    def follow(self, words: list[Text], given: Text | None) -> Text:
        first = words[0].written
        name = find_program_name(first)
        plain = [word for word in words[1:] if not FLAG.fullmatch(word.written)]
        if first in AFTER_A_GROUP:
            return join([*self.inside, *([given] if given else [])]) if self.inside else Text()
        if first in self.functions:
            return self.call(self.functions[first], words[1:])
        if name == "for":
            self.variables = (
                {**self.variables, words[1].written: join(words[3:], " ")} if len(words) > 3 else self.variables
            )
            return Text()
        if name == "trap":
            return self.run(words[1]) if len(words) > 2 else Text()
        if name in READ_AS_BEFORE or (name in SHELLS and any(re.fullmatch("-[a-z]*c", w.written) for w in words)):
            return super().follow(words, given)
        if first in self.no_programs or name in SAYS_NOTHING:
            return Text()
        if name == "xargs":
            rest = words[1:]
            while rest and re.fullmatch(r"-.*|\d+|\{\}", rest[0].written):
                rest = rest[1:]
            return self.follow([*rest, *([given] if given else [])], None) if rest else given or Text()
        if name in ("source", "."):
            self.seen.parts += [Part("sh", self.locate(word)) for word in plain[:1]]
            return Text()
        if self.follow_files(name, words, plain):
            return Text()
        if name == "pwd":
            return Text(self.folder)
        if name in ("realpath", "readlink") and plain:
            return plain[0]
        if name == "basename" and plain:
            return plain[0]._replace(written=posixpath.basename(plain[0].written))
        if name == "dirname" and plain:
            return plain[0]._replace(written=posixpath.dirname(plain[0].written) or ".")
        if name == "date":
            return Text("0")  # says when, so a file with only this is no text for anybody
        text = given or Text()
        self.seen.add_program([word.written for word in words], text.written, lambda path: self.locate(Text(path)))
        if name in COUNTS and any(COUNTS[name].fullmatch(word.written) for word in words[1:]):
            return SOMETHING
        if name not in HARMLESS or name in COUNTING:
            return SOMETHING
        return join([*([] if name in COUNTS else words[1:]), *self.read_arguments(name, plain), text, SOMETHING], " ")

    def call(self, function: str, arguments: list[Text]) -> Text:
        self.calls += 1
        if self.calls > MOST_CALLS or self.depth == SHELLS_DEEP:
            self.seen.is_all_read = False
            return SOMETHING
        return self.run(Text(function), arguments)

    def follow_files(self, name: str, words: list[Text], plain: list[Text]) -> bool:
        """
        Whether this command moves, deletes or changes files.
        """
        places = [self.find_place(word) for word in plain]
        flags = [word.written for word in words[1:] if word.written.startswith("-")]
        if name in ("cp", "mv", "ln", "install") and len(places) > 1:
            for place in places[:-1]:
                self.seen.add_move(place, places[-1])
        elif name in ("rm", "rmdir", "unlink", "trash", "shred"):
            for place in places:
                self.seen.add_deleted(place)
        elif name == "find" and any(flag in ("-delete", "-exec", "-execdir", "-ok") for flag in flags):
            if "-delete" in flags or "rm" in [word.written for word in plain]:
                self.seen.add_deleted(places[0] if places else "")
            else:
                self.seen.is_all_read = False
        elif name == "sed" and any(re.match("-i|--in-place", flag) for flag in flags):
            self.seen.add_file(places[-1] if places else "")
        else:
            return False
        return True

    def read_arguments(self, name: str, plain: list[Text]) -> list[Text]:
        if name not in READS_FILES:
            return []
        files = plain[1:] if name in LOOKS_FOR else plain
        if name == "jq":  # it is given texts too
            files = [word for word in files if SEEMS_A_FILE.fullmatch(word.written)]
        return [self.read_file(word) for word in files]

    def find_place(self, path: Text) -> str:
        """
        Empty when only a part of the path is known, and that part doesn't say that it is a handoff.
        """
        place = self.locate(path) if path.written else ""
        return "" if path.missing and not self.seen.is_handoff(place) and not place.startswith("/new file") else place

    def save(self, path: Text, text: Text, adds: bool) -> None:
        self.seen.add_file(self.find_place(path), None if text.missing or text.files else text.written)
        super().save(path, text, adds)

    def read_file(self, path: Text, given: Text | None = None) -> Text:
        if path.written in ("-", "/dev/stdin"):
            return given or Text()
        place = self.locate(path)
        return self.saved.get(place) or Text(files=((place, ""),), missing=("what is in a file",))

    def read_named(self, texts: list[Text]) -> dict[str, str]:
        return {}

    def find_files(self, path: Text) -> list[str]:
        return []
