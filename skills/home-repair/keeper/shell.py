"""
What a shell command says and sends.
"""

from __future__ import annotations

import glob
import os
import posixpath
import re
import shlex
from collections import deque
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import suppress
from fnmatch import fnmatch, fnmatchcase
from itertools import islice
from pathlib import Path
from typing import NamedTuple

from keeper.paths import WHOLE_PATH, find_home, is_note, join_path, straighten


def find_program_name(path: str) -> str:
    return re.sub(r"\.exe$", "", re.split(r"[\\/]", path)[-1], flags=re.IGNORECASE)


# Commands go by their shape, "issue create" or "api", so that no list of Git servers is needed.
THINGS_SENT = (
    *("issue", "issues", "pr", "prs", "pull", "pulls", "mr", "mrs"),
    *("incident", "incidents", "epic", "epics", "discussion", "discussions"),
)
ADDING = ("create", "new", "comment", "note")
SENDING = (*ADDING, "edit", "update", "review", "close", "reopen", "merge", "revert")
MAY_SEND = re.compile(rf"\b(?:{'|'.join(THINGS_SENT)}|comment|api)\b")  # most commands stop here
# The flags of gh and glab. The others, a label for example, are checked as text too.
TEXT_FLAGS = ("-b", "--body", "-d", "--description", "-m", "--message")
FILE_FLAGS = ("-F", "--body-file", "--description-file", "--input", "--attach")
FIELD_FLAGS = ("-f", "--raw-field", "-F", "--field", "--form")  # of the api command, with key=value or key=@file
PLACE_FLAGS = ("-R", "--repo", "-H", "--head", "-B", "--base", "-s", "--source-branch", "--target-branch", "--hostname")
TYPED_FLAGS = ("-e", "--editor", "-w", "--web", "-T", "--template", "--recover")
TYPED = "text from an editor or a web page"

FLAG = re.compile(r"(--[\w-]+)(?:=(.*))?|(-[A-Za-z])=?(.*)", re.DOTALL)
WEB_ADDRESS = re.compile(r"https?://\S+")

# How a shell command is written
LINE_GOES_ON = "\\\n"  # a backslash at the end of a line
SPACE = re.compile(r"(?:[^\S\n]|\\\n)+")
PLAIN = re.compile(r"[^\s;&|()<>\\'\"$`]+")  # letters that mean nothing special
PLAIN_IN_QUOTES = re.compile(r"[^\\$`\"]+|\"")
END_OF_COMMAND = re.compile(r"\|\||&&|\|&|[;&|\n()]")
REDIRECT = re.compile(r"(\d*|&)(<<<|<<-?|<&|<>|<(?!\()|>>|>&|>\||>(?!\())")
VARIABLE = re.compile(r"\$(?:([A-Za-z_]\w*|[0-9@*])|\{([A-Za-z_]\w*|[0-9]+|[@*])([^}]*)\}|(\{![^}]*\}))")
MANY_WORDS = " "  # stands for any number of words that can't be known, such as "$@"
ESCAPED_TEXT = re.compile(r"\$'((?:[^'\\]|\\.)*)'", re.DOTALL)
ESCAPE = re.compile(r"\\(u[0-9a-fA-F]{4}|.)")
ASSIGNED = re.compile(r"([A-Za-z_]\w*)(\+?)=(.*)", re.DOTALL)
BEFORE_A_COMMAND = (
    *("if", "then", "elif", "else", "while", "until", "do", "!", "{", "time"),
    *("export", "local", "declare", "readonly"),
)
ENDS_WITH = {  # what starts commands that count as one, and what ends them. Brackets are read apart
    **{"{": "}", "if": "fi", "case": "esac"},
    **dict.fromkeys(("for", "select", "until", "while"), "done"),
}
AFTER_A_GROUP = (")", *ENDS_WITH.values())
ECHO_FLAGS = ("-n", "-e", "-E", "-ne", "-en")
SHELLS = ("bash", "dash", "ksh", "sh", "zsh")
RUNS_ITS_WORDS = ("eval", "ssh", "su", "watch", "cmd", "wsl")  # as a shell command
POWERSHELLS = ("powershell", "pwsh")
STRANGE = "PowerShell-expression"  # stands for a part of a PowerShell command that isn't followed
SHELLS_DEEP = 5  # a script may start itself
FILLS_IN = ("xargs", "parallel")  # they put their standard input among the words of another command
# These write no more than numbers and names of files, and nothing of what is in them. If in doubt, it isn't here.
SAYS_LITTLE = (
    *("wc", "ls", "stat", "du", "basename", "dirname", "realpath", "readlink", "chmod", "test", "[", "[["),
    *("cksum", "md5", "md5sum", "shasum", "sha1sum", "sha256sum", "mkdir", "rm"),
)
COUNTS = {  # so do these, when a flag asks for no more than that. The letters beside it are flags without a value
    "grep": re.compile(r"--(count|files-with-matches|files-without-match|quiet)|-[EFHhinorsvwx]*[cLlq][EFHhinorsvwx]*"),
    "rg": re.compile(r"--(count|files-with-matches|files-without-match|quiet)|-[FHinosvwx]*[clq][FHinosvwx]*"),
}
GIT_SAYS_LITTLE = ("add", "commit", "push", "rm", "status")
ONLY_READ = (*COUNTS, "git", "head", "tail")  # and never send, though they may look for words like "issue create"
# The ":" of a drive, as in C:/work, stays with its path.
AROUND_A_PATH = re.compile(r"^-[A-Za-z]|(?:[\s\"'`=,;@()\[\]{}<>]|(?<!\b[A-Za-z]):|:(?![\\/]))+")
PATTERN = re.compile(r"[*?\[]")  # it can stand for more than one file
LONGEST_FILE = 1_000_000  # letters. More than any text that is sent
MOST_FILES = 200  # that are read of one folder
MOST_LOOKS = 50_000  # at the files and folders that a path with a * may mean, in a whole command. About half a second


class Text(NamedTuple):
    """
    What a part of a shell command stands for.
    """

    written: str = ""  # in the command itself
    files: tuple[tuple[str, str], ...] = ()  # the path and the text of each file it reads
    missing: tuple[str, ...] = ()  # what can't be known without running the command
    is_from_outside: bool = False  # from a file or a program, so it isn't all written in the command
    is_pattern: bool = False  # a part outside quotes can stand for more than one file, as in *.md


