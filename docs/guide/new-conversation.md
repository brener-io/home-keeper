# Go on in a new conversation

Your AI helper reads the whole conversation again each time you say something. So a long one uses up your plan, or your money,
faster and faster. When it is nearly full, Claude Code and Codex replace it with a summary by themselves, and you don't choose
what gets lost. A new conversation is small again, but it knows nothing of the old one.

With HomeKeeper, the tool that keeps your project's notes in order, you choose the moment. You see what was never written down,
and the new conversation can get a short note about where you were.

**A few words first:**

- **AI helper:** a program such as Claude Code or Codex, which reads and changes the files of your project. Its messages also
  say "agent".
- **Session:** the same as a conversation. Your helper's messages use this word.
- **Handoff:** the short note that one conversation leaves for the next. It holds only what is written nowhere else.
- **Clear:** start again with an empty conversation.
- **Project:** a folder with files that you and your helper work on, such as an app or a website.
- **Commit:** saving a step in the history of your project. Your helper mostly does that for you, with the program Git.
- **Terminal:** a window for typed commands. You can use Claude Code and Codex in one.

## Before the first time

[Install HomeKeeper](install.md) first. Then start your AI helper in the folder of your project, and type `/home-setup`
where you talk to it. In Codex that is `$home-setup`. It offers two things that go with this page. Both are off until you say
yes, and you can have one without the other:

- **The pick-up:** a new conversation gets the handoff by itself.
- **The reminder:** you read in time that a conversation is getting full.

Doesn't your helper know a command on this page? Then put `home-keeper:` in it, as in `/home-keeper:home-setup` or
`$home-keeper:home-setup`.

## Save a handoff

1. **Type `/home-handoff`,** or `$home-handoff` in Codex.
2. **Read the list.** Your helper saves the handoff first. Then it shows what you decided that isn't written down anywhere, and
   in which file of your project it would put each thing. Say yes, or change it.
3. **Wait for "Safe to clear".** Then type `/clear`, and go on.

```mermaid
flowchart TD
    typed["You type<br/>/home-handoff"] --> list["You see what was<br/>never written down"]
    list -- "you say yes" --> notes["It goes in<br/>your notes"]
    notes --> safe["Safe to clear:<br/>you type /clear"]
    safe --> fresh["You go on in a<br/>new conversation"]
```

No answer to the list? Then it stays in the handoff, for the next conversation.

**Read that list with care.** An AI makes it, so it can miss something or get it wrong. In trials with short, made-up
conversations no decision was missing from it. But the simplest AI model that was tried sometimes wrote that you had answered a
question when you hadn't. How well it does over weeks of real work isn't known yet.

## When it is safe to clear

Your helper says "Safe to clear" when three things are so:

- the handoff is saved
- every changed file is saved in a commit
- no work that your helper started is still going on in the background

Otherwise it says "Not safe to clear yet", and which of the three it is. You can ask it to put that right: to commit the files,
or to wait until the work is done. If you go on with something else first, type `/home-handoff` again before you clear.

**Did you type `/clear` too soon?** In Claude Code that deletes nothing. Type `/resume` and choose the old conversation to open
it again. Claude Code keeps it for a number of days. For Codex, nothing is promised here.

## How the new conversation gets it

| | What happens |
| --- | --- |
| **Pick-up on, after `/clear`** | The new conversation gets the handoff by itself: in Claude Code at once, in Codex with your first message |
| **Pick-up on, in a new window** | You read that a handoff is waiting, and your helper asks if you want it |
| **Pick-up off** | Before you clear, your helper tells you what to ask for in the new conversation |

It uses a little of your plan, because your helper has to read the handoff: at most about four pages.

**Nothing comes after `/clear`?** Type `/home-setup` again. It looks at what is really switched on, tells you what is missing,
and offers to put it back. In Codex, also close the program and start it again after the setup, or nothing comes the first time.

**Is it the wrong one?** Say so, and ask your helper for the list of handoffs. In a desktop app or an editor this can happen
when several conversations are open, because HomeKeeper was tried only in a terminal. So read the subject of the handoff before
you go on.

## What the reminder does

You read one line, together with your own message:

```text
home-keeper: this session is 76% of the way to where it gets shortened. To go on in a new one without losing anything, type /home-handoff
```

- **It comes once,** at 75% of the way to the point where the conversation is replaced with a summary. After that has happened,
  it can come once more.
- **It also lets your helper offer a handoff** when a piece of work is finished. Nothing is made before your yes. The offer
  sometimes comes too early, while a question is still open.
- **It can miss the moment** when one very long job fills the conversation, because it comes only with a message of yours.
- **It can't always know where that point is.** Then it says nothing. Setup tells you when that is so, and asks you how long a
  conversation can get.

The reminder uses no AI. For the offer, your helper reads a few lines at the start of each conversation.

## What happens to old handoffs

They stay on your computer, and are never saved in a commit. HomeKeeper clears up the old ones, also when the pick-up and the
reminder are off:

- **A used one** goes after 14 days, or sooner: when the conversation that got it saves one of its own.
- **One that was never used** isn't deleted without a question. After 14 days your helper asks you, and gives it a number, such
  as 1. Type `keep handoff 1` or `let go of handoff 1`, with nothing else in that message. Without an answer it goes after 30
  days, and never less than a week after the question.

## Which AI helpers it works with

- **Claude Code and Codex:** all of this, tried in a terminal on a Mac. They share the handoffs of a project. If you save one in
  the first and use it in the second, the company behind that one sees the text too.
- **Any other AI helper:** you can start `home-handoff`, but nothing on this page comes by itself. No other one was tried.
- **You have another tool that passes on a summary?** Then a new conversation can get two. Setup tells you when it finds one,
  and leaves it alone. Keep the one you like best.

## Where to go next

- [Keep private names out](private-names.md) of your projects
- [What leaves your computer](what-it-costs.md#what-leaves-your-computer), and to which company it goes
- [Back to the front page](../../README.md)

## Only if you know your way around commands

Everything above works without this.

- **The settings** are `handoff.pick_up` and `handoff.remind`, for everybody on the project. You can [switch them on without
  setup](settings-and-commands.md#switch-a-part-on-yourself), or look at [all settings](settings-and-commands.md#settings).
- **To see what is really on,** ask your helper to run `python3 .home-keeper/home_keeper.py handoff hooks`, and read what it
  prints. An AI can say that all is on when it isn't. In Codex, new hooks work only after you type `/hooks` and trust each one.
- **To see where a conversation gets shortened,** ask it to run `python3 .home-keeper/home_keeper.py handoff point`.
- **The reminder needs your help,** with a number of tokens in `handoff.shortened_at`:
  - in Claude Code with an older model, such as Opus 4.6, unless you set a window of at most 200,000 tokens
  - when `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` is set, or `body_after_prefix` in Codex
  - when something moves the point that HomeKeeper can't see: an option on the command line, a Codex profile, or what a company
    sets for its computers
- **A conversation that is over 75% from its start** gets no reminder. If it is over that right after it was shortened, the line
  says so.
- **One thing goes wrong in Codex.** If you open an old conversation with `/resume`, or start one with `/new`, and then type
  `/clear` without a message in between, you get the handoff of the conversation before that.
- **Handoffs are in `.home-keeper/work/`.** A full clean-up with `git clean -fdx` deletes them all. Without the `x`, it leaves
  them alone.
- **How long Claude Code keeps a cleared conversation** is in its setting `cleanupPeriodDays`.
