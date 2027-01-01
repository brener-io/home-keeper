"""
The command line: reads what was asked, and calls the module that does it.
"""

from __future__ import annotations

import argparse
import datetime
import io
import os
import shutil
import sys
from pathlib import Path

from keeper.abilities.in_setup import show_new
from keeper.abilities.unasked import NEW_ABILITIES
from keeper.agent import TOOLS
from keeper.agent_hooks.handoff import show_hooks
from keeper.agent_hooks.quiet_script import make_quiet, show_quiet, undo_quiet
from keeper.agent_hooks.write import run_hooks
from keeper.check import check, check_commit, check_message_of_commit, list_notes
from keeper.copies.about import show_version
from keeper.copies.install import INTO_OWN_HOOKS, install
from keeper.copies.renew import YES_TO_CHANGED, renew
from keeper.errors import SetupError
from keeper.git import find_root, refuse_when_sent_elsewhere
from keeper.handoffs.old import answer_in_terminal
from keeper.handoffs.reminder import show_point
from keeper.handoffs.save_and_give import list_handoffs, save_from_place, save_handoff, show_place, take_handoff
from keeper.hook import hook
from keeper.model_use.cost import DAYS_OF_COST, read_days, show_cost
from keeper.model_use.yes import use_model_in_terminal
from keeper.note_files.cleanup import clean_up, undo
from keeper.note_files.reading_map import show_reading_map
from keeper.privacy.answers import say_fine_in_terminal
from keeper.privacy.background import read_for_a_commit
from keeper.privacy.yes import FILE, FINDING
from keeper.removal.take_out import uninstall
from keeper.reviews.before_push import look_at_push_by_hand, run_review
from keeper.skills import ABOUT_SKILLS, show_skills
from keeper.try_outs.compare import compare_try_out
from keeper.try_outs.keep import keep_try_out
from keeper.try_outs.make import remove_try_out, start_try_out
from keeper.try_outs.plan import plan_try_out
from keeper.try_outs.result import show_result
from keeper.try_outs.send import LONGEST, delete_sent_copy, send_starting_point
from keeper.try_outs.view import show_try_out
from keeper.turn_down import take_no_in_terminal