class Group(NamedTuple):
    """
    Commands that count as one, such as those between { and }.
    """

    end: str  # the word that ends it
    folder: str  # where it starts
    variables: dict[str, Text]  # when it starts
    is_piped: bool = False


class Command:
    def __init__(self, given: Text | None = None, is_piped: bool = False) -> None:
        self.words: list[Text] = []
        self.given = given  # its standard input
        self.is_piped = is_piped  # from another command
        self.inside: list[Text] = []  # what the commands write in the group that it ends
        self.saved_in: Text | None = None  # the file that it writes to
        self.adds = False  # to that file


class Shell:
    """
    Reads a shell command far enough to know what text it sends. It runs nothing.
    """

    def __init__(self, command: str, folder: str, environment: Mapping[str, str], is_powershell: bool = False) -> None:
        self.text = command
        self.is_powershell = is_powershell
        self.at = 0
        self.after_heredoc = 0  # where the line after this one starts, when it isn't simply the next one
        self.folder = self.start = straighten(folder)
        self.variables = {name: Text(value) for name, value in environment.items()}
        self.saved: dict[str, Text] = {}  # files that the command writes before it reads them
        self.given: dict[str, str] = {}  # what its programs are given in the command itself: where, and the text
        self.around: dict[str, str] = {}  # the files it names: where, and the text
        self.changed: set[str] = set()  # the files that those programs may change
        self.looks = 0  # for the files that a path with a * means
        self.cut_short: set[str] = set()  # the paths that may mean more files than were found
        self.sent: dict[str, str] = {}  # where the text is, and the text
        self.sends_from_outside = False
        self.missing: list[str] = []
        self.sendings = 0  # how many of its commands send something
        self.depth = 0  # how many shells inside each other
        self.ran: list[tuple[str, list[Text]]] = []  # each command, and the folder that it runs in

    # Reading

    def read(self) -> None:
        """
        Read the whole command.
        """
        if self.is_powershell:
            self.text = write_as_sh(self.text)
        self.read_commands()

    def read_commands(self, nested: bool = False) -> Text:
        """
        Read to the end, or to the closing bracket when nested. Returns what the commands write.
        """
        groups = [(Group("", self.folder, self.variables), list[Text]())]
        command = Command()
        while self.at < len(self.text):
            if self.text[self.at] == "#":
                self.at = self.find("\n")
            elif redirect := REDIRECT.match(self.text, self.at):
                self.at = redirect.end()
                self.read_redirect(command, *redirect.groups())
            elif end := END_OF_COMMAND.match(self.text, self.at):
                self.at = end.end()
                goes_on = end[0] in ("|", "|&")
                output = self.end_command(command, groups, goes_on)
                command = Command(output, is_piped=True) if goes_on else Command()
                if end[0] == "(":
                    command.inside = [output, self.read_inner()]
                    command.words.append(Text(")"))
                elif not goes_on:
                    groups[-1][1].append(output)
                if end[0] == ")" and nested and groups[-1][0].end != "esac":  # in a case, it ends a pattern
                    break
                if end[0] == "\n" and self.after_heredoc:
                    self.at, self.after_heredoc = self.after_heredoc, 0
            elif space := SPACE.match(self.text, self.at):
                self.at = space.end()
            else:
                command.words.append(self.read_word())
        return join([*(output for _, outputs in groups for output in outputs), self.end_command(command, groups)])

    def read_inner(self) -> Text:
        """
        Read a shell of its own, to its closing bracket. Its folder and variables stay in there.
        """
        kept = self.folder, self.variables
        output = self.read_commands(nested=True)
        self.folder, self.variables = kept
        return output

    def find(self, end: str) -> int:
        at = self.text.find(end, self.at)
        return at if at >= 0 else len(self.text)

    def read_word(self) -> Text:
        parts: list[Text] = []
        while self.at < len(self.text):
            if self.text[self.at] == "\\":
                after = self.text[self.at + 1 : self.at + 2]
                parts.append(Text("" if after == "\n" else after))
                self.at += 2
            elif self.text[self.at] == "'":
                self.at += 1
                end = self.find("'")
                parts.append(Text(self.text[self.at : end]))
                self.at = end + 1
            elif self.text[self.at] == '"':
                self.at += 1
                parts.append(self.read_quoted('"'))
            elif escaped := ESCAPED_TEXT.match(self.text, self.at):
                parts.append(Text(unescape(escaped[1])))
                self.at = escaped.end()
            elif self.text[self.at] in "$`":
                parts.append(self.read_live())
            elif self.text.startswith(("<(", ">("), self.at):
                self.at += 2
                parts.append(Text(f"/dev/fd/{self.at}"))
                self.saved[parts[-1].written] = self.read_inner()
            elif plain := PLAIN.match(self.text, self.at):
                parts.append(Text(plain[0], is_pattern=bool(PATTERN.search(plain[0]))))
                self.at = plain.end()
            else:
                break
        return join(parts)

    def read_quoted(self, end: str = "") -> Text:
        """
        Read to the closing quote. Without one, read everything, as in a heredoc.
        """
        parts: list[Text] = []
        while self.at < len(self.text):
            if self.text[self.at] == end:
                self.at += 1
                break
            if self.text[self.at] == "\\":
                after = self.text[self.at + 1 : self.at + 2]
                parts.append(Text("" if after == "\n" else after if after in '"\\$`' else f"\\{after}"))
                self.at += 2
            elif self.text[self.at] in "$`":
                parts.append(self.read_live())
            elif plain := PLAIN_IN_QUOTES.match(self.text, self.at):
                parts.append(Text(plain[0]))
                self.at = plain.end()
        return join(parts)

    def read_live(self) -> Text:
        """
        Read a variable or another command, which the shell replaces by its text.
        """
        if self.text.startswith("$(", self.at):
            self.at += 2
            inner = self.read_inner()
            return inner._replace(written=inner.written.rstrip("\n"))
        if self.text[self.at] == "`":
            self.at += 1
            end = self.find("`")
            inner = self.text[self.at : end]
            self.at = end + 1
            return self.read_apart(inner, self.read_inner)
        variable = VARIABLE.match(self.text, self.at)
        if not variable:
            self.at += 1
            return Text("$")
        self.at = variable.end()
        if variable[4]:
            return unknown(f"${variable[4]}")
        name = variable[1] or variable[2]
        if variable[3] in ("[@]", "[*]") or (name in ("@", "*") and name not in self.variables):
            return unknown(f"${name}", MANY_WORDS)
        if variable[3]:  # changed first, as in ${name:0:500}
            return join([self.variables.get(name, Text()), unknown(f"${name}", variable[3])])
        return self.variables.get(name, unknown(f"${name}"))

    def read_apart(self, text: str, read: Callable[[], Text]) -> Text:
        kept = self.text, self.at, self.after_heredoc
        self.text, self.at, self.after_heredoc = text, 0, 0
        found = read()
        self.text, self.at, self.after_heredoc = kept
        return found

    def read_redirect(self, command: Command, stream: str, arrow: str) -> None:
        if space := SPACE.match(self.text, self.at):
            self.at = space.end()
        start = self.at
        target = self.read_word()
        if arrow.startswith("<<") and arrow != "<<<":
            is_live = self.text[start : self.at] == target.written  # quotes around the end word keep it as it is
            command.given = self.read_heredoc(target.written, arrow == "<<-", is_live)
        elif arrow == "<<<":
            command.given = target
        elif arrow == "<" and not stream:
            command.given = self.read_file(target)
        elif arrow in (">", ">>", ">|") and stream in ("", "1", "&"):
            command.saved_in, command.adds = target, arrow == ">>"

    def read_heredoc(self, end: str, is_indented: bool, is_live: bool) -> Text:
        at = self.after_heredoc or self.find("\n") + 1
        lines: list[str] = []
        while at < len(self.text):
            stop = self.text.find("\n", at)
            line = self.text[at : stop if stop >= 0 else len(self.text)]
            at += len(line) + 1
            line = line.lstrip("\t") if is_indented else line
            if line == end:
                break
            lines.append(line)
        self.after_heredoc = at
        text = "\n".join(lines)
        return self.read_apart(text, self.read_quoted) if is_live else Text(text)

    # Following what the commands do

    def end_command(self, command: Command, groups: list[tuple[Group, list[Text]]], goes_on: bool = False) -> Text:
        """
        Follow a command that was read to its end, and the groups that its first words start or end. Returns what it
        writes. In a pipe it runs in a shell of its own, but zsh keeps the variables of the last part.
        """
        start = Group("", self.folder, self.variables, command.is_piped)
        for word in command.words:
            if len(groups) > 1 and word.written == groups[-1][0].end:
                start, inside = groups.pop()
                command.inside += inside
            elif word.written in ENDS_WITH:
                groups.append((start._replace(end=ENDS_WITH[word.written]), []))
                start = start._replace(is_piped=False)
            elif word.written not in (*BEFORE_A_COMMAND, ")"):
                break
        output = self.finish(command)
        self.folder = start.folder if goes_on or start.is_piped else self.folder
        self.variables = start.variables if goes_on else self.variables
        return join([*command.inside, output])

    def finish(self, command: Command) -> Text:
        """
        Follow one command that was read to its end. Returns what it writes.
        """
        words = deque(command.words)
        while words:
            assigned = ASSIGNED.fullmatch(words[0].written)
            if assigned:
                value = words[0]._replace(written=assigned[3])
                before = [self.variables.get(assigned[1], Text())] if assigned[2] else []
                self.variables = {**self.variables, assigned[1]: join([*before, value])}
            elif words[0].written not in BEFORE_A_COMMAND:
                break
            words.popleft()
        output = self.follow(list(words), command.given) if words else command.given or Text()  # as in $(< file)
        if command.saved_in is None:
            return output
        self.save(command.saved_in, output, command.adds)
        return Text()

    def follow(self, words: list[Text], given: Text | None) -> Text:
        self.ran.append((self.folder, words))
        name = find_program_name(words[0].written)
        flags = [word.written for word in words[1:] if FLAG.fullmatch(word.written)]
        others = [word for word in words[1:] if not FLAG.fullmatch(word.written)]
        if name == "cd":
            before = Text(self.folder)
            to = others[-1] if others else before
            self.folder = self.locate(self.variables.get("OLDPWD", before) if to.written == "-" else to)
            self.variables = {**self.variables, "OLDPWD": before}
            return Text()
        if name == "read":
            variable = others[-1].written if others else "REPLY"
            text = given or unknown(f"${variable}")
            self.variables = {**self.variables, variable: text}
            return Text()
        if name == "cat":
            read = [self.read_file(word, given) for word in others]
            self.around.update(self.read_named(others))
            return join(read) if others else given or Text()
        if name == "tee":
            for word in others:
                self.save(word, given or Text(), "-a" in flags)
            return given or Text()
        if name in ("echo", "printf"):
            text = join([word for word in words[1:] if word.written not in ECHO_FLAGS], " ")
            text = text._replace(written=unescape(text.written) if name == "printf" or "-e" in flags else text.written)
            return text if name == "printf" else text._replace(written=f"{text.written}\n")
        if name == "mktemp":
            return Text(f"/new file {self.at}")  # a path of its own, so what is written there can be found again
        if name == "shift" or (name == "set" and "--" in flags):
            self.variables = {key: text for key, text in self.variables.items() if not re.fullmatch("[0-9]+|[@*]", key)}
            return Text()
        if name in RUNS_ITS_WORDS:
            return self.run(join([join(words[1:], " "), given or Text()], "\n"))
        little = find_little(name, words[1:])
        who = "another command" if not name or name in AFTER_A_GROUP else name
        unread = unknown(f"what {who} writes")
        if little is not None:
            return join([*little, unread._replace(is_from_outside=False)], " ")
        words = fill_in(words, given) if given else words
        sends = name not in (*ONLY_READ, STRANGE) and self.follow_sending(words, given)
        output = self.follow_script(words, given)
        if output:
            return output
        if not sends:
            self.look_around(who, words, given or Text())
        return unread

    def look_around(self, who: str, words: list[Text], given: Text) -> None:
        """
        Remember what a program is given. What it does with that isn't followed, so all of it may be in what is sent.
        """
        # A whole path is no text, and often holds the person's own name.
        own = " ".join(word.written for word in words[1:] if not WHOLE_PATH.match(word.written))
        for where, text in ((f"the {who} command", own), (f"the text that goes into {who}", given.written)):
            self.given[where] = f"{self.given[where]}\n{text}" if where in self.given else text
        named = self.read_named([*words, Text(given.written)])
        self.changed.update(named if who not in ONLY_READ else ())
        self.around.update({**named, **dict(given.files)})

    def read_named(self, texts: list[Text]) -> dict[str, str]:
        """
        What is in the files that these texts name, in whatever form, and what was already read of them. A script that
        the command writes itself may name more. A note may too, but nothing runs that.
        """
        found: dict[str, str] = {}
        left = deque(texts)
        while left:
            text = left.popleft()
            found.update(text.files)
            parts = AROUND_A_PATH.split(text.written)
            named = [text._replace(written=part) for part in dict.fromkeys((text.written, *parts))]
            for place in dict.fromkeys(place for part in named for place in self.find_files(part)):
                read = self.read_place(place)
                if place in self.saved and not is_note(place) and self.shorten(place) not in found:
                    left.append(Text(read.written))
                found.update({self.shorten(place): read.written, **dict(read.files)})
        return found

    def find_files(self, path: Text) -> list[str]:
        """
        The files that a path stands for: one, all in a folder, or those that fit a *. In quotes a * only counts after
        a folder, or every sum would name files. Not the folder that the command runs in, one around it or the home
        folder, because many programs are given those.
        """
        place = self.locate(path)
        star = PATTERN.search(place)
        folder = posixpath.join(posixpath.dirname(place[: star.start()]) if star else place, "")
        is_around = any(posixpath.join(own, "").startswith(folder) for own in (self.folder, straighten(find_home("~"))))
        try:
            if place in self.saved or Path(place).is_file():
                return [place]
            if not path.written or (is_around and not (star and path.is_pattern)):
                return []
            rest = place[len(folder) :]
            if Path(place).is_dir():
                folder, rest = posixpath.join(place, ""), "**"
            elif not star:
                return []
            found = list(islice(self.look_for(folder, rest.split("/")), MOST_FILES + 1))
            if len(found) > MOST_FILES or self.looks == MOST_LOOKS:
                self.cut_short.add(place)
            pattern = f"{glob.escape(folder)}{rest}"
            saved = [file for file in self.saved if file not in found and fnmatchcase(file, pattern)]
            return [*found[:MOST_FILES], *saved]
        except (OSError, ValueError, re.error):  # not a path at all
            return []

    def look_for(self, folder: str, steps: list[str]) -> Iterator[str]:
        """
        The files in a folder that fit the rest of a path with a *, the nearest first. A whole command gets only so many
        looks, or /**/notes.md would search the whole disk.
        """
        left = deque([(folder, steps)])
        while left and self.looks < MOST_LOOKS:
            self.looks += 1
            folder, (step, *rest) = left.popleft()
            if not PATTERN.search(step):
                if rest:
                    left.append((f"{folder}{step}/", rest))
                elif Path(f"{folder}{step}").is_file():
                    yield f"{folder}{step}"
                continue
            is_deep = step == "**"
            if is_deep and rest:  # it can stand for no folder at all
                left.append((folder, rest))
            with suppress(OSError), os.scandir(folder or ".") as entries:
                for entry in islice(entries, MOST_LOOKS - self.looks):
                    self.looks += 1
                    if not fnmatch(entry.name, step) or (entry.name.startswith(".") and not step.startswith(".")):
                        continue
                    further = [step, *rest] if is_deep else rest
                    if further and os.path.isdir(entry):
                        left.append((f"{folder}{entry.name}/", further))
                    elif not rest and os.path.isfile(entry):
                        yield f"{folder}{entry.name}"

    def follow_script(self, words: list[Text], given: Text | None) -> Text | None:
        """
        Follow the shell commands inside a command, as in bash -c. Returns what they write, or None without any.
        """
        words = words[1:] if words[0].written in ("source", ".") else words
        script = self.find_script(words, given)
        if script:
            return self.run(script, words[1:])
        names = [find_program_name(word.written).lower() for word in words]
        at = next((at for at, name in enumerate(names) if name in (*SHELLS, *POWERSHELLS)), None)
        if at is None:
            return None
        if names[at] in POWERSHELLS:
            return self.follow_powershell(words[at + 1 :], given)
        letters, rest = split_shell_options(words[at + 1 :])
        if "c" in letters:
            return self.run(rest[0], rest[2:]) if rest else None
        if not rest or "s" in letters:
            return self.run(given, rest) if given else None
        script = self.find_script(rest, given)
        return self.run(script, rest[1:]) if script else None

    def follow_powershell(self, words: list[Text], given: Text | None) -> Text | None:
        """
        Follow the commands inside powershell -Command, or those in a script that the same command writes.
        """
        at = next((at for at, word in enumerate(words) if re.fullmatch("[-/]c[a-z]*", word.written, re.I)), None)
        if at is None:
            at = next((at for at, word in enumerate(words) if self.locate(word) in self.saved), None)
            script = self.find_script(words[at:], given) if at is not None else None
        else:
            script = join(words[at + 1 :], " ")
            script = given if script.written == "-" else script
            script = script and script._replace(written=write_as_sh(script.written))
        return self.run(script, []) if script else None

    def find_script(self, words: list[Text], given: Text | None) -> Text | None:
        """
        What is in the script that these words start, when the same command writes it.
        """
        if words and words[0].written == "/dev/stdin":
            return given
        if not words or self.locate(words[0]) not in self.saved:
            return None
        script = self.read_file(words[0])
        is_powershell = words[0].written.lower().endswith(".ps1")
        return script._replace(written=write_as_sh(script.written)) if is_powershell else script

    def run(self, script: Text, arguments: list[Text] | None = None) -> Text:
        """
        Follow a script. Without arguments, not even an empty list, it is a part of the shell that starts it.
        """
        if self.depth == SHELLS_DEEP:
            return unknown("what a script in a script writes")
        kept, sendings = (self.folder, self.variables), self.sendings
        if arguments is not None:
            numbered = {str(number): argument for number, argument in enumerate(arguments, 1)}
            every = join(arguments, " ")
            self.variables = {**self.variables, **numbered, "@": every, "*": every}
        self.depth += 1
        text = script.written.strip() or "\n".join(text for _, text in script.files)
        if script.is_from_outside and not text:  # out of a program, so what went in is the best we have
            text = "\n".join(self.given.values())
        output = self.read_apart(text, self.read_commands)
        self.depth -= 1
        self.folder, self.variables = (self.folder, self.variables) if arguments is None else kept
        if self.sendings > sendings:  # what was put into the script may be in what it sends
            self.send("", script._replace(written=""))
        return output

    def locate(self, path: Text) -> str:
        return join_path(self.folder, path.written)

    def shorten(self, place: str) -> str:
        """
        How a message names a file.
        """
        return place[len(self.start) + 1 :] if place.startswith(f"{self.start}/") else place

    def save(self, path: Text, text: Text, adds: bool) -> None:
        place = self.locate(path)
        before = [self.read_file(path)] if adds and self.find_files(path) else []
        self.saved[place] = join([*before, text])
        self.changed.discard(self.shorten(place))

    def read_file(self, path: Text, given: Text | None = None) -> Text:
        if path.written in ("-", "/dev/stdin"):
            return given or unknown("its standard input")
        if path.missing:  # as in "$file" or, after xargs, what ls writes
            self.around.update(self.read_named([path]))
            return Text(missing=path.missing, is_from_outside=True)
        places = self.find_files(path)
        read = [self.read_place(place) for place in places]
        if not places or self.locate(path) in self.cut_short:
            read.append(Text(missing=(path.written,)))
        elif any(self.shorten(place) in self.changed for place in places):
            read.append(Text(missing=(f"{path.written}, which the same command may change",)))
        return join(read)._replace(is_from_outside=True)

    def read_place(self, place: str) -> Text:
        return self.saved[place] if place in self.saved else read_text(self.shorten(place), place)

    # What is sent

    def may_send_more(self, command: str) -> bool:
        """
        True if a PowerShell command seems to send more than was found, and has a part that can't be known.
        """
        has_unknown = any(word.missing for _, words in self.ran for word in words)
        return has_unknown and len(SEEMS_TO_SEND.findall(command)) > self.sendings

    def follow_sending(self, words: list[Text], given: Text | None) -> bool:
        """
        Remember what a command sends. False if it sends nothing.
        """
        pairs = pair_flags(words)
        # Another program may start it, so it can be anywhere. A flag without a value seems to take the word after it.
        plain = [value for flag, value in pairs if value and not flag]
        after_flags = [value for _, value in pairs if value]
        act, number = find_act(plain) or find_act(after_flags) or ("", None)
        if not act and "api" not in (value.written for value in after_flags):
            return False
        self.sendings += 1
        if not act:
            self.follow_api(pairs, given)
            return True
        has_text = False
        for flag, value in pairs:
            if value and value is number:  # only looked up in a file, so nothing else of that file is sent
                value = Text(value.written)
            if flag.startswith("--fill") or flag == "-f":
                self.missing.append("text from the commits")
                has_text = True
            elif flag in TYPED_FLAGS and (flag.startswith("--") or not value):
                self.missing.append(TYPED)
                has_text = True
            elif not value or flag in PLACE_FLAGS:
                continue
            elif flag in FILE_FLAGS:
                self.send(flag, self.read_file(value._replace(written=value.written.split("#")[0]), given))
                has_text = True
            elif flag in ("-d", "--description") and value.written == "-":
                self.missing.append(TYPED)
                has_text = True
            elif flag in TEXT_FLAGS or not (WEB_ADDRESS.fullmatch(value.written) or (not flag and is_word(value))):
                if not flag and value.written.strip():  # often a number that another command looks up
                    has_text = has_text or not value.missing
                    value = value._replace(missing=())
                self.send(flag, value)
                has_text = has_text or flag in TEXT_FLAGS
        if act in ADDING and not has_text:
            self.send("its standard input", given or Text(missing=(TYPED,)))
        return True

    def follow_api(self, pairs: list[tuple[str, Text | None]], given: Text | None) -> None:
        method = next((value.written for flag, value in pairs if value and flag in ("-X", "--method")), "")
        for flag, value in pairs:
            if not value or method.upper() == "GET":
                continue
            if flag == "--input":
                self.send(flag, self.read_file(value, given), is_json=True)
            elif flag in FIELD_FLAGS:
                key, _, text = value.written.partition("=")
                value = value._replace(written=text.lstrip("@") if text.startswith("@") else text)
                is_file = text.startswith("@") and flag != "-f"
                self.send(f"{flag} {key}", self.read_file(value, given) if is_file else value, is_json=True)

    def send(self, where: str, text: Text, is_json: bool = False) -> None:
        self.missing += text.missing
        self.sends_from_outside |= text.is_from_outside
        for place, part in dict.fromkeys([(where or "the command", text.written), *text.files]):
            part = unescape(part, line_end=" ") if is_json else part  # one line of JSON may hold many
            self.sent[place] = f"{self.sent[place]}\n{part}" if place in self.sent else part


