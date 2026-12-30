# Go on in a new conversation

[Back to the front page](../../README.md)

Your AI helper reads the whole conversation again each time you say something. So a long one uses up your plan, or your money,
faster and faster. When it is nearly full, Claude Code and Codex replace it with a summary by themselves, and you don't choose
what gets lost. A new conversation is small again, but it knows nothing of the old one.

With HomeKeeper, an add-on for your helper, a short note is saved before that happens. Your helper gets it back afterwards, so it
still knows where you were.

**A few words first:**

- **AI helper:** a program such as Claude Code or Codex, which reads and changes the files of your project. Its messages also
  say "agent".
- **Shortened:** replaced with a summary, because the conversation got too long.
- **Handoff:** the short note that one conversation leaves for the next. It holds only what is written nowhere else.
- **Clear:** start again with an empty conversation.
- **Commit:** saving a step in the history of your project, with the program Git.

## What happens by itself

[Install HomeKeeper](install.md), and [set up your project](set-up-a-project.md). The handoff is part of the plan that you say yes
to. If you don't want it, say "without the handoff". From then on:

```mermaid
flowchart TD
    full["The conversation<br/>is getting full"] --> saves["Your helper saves<br/>a handoff"]
    saves --> choice{"What do you do?"}
    choice -- "just go on" --> short["It is shortened"]
    choice -- "type /clear" --> fresh["You start with an<br/>empty conversation"]
    short --> back["Your helper gets<br/>the handoff back"]
    fresh --> back
```

- **It is saved at [75%](settings-and-commands.md#handoffs) of the way** to where the conversation is shortened, and again at 90%
  if there was more work. That also happens in the middle of a long job. You read "Handoff saved."
- **Go on, or type `/clear`** when a piece of work is finished.
- **It costs one or two extra steps** of your helper while the conversation is almost full, twice at most for each shortening.
- **Your helper can ask once if the save may run.** You can allow it there. HomeKeeper changes no permission.

**Wasn't it saved in time?** Then you read that after the shortening, and what to type. An older handoff can be out of date, so
your helper only hears that it is there.

**Full again right after a shortening?** Then you read that this conversation is worn out, once the handoff is saved. The message waits while something runs in the background. In Claude Code, a program that never stops, such as a web
server that your helper started, keeps it away. Codex can't tell what runs, so look for yourself there.

## Save one yourself

You can do this at any moment. You then also see what was never written down.

1. **Type `home-handoff`,** [the way your helper wants it](install.md#type-the-name-of-a-skill).
2. **Read the list.** Your helper saves the handoff first. Then it shows what you decided that isn't written down anywhere, and
   in which file of your project it would put each thing. Say yes, or change it. Without an answer, it stays in the handoff.
3. **Wait for "Safe to clear".** Then type `/clear`, and go on.

**Read that list with care.** An AI makes it, so it can miss something or get it wrong. In our trials, the simplest AI model
sometimes wrote that you had answered a question when you hadn't. How well it does over weeks of real work isn't known yet.

It is safe when the handoff is saved, every changed file is in a commit, and nothing that your helper started is still running.
Otherwise you read "Not safe to clear yet", and why. If you go on with something else first, type `/home-handoff` again.

**Did you type `/clear` too soon?** In Claude Code that deletes nothing. Type `/resume` and choose the old conversation to open
it again. Claude Code keeps it for a number of days. For Codex, nothing is promised here.

## How the new conversation gets it

| When | What happens |
| --- | --- |
| **After `/clear`, or a shortening** | Your helper gets it by itself. After `/clear`, Codex waits for your first message. |
| **In a new window** | You read that a handoff is waiting, and your helper asks if you want it |
| **With all of this off** | Before you clear, your helper tells you what to ask for in the new conversation |

**Nothing comes?** Do [the setup](set-up-a-project.md) again. It looks at what is really switched on, and offers to put back what is
missing. In Codex, also [trust the hooks](set-up-a-project.md#in-codex-trust-the-hooks).

**Is it the wrong one?** Say so, and ask your helper for the list of handoffs. This can happen in a desktop app or an editor, where
HomeKeeper [wasn't tried](about.md#where-it-was-tried).

## What happens to old handoffs

They stay on your computer, and are never saved in a commit. HomeKeeper clears up the old ones, also when all of this is off:

- **A used one** goes after 14 days, or sooner: when the conversation that got it saves one of its own.
- **One that was never used** isn't deleted without a question. After 14 days your helper asks you, and gives it a number, such
  as 1. Type `keep handoff 1` or `let go of handoff 1`, with nothing else in that message. Without an answer it goes after 30
  days, and never less than a week after the question.

**A full clean-up with Git deletes them all,** also those that still wait. The command for that is `git clean -fdx`.

## Which AI helpers it works with

- **Claude Code and Codex:** all of this, except where this page says so. They share the handoffs of a project, so you can save one
  in the first and use it in the second. In Codex, you first have to trust the hooks once, and start it again.
- **Any other AI helper:** you can start `home-handoff`, but nothing on this page comes by itself.
- **You have another tool that passes on a summary?** Then a new conversation can get two. Setup says how to switch each one off, or
  asks if it may keep it quiet where HomeKeeper saves.

**Does a reminder still tell you to type `/home-handoff`?** Then your project was set up before this existed. Do the setup again, and
the automatic handoff takes its place.

## Only if you know your way around commands

Everything above works without this.

- **To see what is really on,** ask your helper to run `python3 .home-keeper/home_keeper.py handoff hooks`, and read what it
  prints. An AI can say that all is on when it isn't.
- **Nothing is saved by itself** when HomeKeeper can't see where a conversation is shortened. Setup then asks you for a number of
  tokens, for [`handoff.shortened_at`](settings-and-commands.md#handoffs):
  - in Claude Code with an older model, such as Opus 4.6, unless you set a window of at most 200,000 tokens
  - when `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` is set, or `body_after_prefix` in Codex
  - when something moves the point that HomeKeeper can't see: an option on the command line, a Codex profile, or what a company
    sets for its computers
- **One thing goes wrong in Codex.** If you open an old conversation with `/resume`, or start one with `/new`, and then type
  `/clear` without a message in between, you get the handoff of the conversation before that.
- **Handoffs are in `.home-keeper/work/`,** in the main folder of the project, also when you work in a worktree, an extra
  folder that Git made. If one can't be saved there, you are told.

## Where to go next

- [What it costs](what-it-costs.md), and [what leaves your computer](what-it-costs.md#what-leaves-your-computer)
- [Let the agent decide](let-the-agent-decide.md), when there is a choice that you can't judge