HELP = """
home-keeper: stops a repo's markdown and agent files from bloating, and keeps private names out of commits
and out of what agents send to a Git server.

  home_keeper.py check             everything on disk, old problems included
  home_keeper.py list              every note: size, last change, links to it, rules it breaks
  home_keeper.py reading-map       how much an agent can be sent to read from the rules for agents, the biggest first
  home_keeper.py check --staged    only what this commit makes worse, and new exceptions (git pre-commit)
  home_keeper.py check --message FILE   private names in a commit message (git commit-msg)
  home_keeper.py fine LINE...      the names on these lines of the person's list are fine here (never for an agent)
  home_keeper.py fine finding NUMBER...  what the sweep found isn't private, or may be here (never for an agent)
  home_keeper.py fine file PATH... the person wants these files as they are, so the sweep leaves them alone until they
                                   change a lot (never for an agent)
  home_keeper.py remove FILE...    delete a file that is cleaned up. Without a copy in git, one is kept for 30 days
  home_keeper.py copy FILE...      keep that copy before a part of the file is cut
  home_keeper.py undo [NUMBER...]  the copies, or put one back
  home_keeper.py hook              what an agent's tool tells: a file it just saved (PostToolUse), a command it is
                                   about to run (PreToolUse, for private names), the person's next message
                                   (UserPromptSubmit, for their "fine 2", "skip skills 1", "skip new 1" or "use model
                                   1", the sweep, the handoff, the reminder to make one and a review that they start),
                                   the end of a reply (Stop, for the sweep and the handoff), and a session that starts
                                   (SessionStart, for a newer copy, the handoff, the offer to make one, what changed
                                   about the skills, what a newer version can do, and code that nobody reviewed)
  home_keeper.py hook --wake       the same for a Stop hook that can wake the agent, for what may be private
  home_keeper.py hook --save       for a second hook on Stop and on PostToolUse, which the agent waits for: it asks the
                                   agent to save a handoff when the session is nearly full, and once more at 90%
  home_keeper.py read              used by itself: a model reads what a commit waits for, also when it stops waiting
  home_keeper.py handoff place     the file in which an agent writes the text of a handoff
  home_keeper.py handoff save      keep the text on standard input for the next session, its subject on the first line.
                                   With --from-place, the text is the one in that file
  home_keeper.py handoff list      every handoff here, newest first
  home_keeper.py handoff take ID   print one. A new session that takes it uses it up; just reading it does not
  home_keeper.py handoff point     where this session gets shortened, and when a handoff is saved before that
  home_keeper.py handoff hooks     whether the handoff has the hooks that it needs, and what each
                                   other hook about a handoff does (never a line of what it holds)
  home_keeper.py handoff quiet NUMBER   the lines that keep the script of that old hook quiet where home-keeper
                                   saves. --apply CODE puts them in after a yes, and --undo FILE takes them out
  home_keeper.py handoff keep NUMBER...    keep one that home-keeper asked about (never for an agent)
  home_keeper.py handoff let-go NUMBER...  delete one that home-keeper asked about (never for an agent)
  home_keeper.py skills            which skill sets are here, and which skill that an installed one needs isn't
  home_keeper.py skills skip NUMBER...     leave alone what it said about these (never for an agent)
  home_keeper.py new               what a newer version can do for this project and nobody answered yet, the new
                                   switches, and what was turned down
  home_keeper.py new skip NUMBER...  ask nobody on this project again about what a newer version can do (never for an
                                   agent)
  home_keeper.py review            how to review the code that waits, for the agent. With "done" it is marked as
                                   reviewed, and "status" only says what waits and which skill would review it
  home_keeper.py check --push      one line when code goes out that nobody reviewed (git pre-push, never refuses)
  home_keeper.py use-model NUMBER  the other model that home-keeper asked about may be used (never for an agent)
  home_keeper.py cost              the tokens that home-keeper used here in the last 7 days, or in the last --days N
  home_keeper.py hooks [TOOL]      which hooks the switches need in the project's file for claude or codex, and which
                                   are missing. With --write it adds those, and leaves everything else as it is
  home_keeper.py version           which version this is, and whether the copy in this project is older or was changed,
                                   and how newer ones get to this computer
  home_keeper.py renew REPO        put this version in the place of the older copy in REPO, and change nothing else.
                                   One that somebody changed stays, unless --replace-changed says otherwise
  home_keeper.py install REPO      set REPO up: a copy, or a newer one, the first settings and Git's hooks. With
                                   --without-hooks it touches no hook. --into-own-hooks NAME... is for after a yes
                                   to each: its line also goes into these hooks that somebody else wrote
  home_keeper.py uninstall         what goes when home-keeper is taken out of this project. Show the person that list
                                   first: --apply is for after their yes to it, and --lose-changes for after a yes
                                   to losing what is nowhere else. It never commits, and skills stay. After a kept
                                   try-out, --old-notes puts the notes from before it back too, for a yes to that
  home_keeper.py try-out           how far the try-out is, and the command that goes on from there. A try-out is
                                   home-keeper in a separate folder, before you decide
  home_keeper.py try-out plan FILE
                                   draw what one would do, from a plan that an agent wrote, and make nothing. It is
                                   refused when it doesn't fit the notes. With --all every note is on it
  home_keeper.py try-out start     start one. Your own folder, your branch and the hooks stay as they are. With
                                   --plan FILE the plan is kept in its folder, for who goes on with it later
  home_keeper.py try-out result    draw what it made of the notes, on one screen. With --all every note is on it
  home_keeper.py try-out compare   what it made of the notes, in numbers: how much agents are sent to read before and
                                   after, and the notes that changed most. With --all every one of them, and more
  home_keeper.py try-out keep      what of it can be kept, and how far that is. With --apply it is made ready for your
                                   branch, together with your newest commits. --except NUMBER... leaves those out
  home_keeper.py try-out send      what it means when the starting point goes to the Git server too. With --apply it
                                   goes there, and with --delete it goes away there
  home_keeper.py try-out remove    what goes when it is removed. With --apply it goes, and --lose-changes is for what
                                   is nowhere else. With --all no list is cut, here and without "remove"

Every rule compares with the last commit: a problem that was already there is
listed but never refused, unless it gets worse. Needs Python 3.9 and git.
"""