def read_text(name: str, place: str) -> Text:
    try:
        text = Path(place).read_text(encoding="utf-8") if Path(place).stat().st_size <= LONGEST_FILE else None
    except (OSError, UnicodeDecodeError):
        text = None
    return Text(missing=(name,)) if text is None else Text(files=((name, text),))


def find_little(name: str, words: list[Text]) -> list[Text] | None:
    """
    The words that may be in what a program writes, if that is no more than numbers and names of files. None if it is.
    """
    plain = [word for word in words if not FLAG.fullmatch(word.written) and not WHOLE_PATH.match(word.written)]
    if name in COUNTS and any(COUNTS[name].fullmatch(word.written) for word in words):
        return plain[1:]  # without what it looks for
    if name == "git":
        act = next((value.written for flag, value in pair_flags(words) if value and not flag), "")
        return plain if act in GIT_SAYS_LITTLE else None
    return plain if name in SAYS_LITTLE else None


def unknown(what: str, written: str = "") -> Text:
    """
    Text that can't be known without running the command. So it may be from anywhere.
    """
    return Text(written, missing=(what,), is_from_outside=True)


def join(texts: Iterable[Text], between: str = "") -> Text:
    texts = list(texts)
    return Text(
        written=between.join(text.written for text in texts),
        files=tuple(dict.fromkeys(file for text in texts for file in text.files)),
        missing=tuple(dict.fromkeys(what for text in texts for what in text.missing)),
        is_from_outside=any(text.is_from_outside for text in texts),
        is_pattern=any(text.is_pattern for text in texts),
    )


def unescape(text: str, line_end: str = "\n") -> str:
    """
    Replace what stands for another letter, such as \\n and \\u00eb.
    """

    def replace(escape: re.Match[str]) -> str:
        letter = escape[1]
        if len(letter) > 1:
            return chr(int(letter[1:], 16))
        return {"n": line_end, "r": " ", "t": " "}.get(letter, letter)

    return ESCAPE.sub(replace, text)


def fill_in(words: list[Text], given: Text) -> list[Text]:
    """
    The words after xargs, or a program like it, has put its standard input among them.
    """
    names = [find_program_name(word.written) for word in words]
    at = next((at for at, name in enumerate(names) if name in FILLS_IN), None)
    if at is None:
        return words
    mark = "{}"
    for place, word in enumerate(words[at + 1 :], at + 1):
        if word.written.startswith("-I"):
            mark = word.written[2:] or "".join(names[place + 1 : place + 2])
            at = place if word.written[2:] else place + 1
            break
    if not mark or not any(mark in word.written for word in words[at + 1 :]):
        return [*words, given]
    filled = [
        join([given._replace(written=word.written.replace(mark, given.written)), word._replace(written="")])
        if mark in word.written
        else word
        for word in words[at + 1 :]
    ]
    return [*words[: at + 1], *filled]