def run_handoff(root: Path, args: argparse.Namespace) -> int:
    if args.do == "save":
        return (
            save_from_place(root, os.environ) if args.from_place else save_handoff(root, sys.stdin.read(), os.environ)
        )
    if args.do == "place":
        return show_place(root, os.environ)
    if args.do == "point":
        return show_point(root, os.environ)
    if args.do == "hooks":
        return show_hooks(root, os.environ)
    if args.do == "quiet":
        if args.undo:
            return undo_quiet(args.undo)
        return make_quiet(root, args.apply, os.environ) if args.apply else show_quiet(root, args.number, os.environ)
    if args.do in ("keep", "let-go"):
        return answer_in_terminal(root, args.number, args.do == "keep", os.environ)
    return take_handoff(root, args.session, os.environ) if args.do == "take" else list_handoffs(root)


def run_try_out(root: Path, args: argparse.Namespace) -> int:
    refuse_when_sent_elsewhere(os.environ)
    if args.do == "start":
        return start_try_out(root, datetime.date.today(), args.plan)
    if args.do == "plan":
        return plan_try_out(root, args.file, args.all, shutil.get_terminal_size().columns)
    if args.do == "result":
        return show_result(root, args.all, shutil.get_terminal_size().columns)
    if args.do == "keep":
        return keep_try_out(root, args.apply, args.leaves_out)
    if args.do == "send":
        if args.delete:
            return delete_sent_copy(root, args.apply, args.seconds)
        return send_starting_point(root, args.apply, args.without_names, args.seconds)
    if args.do == "remove":
        return remove_try_out(root, args.apply, args.lose_changes, args.all)
    if args.do == "compare":
        return compare_try_out(root, args.all)
    return show_try_out(root, args.all)


def talk_in_utf_8() -> None:
    """
    The tools send UTF-8, some with a byte order mark, and read it too. Python on Windows would take another encoding.
    """
    if isinstance(sys.stdin, io.TextIOWrapper):
        sys.stdin.reconfigure(encoding="utf-8-sig", errors="replace")
    for output in (sys.stdout, sys.stderr):
        if isinstance(output, io.TextIOWrapper):
            output.reconfigure(
                encoding="utf-8", errors="backslashreplace"
            )  # a file name can hold bytes that are not text


def run_check(root: Path, args: argparse.Namespace) -> int:
    if args.push:
        return look_at_push_by_hand(root, os.environ)
    if args.message:
        return check_message_of_commit(root, args.message, os.environ)
    return check_commit(root, os.environ) if args.staged else check(root, staged=False)