def split_shell_options(words: list[Text]) -> tuple[str, list[Text]]:
    """
    The letters of a shell's options, such as euc in -euc, and the words after its options.
    """
    letters = ""
    rest = deque(words)
    while rest and rest[0].written[:1] in ("-", "+"):
        option = rest.popleft().written
        if option in ("-", "--"):
            break
        is_long = option.startswith("--")
        letters += "" if is_long else option[1:]
        takes = option in ("--rcfile", "--init-file") if is_long else len(re.findall("[oO]", option))
        for _ in range(min(takes, len(rest))):  # such as pipefail after -o
            rest.popleft()
    return letters, list(rest)


def find_act(words: list[Text]) -> tuple[str, Text | None] | None:
    """
    What the command does to an issue or another thing it sends, such as create, and the word that says to which one.
    """
    for at, (thing, act) in enumerate(zip(words, words[1:])):
        if thing.written in THINGS_SENT and act.written in SENDING:
            return act.written, None if act.written in ("create", "new") else next(iter(words[at + 2 :]), None)
        if thing.written == "comment" and act.written.isdigit():
            return thing.written, act
    return None


def is_word(text: Text) -> bool:
    """
    A number or a branch, and no sentence.
    """
    return not text.is_from_outside and len(text.written.split()) < 2 and text.written != MANY_WORDS


def pair_flags(words: list[Text]) -> list[tuple[str, Text | None]]:
    """
    Put each flag with the word after it, because which flags take one differs between commands.
    """
    pairs: list[tuple[str, Text | None]] = []
    rest = deque(words)
    while rest:
        word = rest.popleft()
        match = FLAG.fullmatch(word.written)
        if not match:
            pairs.append(("", word))
            continue
        flag = match[1] or match[3]
        joined = match[2] if match[1] else match[4] or None
        if joined is not None:
            pairs.append((flag, word._replace(written=joined)))
        elif rest and (not is_word(rest[0]) or not FLAG.fullmatch(rest[0].written)):
            pairs.append((flag, rest.popleft()))
        else:
            pairs.append((flag, None))
    return pairs


# PowerShell

# It takes curly quotes for straight ones.
ONE_QUOTE = "['\u2018\u2019\u201a\u201b]"
TWO_QUOTES = '["\u201c\u201d\u201e]'
IN_POWERSHELL = {
    name: re.compile(pattern, re.IGNORECASE)
    for name, pattern in {
        "space": r"(?:[^\S\n]|`\n|<#[\s\S]*?(?:#>|\Z)|#[^\n]*|\n\s*(?=\|(?!\|)))+",
        "end": r"[\n;]|\|\||&&|\|",
        "call": rf"[&.](?=[\s$({{]|{ONE_QUOTE}|{TWO_QUOTES})\s*",
        "assignment": r"(?:\[[^\]\n]*\]\s*)*\$(?:\{([^}\n]+)\}|((?:\w+:)?\w+))\s*(\+?)=(?!=)\s*",
        "expression": rf"[$(!\[]|@[({{]|@?(?:{ONE_QUOTE}|{TWO_QUOTES})|\d[\d.]*(?![\w.\\/-])|-not\b",
        "opening": r"(?:else|try|do|finally|begin|process|end|return)(?![\w.-])",  # a command can come right after it
        "clause": r"(?:if|elseif|while|until|switch|for|foreach|catch|param|function|filter|throw|trap)(?![\w.-])",
        "loop": r"foreach\s*\(\s*\$(\w+)\s+in\b",
        "literal": rf"{ONE_QUOTE}((?:[^'\u2018\u2019\u201a\u201b]|{ONE_QUOTE}{{2}})*){ONE_QUOTE}?",
        "literal lines": rf"@{ONE_QUOTE}[^\S\n]*\n([\s\S]*?)(?:(?:\n|(?<=\n)){ONE_QUOTE}@|\Z)",
        "text": TWO_QUOTES,
        "end of text": rf"{TWO_QUOTES}(?!{TWO_QUOTES})",
        "lines": rf"@{TWO_QUOTES}[^\S\n]*(?:\n(?!{TWO_QUOTES}@))?",
        "end of lines": rf"\n{TWO_QUOTES}@",
        "doubled": rf"{TWO_QUOTES}{{2}}",
        "in text": r"[^`$\"\u201c\u201d\u201e\n]+|[\s\S]",
        "escape": r"`([\s\S]?)",
        "variable": r"\$(?:\{([^}\n]+)\}|((?:\w+:)?\w+|[?^$]))",
        "member": r"(?:\.|::)\w+|\[[^\]\n]*\]",
        "type": r"\[[^\]\n]*\]\s*",
        "plus": r"\+(?!\+)\s*",
        "redirect": r"([*1-6]?)(>>?)(&\d)?[^\S\n]*",
        "comma": r",\s*",
        "plain": r"(?:[^\s;&|(){}`$,>'\"\u2018-\u201e]|,(?=\w))+",
        "parameter": r"-([a-z]+):?",
    }.items()
}
ESCAPED = {"n": "\n", "r": " ", "t": " ", "0": "", "\n": ""}
CMDLETS = {  # and the short names for them: what the same thing is called here
    **dict.fromkeys(("get-content", "gc", "type", "cat"), "cat"),
    **dict.fromkeys(("set-location", "sl", "cd", "chdir", "push-location", "pushd"), "cd"),
    **dict.fromkeys(("write-output", "write", "echo", "write-host"), "echo"),
    **dict.fromkeys(("set-content", "sc", "out-file"), "save"),
    **dict.fromkeys(("add-content", "ac"), "add"),
    **dict.fromkeys(("tee-object", "tee"), "tee"),
    **dict.fromkeys(("out-string", "out-null"), "pass on"),
    **dict.fromkeys(("invoke-expression", "iex"), "pwsh -c"),
    **dict.fromkeys(("start-process", "saps", "start"), "eval"),
}
# Their parameters can be shortened, as in -Enc. Of some only the name matters, or nothing at all.
CMDLET_PLACES = ("path", "filepath", "literalpath")
CMDLET_VALUES = ("value", "inputobject", "object", "argumentlist", "args", "command")
CMDLET_SWITCHES = ("append", "force", "nonewline", "raw", "noclobber", "passthru", "wait", "nonewwindow", "noenumerate")
NO_TEXT = (
    *("encoding", "width", "totalcount", "tail", "head", "first", "last", "delimiter", "readcount", "erroraction"),
    *("foregroundcolor", "backgroundcolor", "separator", "windowstyle", "workingdirectory"),
)
RUNS_POWERSHELL = re.compile(r"\b(?:powershell|pwsh)\b", re.IGNORECASE)
# Something that is sent, also when it is a list of words for later.
SEEMS_TO_SEND = re.compile(
    rf"\b(?:{'|'.join(THINGS_SENT)})['\",\s]+(?:{'|'.join(SENDING)})\b|\bcomment['\",\s]+\d"
    r"|\bapi['\",\s]+/?(?:repos|projects|orgs|graphql)\b"
)
QUOTED = r"""(?:"[^"\n]*"|'[^'\n]*'|[^\s;|]+)"""
# Places, and no text: a folder to go to, the repo or branch it is for, and whole paths.
IS_A_PLACE = re.compile(
    rf"\b(?:cd|sl|chdir|pushd|set-location|push-location)\s+(?:-\w+\s+)?{QUOTED}"
    rf"|(?<!\S)(?-i:{'|'.join(PLACE_FLAGS)})[\s=]+{QUOTED}|(?<=[\"'])[A-Za-z]:[\\/][^\"'\n]*|(?<!\w)[A-Za-z]:[\\/]\S*",
    re.IGNORECASE,
)