def main(argv: list[str] | None = None) -> int:
    talk_in_utf_8()
    parser = argparse.ArgumentParser(description=HELP, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    moment = commands.add_parser("check").add_mutually_exclusive_group()
    moment.add_argument("--staged", action="store_true")
    moment.add_argument("--message", type=Path)
    moment.add_argument("--push", action="store_true")
    commands.add_parser("list")
    commands.add_parser("reading-map")
    skills = commands.add_parser("skills").add_subparsers(dest="do")
    skipped = skills.add_parser("skip", help="leave alone what home-keeper said about a skill (never for an agent)")
    skipped.add_argument("number", type=int, nargs="+")
    new = commands.add_parser("new").add_subparsers(dest="do")
    turned_down = new.add_parser("skip", help="nobody here is asked about it again (never for an agent)")
    turned_down.add_argument("number", type=int, nargs="+")
    heard = commands.add_parser("hook")
    heard.add_argument("--wake", action="store_true")
    heard.add_argument("--save", action="store_true")
    fitted = commands.add_parser("hooks")
    fitted.add_argument("tool", nargs="?", choices=TOOLS, help="whose hooks. Without it, those of the agent at work")
    fitted.add_argument("--write", action="store_true", help="write them. Without this, it only shows them")
    commands.add_parser("read")
    fine = commands.add_parser("fine")
    fine.add_argument(
        "number",
        nargs="+",
        help=f"a line of the list of names, or after the word {FINDING} a finding, or after the word {FILE} its path",
    )
    for name in ("remove", "copy"):
        commands.add_parser(name).add_argument("file", nargs="+")
    back = commands.add_parser("undo")
    back.add_argument("number", nargs="*", type=int, help="which to bring back. Without one, they are listed")
    back.add_argument("--to", metavar="PATH", help="where to put it, when something else is in its place now")
    commands.add_parser("use-model").add_argument("number", type=int)
    commands.add_parser("cost").add_argument("--days", type=read_days, default=DAYS_OF_COST)
    commands.add_parser("review").add_argument("do", nargs="?", choices=("done", "status"))
    commands.add_parser("version")
    renewed = commands.add_parser("renew")
    renewed.add_argument("repo")
    renewed.add_argument(YES_TO_CHANGED, action="store_true", dest="replaces_changed", help="only after a yes to that")
    installed = commands.add_parser("install")
    installed.add_argument("repo")
    hooks = installed.add_mutually_exclusive_group()
    hooks.add_argument("--without-hooks", action="store_true", help="copy the script and the settings, and no more")
    hooks.add_argument(
        INTO_OWN_HOOKS,
        dest="into_own",
        metavar="NAME",
        nargs="*",
        help="after a yes to each: also into these hooks that were there",
    )
    taken_out = commands.add_parser("uninstall", help="show what goes when it is taken out, and change nothing")
    tried_out = commands.add_parser("try-out")
    tried_out.add_argument("--all", action="store_true", help="the whole of each list")
    tried = tried_out.add_subparsers(dest="do")
    planned = tried.add_parser("plan", help="draw what a try-out would do, and make nothing")
    planned.add_argument("file", type=Path, help="the plan of the clean-up, as JSON")
    started = tried.add_parser("start", help="make the folder, and set home-keeper up in it")
    started.add_argument("--plan", type=Path, help="the plan that the person said yes to, to keep in that folder")
    resulted = tried.add_parser("result", help="draw what it made of the notes, on one screen")
    compared = tried.add_parser("compare", help="show what it made of the notes, before and after")
    kept = tried.add_parser("keep", help="show what of it can be kept, and change nothing")
    kept.add_argument("--apply", action="store_true", help="do it, only after a yes")
    kept.add_argument(
        "--except", dest="leaves_out", metavar="NUMBER", type=int, nargs="+", default=[], help="leave these out"
    )
    sent = tried.add_parser("send", help="show what it means to send the starting point, and send nothing")
    sent.add_argument("--without-names", action="store_true", help="only when the person says there are no such names")
    sent.add_argument("--delete", action="store_true", help="the copy on the Git server, in place of sending one")
    sent.add_argument("--seconds", type=int, default=LONGEST, help="how long it may take. Without it: %(default)s")
    ended = tried.add_parser("remove", help="show what goes, and remove nothing")
    for one in (planned, resulted, compared, ended):
        one.add_argument("--all", action="store_true", default=argparse.SUPPRESS, help="the whole of each list")
    for one in (sent, ended, taken_out):
        one.add_argument("--apply", action="store_true", help="do it, only after a yes")
    for one in (ended, taken_out):
        one.add_argument("--lose-changes", action="store_true", help="also what is nowhere else, after a yes to that")
    taken_out.add_argument("--all", action="store_true", help="the whole of each list")
    taken_out.add_argument(
        "--old-notes",
        metavar="CHANGED",
        nargs="*",
        help="also put the notes from before a try-out back, after a yes to that. Name the ones here that changed since"
        " and have to come back too, and the new notes of a split that have to go",
    )
    handoffs = commands.add_parser("handoff").add_subparsers(dest="do", required=True)
    handoffs.add_parser("place", help="the file in which an agent writes the text of a handoff")
    saved = handoffs.add_parser("save", help="keep the text on standard input for the next session")
    saved.add_argument("--from-place", action="store_true", help="the text is in the file that handoff place named")
    handoffs.add_parser("list", help="every handoff here, newest first")
    handoffs.add_parser("take", help="print one, which a new session then uses up").add_argument("session")
    handoffs.add_parser("point", help="where this session gets shortened, and when a handoff is saved before that")
    handoffs.add_parser("hooks", help="whether its hooks are there, and which others seem to be about a handoff")
    hushed = handoffs.add_parser("quiet", help="keep an old handoff script quiet where home-keeper saves")
    which = hushed.add_mutually_exclusive_group(required=True)
    which.add_argument("number", type=int, nargs="?", help="of the old hook. It shows the lines, and changes nothing")
    which.add_argument("--apply", metavar="CODE", help="put them in, only after a yes to what was shown")
    which.add_argument("--undo", metavar="FILE", help="take them out of this script again")
    for name, does in (("keep", "keep"), ("let-go", "delete")):
        asked = handoffs.add_parser(name, help=f"{does} one that home-keeper asked about (never for an agent)")
        asked.add_argument("number", type=int, nargs="+")
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            return run_check(find_root("."), args)
        if args.command == "list":
            return list_notes(find_root("."))
        if args.command == "reading-map":
            return show_reading_map(find_root("."))
        if args.command == "skills":
            root = find_root(".")
            if args.do:
                return take_no_in_terminal(root, args.number, os.environ, ABOUT_SKILLS)
            return show_skills(root, os.environ)
        if args.command == "new":
            root = find_root(".")
            if args.do:
                return take_no_in_terminal(root, args.number, os.environ, NEW_ABILITIES)
            return show_new(root, os.environ)
        if args.command == "fine":
            return say_fine_in_terminal(find_root("."), args.number, os.environ)
        if args.command == "use-model":
            return use_model_in_terminal(find_root("."), args.number, os.environ)
        if args.command in ("remove", "copy"):
            return clean_up(find_root("."), args.file, removes=args.command == "remove")
        if args.command == "undo":
            return undo(find_root("."), args.number, args.to)
        if args.command == "hook":
            return hook(args.wake, args.save)
        if args.command == "hooks":
            return run_hooks(find_root("."), args.tool, args.write, os.environ)
        if args.command == "read":
            return read_for_a_commit()
        if args.command == "try-out":
            return run_try_out(find_root("."), args)
        if args.command == "uninstall":
            return uninstall(find_root("."), args.apply, args.lose_changes, args.old_notes, args.all, os.environ)
        if args.command == "cost":
            return show_cost(find_root("."), args.days, os.environ)
        if args.command == "review":
            return run_review(find_root("."), args.do, os.environ)
        if args.command == "handoff":
            return run_handoff(find_root("."), args)
        if args.command == "version":
            return show_version(".", os.environ)
        if args.command == "renew":
            return renew(args.repo, args.replaces_changed)
        return install(args.repo, args.without_hooks, args.into_own)
    except SetupError as problem:
        print(f"home-keeper: {problem}", file=sys.stderr)
        return 2