def write_as_sh(command: str) -> str:
    """
    A PowerShell command as the sh command that sends the same text, because Shell reads only that. A part that has no
    such form becomes a program that Shell doesn't know, so what comes out of it counts as unread.
    """
    return PowerShell(command).read_commands()


def flatten_powershell(command: str) -> str:
    """
    All the text in a PowerShell command, as it reads without the quotes and marks in between.
    """
    text = IS_A_PLACE.sub(" ", command.replace("\r\n", "\n"))
    text = re.sub(r"(['\"])\s*\+\s*['\"]", "", text)
    return re.sub(r"`([\s\S])", lambda escape: ESCAPED.get(escape[1], escape[1]), text).replace("''", "'")


class PowerShell:
    """
    Reads a PowerShell command, and writes each part of it as sh.
    """

    def __init__(self, command: str) -> None:
        self.text = command.replace("\r\n", "\n")
        self.at = 0

    def take(self, what: str) -> re.Match[str] | None:
        """
        Go past what comes next, if it is this.
        """
        match = IN_POWERSHELL[what].match(self.text, self.at)
        self.at = match.end() if match else self.at
        return match

    def take_letters(self, *ways: str) -> str:
        found = next((letters for letters in ways if self.text.startswith(letters, self.at)), "")
        self.at += len(found)
        return found

    def is_at_end(self, ends: str = "\n;|&)}") -> bool:
        return self.at >= len(self.text) or self.text[self.at] in ends

    def read_commands(self, end: str = "") -> str:
        """
        Read to the end, or to the bracket that closes them.
        """
        written: list[str] = []
        is_piped = False
        while self.at < len(self.text):
            self.take("space")
            if end and self.take_letters(end):
                break
            if ended := self.take("end"):
                is_piped = ended[0] == "|"
                written.append(ended[0])
                while is_piped and self.text[self.at : self.at + 1].isspace():
                    self.at += 1
            elif self.take_letters("{"):
                written.append(f"\n{self.read_commands('}')}\n")
                self.take("space")
                written.append(STRANGE if self.text.startswith("|", self.at) else "")
            elif self.take_letters(")", "}"):  # one that nothing opened
                continue
            else:
                written.append(self.read_statement(is_piped))
                is_piped = False
        return " ".join(written)

    def read_inner(self, end: str = ")") -> str:
        return f'"$({self.read_commands(end)})"'

    def read_statement(self, is_piped: bool) -> str:
        if self.take("call"):
            return self.read_command()
        if assigned := self.take("assignment"):
            name = name_variable(assigned[1] or assigned[2])
            value = [self.read_statement(False)]
            self.take("space")
            while self.text.startswith("|", self.at) and not self.text.startswith("||", self.at):
                self.at += 1
                self.take("space")
                value.append(self.read_statement(True))
                self.take("space")
            return f'{name}{assigned[3]}="$({" | ".join(value)})"'
        if not is_piped and self.take("opening"):
            return ""
        if not is_piped and (loop := self.take("loop")):
            return f"read {name_variable(loop[1])}\n{STRANGE} {self.read_inner()}"
        if not is_piped and self.take("clause"):
            return " ".join((STRANGE, *self.read_words("\n;|&)}{")[0]))
        if IN_POWERSHELL["expression"].match(self.text, self.at):
            word, after = self.read_expression()
            return " ".join(("echo", word, *after))
        return self.read_command()

    def read_command(self) -> str:
        words, after = self.read_words()
        return " ".join((*rename_cmdlet(words), *after))

    def read_words(self, ends: str = "\n;|&)}") -> tuple[list[str], list[str]]:
        """
        The words up to the end of a command, and apart from them where its output goes.
        """
        words: list[str] = []
        after: list[str] = []
        while True:
            self.take("space")
            if self.text.startswith("&", self.at) and not self.text.startswith("&&", self.at):
                self.at += 1  # it goes on in the background
                break
            if self.is_at_end(ends):
                break
            if redirect := self.take("redirect"):
                if not redirect[3]:
                    stream = redirect[1] if redirect[1] not in ("*", "1") else ""
                    after.append(f"{stream}{redirect[2]} {self.read_word() or '/dev/null'}")
            elif not self.take("comma"):
                words.append(self.read_word() or "''")
        return words, after

    def read_word(self) -> str:
        parts: list[str] = []
        if self.text.startswith("@", self.at) and self.text[self.at + 1 : self.at + 2].isalnum():
            self.take("plain")  # @words stands for all the words in that list
            return f'"$({STRANGE})"'
        while not self.is_at_end() and not self.text[self.at].isspace() and self.text[self.at] not in ",>":
            if self.text.startswith("`\n", self.at):
                break
            part = self.read_part()
            if part is None:
                plain = self.take("plain")
                letters = plain[0] if plain else self.take_letters(self.text[self.at])
                part = letters if re.fullmatch(r"[\w./:=@%+,*?~-]+", letters) else shlex.quote(letters)
            parts.append(part)
        return "".join(parts)

    def read_expression(self) -> tuple[str, list[str]]:
        """
        A value, such as a text or some that are added up, as one word. And where it goes.
        """
        parts: list[str] = []
        while True:
            while self.take("type") and not self.text.startswith(("::", "."), self.at):
                pass
            part = self.read_part()
            parts.append(self.read_members(part or "''"))
            self.take("space")
            if self.take("plus"):
                continue
            words, after = self.read_words()
            if words:  # not known what happens to it
                return f'{"".join(parts)}"$({" ".join((STRANGE, *parts, *words))})"', after
            return "".join(parts), after

    def read_members(self, word: str) -> str:
        """
        A value with something of it asked for, as in $issue.body or $text.Trim(), stays known only in part.
        """
        given: list[str] = []
        has_members = False
        while self.take("member"):
            has_members = True
            if self.take_letters("("):
                given.append(self.read_inner())
        return f'{word}"$({" ".join((STRANGE, word, *given))})"' if has_members else word

    def read_part(self) -> str | None:
        """
        A quoted text, a variable, or something in brackets. None if it is anything else.
        """
        if lines := self.take("literal lines"):
            return shlex.quote(lines[1])
        if self.take("lines"):
            return self.read_text("end of lines")
        if literal := self.take("literal"):
            return shlex.quote(re.sub(f"({ONE_QUOTE}){ONE_QUOTE}", r"\1", literal[1]))
        if self.take("text"):
            return self.read_text("end of text")
        if self.take_letters("$(", "("):
            return self.read_members(self.read_inner())
        if opened := self.take_letters("@(", "@{"):
            return self.read_members(f'"$({STRANGE} {self.read_inner(")" if opened == "@(" else "}")})"')
        if self.take_letters("{"):
            return self.read_inner("}")
        if variable := self.take("variable"):
            return self.read_members(write_variable(variable[1] or variable[2]))
        if escape := self.take("escape"):
            return shlex.quote(escape[1])
        return None

    def read_text(self, end: str) -> str:
        """
        Text in double quotes, or between @" and "@, where PowerShell fills in variables.
        """
        parts: list[str] = []
        while self.at < len(self.text) and not self.take(end):
            if escape := self.take("escape"):
                parts.append(shlex.quote(ESCAPED.get(escape[1], escape[1])))
            elif self.take_letters("$("):
                parts.append(self.read_inner())
            elif variable := self.take("variable"):
                parts.append(write_variable(variable[1] or variable[2]))
            elif end == "end of text" and self.take("doubled"):
                parts.append(shlex.quote('"'))
            elif plain := self.take("in text"):
                parts.append(shlex.quote(plain[0]))
        return "".join(parts) or "''"


def name_variable(name: str) -> str:
    """
    What a variable of PowerShell is called in sh. There capitals count, and those of Windows itself are all capitals.
    """
    scope, _, own = name.lower().rpartition(":")
    return re.sub(r"\W", "_", own.upper() if scope == "env" or own == "home" else own)


def write_variable(name: str) -> str:
    known = {"true": "True", "false": "False", "null": "", "pwd": "."}
    if name.lower() in known:
        return known[name.lower()]
    if name.lower() in ("_", "?", "^", "$", "psitem", "input", "args"):
        return f'"$({STRANGE})"'
    return f'"${{{name_variable(name)}}}"'


def rename_cmdlet(words: list[str]) -> list[str]:
    """
    A command of PowerShell itself as the one of sh that does the same with text. Any other stays as it is, and so does
    one with a parameter that isn't known.
    """
    name = CMDLETS.get(words[0].lower(), "") if words else ""
    if not name:
        return words
    places: list[str] = []
    values: list[str] = []
    others: list[str] = []
    switches: set[str] = set()
    left = deque(words[1:])
    while left:
        word = left.popleft()
        parameter = IN_POWERSHELL["parameter"].match(word)
        if not parameter:
            others.append(word)
            continue
        every = (*CMDLET_PLACES, *CMDLET_VALUES, *CMDLET_SWITCHES, *NO_TEXT)
        full = next((full for full in every if full.startswith(parameter[1].lower())), "")
        if not full and name != "eval":
            return words
        if word[parameter.end() :]:  # as in -Path:notes.md
            left.appendleft(word[parameter.end() :])
        if full in CMDLET_SWITCHES:
            switches.add(full)
        elif full and left:
            value = left.popleft()
            places += [value] if full in CMDLET_PLACES else []
            values += [value] if full in CMDLET_VALUES else []
    if name in ("save", "add"):
        places = places or others[:1]
        values += others if places != others[:1] else others[1:]
        if not places:
            return words
        arrow = ">>" if name == "add" or "append" in switches else ">"
        return ["echo" if values else "cat", *values, arrow, places[0]]
    if name == "pass on":
        return ["cat"]
    if name == "tee":
        return ["tee", *(["-a"] if "append" in switches else []), *places, *others]
    if name == "pwsh -c":
        return ["pwsh", "-c", *(values + others or ["-"])]
    return [name, *places, *values, *others]
