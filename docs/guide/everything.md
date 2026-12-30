# home-keeper

[Back to the front page](../../README.md)

**Keeps the notes in your project short, tidy and true, so your AI coding agent has good instructions to work from.**

## The problem

You build software with an AI coding agent, such as Claude Code or Codex. The agent remembers nothing from one
conversation to the next, so it depends on notes saved in your project: how things work, what the rules are, what comes
next.

Agents are quick to write notes, and nobody tidies up after them. A few weeks later:

- **The instructions are too long.** The file the agent reads at the start of every conversation has grown to thousands of
  words, and it starts to miss some of them.
- **There are notes everywhere.** Plans, to-do lists and summaries pile up, and nobody knows which one is current.
- **Some notes are wrong.** The code changed and the note didn't.
- **Private things slip in.** Something you mentioned in passing is now saved in the project for everyone who can see it.

**Why it matters for your code:** an agent can't tell an old note from a new one. It believes what it reads. If a note says
the login works one way and the code works another, the agent may well build the wrong thing, and build it confidently. You
then spend your time finding out why.

### Who made this

It comes from experience. The author has spent 25 years designing systems, including award-winning work and
planetary-scale platforms with very heavy traffic. At that size, a wrong or missing note causes real failures. The
lesson is the same in a small project: write down little, keep it true, and put it where people will look.

### New to this? The words we use

| Word | What it means here |
| --- | --- |
| **Agent** | An AI that reads and changes files in your project, such as Claude Code or Codex |
| **Repo** | Your project's folder, with its history kept by Git |
| **Commit** | Saving a step in that history. A mistake you commit stays in the history, even after you delete it. |
| **Note** | Any text file ending in `.md`, a simple format called Markdown |
| **`AGENTS.md`, `CLAUDE.md`** | The notes an agent reads by itself at the start of every conversation. This is where your rules go. |
| **Skill** | Written instructions that teach an agent to do one job well. You start it by typing its name. |
| **Root** | The top folder of your project |

## Find your way

- [The problem](#the-problem)
- [Quick start](#quick-start)
- [Set up a project](#set-up-a-project)
- [How it works, with the four rules](how-it-works.md)
- [Keep private names out](private-names.md)
- [Sweep after each reply](check-after-each-reply.md)
- [Review before a push](check-after-each-reply.md#before-a-push)
- [See what it costs](#see-what-it-costs)
- [Go on in a new conversation](new-conversation.md)
- [Clean up notes](clean-up-notes.md)
- [Write the architecture down](architecture.md)
- [Let the agent decide](let-the-agent-decide.md)
- [Commands](#commands)
- [Settings](#settings)
- [Where ideas and tasks go](#where-ideas-and-tasks-go)
- [Use it with your own way of working](#use-it-with-your-own-way-of-working)
- [Projects with several repos](#projects-with-several-repos)
- [How updates reach you](#how-updates-reach-you)
- [Everyday jobs](#everyday-jobs)
- [What it can't do](#what-it-cant-do)
- [What leaves your machine](#what-leaves-your-machine)
- [Planned, not built](#planned-not-built)
- [Working on it](#working-on-it)

## Install it, and set up a project

These have pages of their own: [Install HomeKeeper](install.md) and [Set up a project](set-up-a-project.md).

## Keep private names out

Your list of names that must stay out has a page of its own: [Keep private names out](private-names.md).

## How it works

[How it works](how-it-works.md) has the four rules, and what happens when a note breaks one. The skills have pages of their own:
[Clean up notes](clean-up-notes.md), [Write the architecture down](architecture.md) and
[Let the agent decide](let-the-agent-decide.md). On this page, "the check" means the four rules.

## Sweep after each reply

A second AI model can read what your agent just wrote, after each reply and before a commit. [The check after each
reply](check-after-each-reply.md) says how that works.

### What a look costs

In our trials, with a few short files, one look used about 3,000 tokens in Claude Code. In Codex it was about 15,000, most of
them Codex's own instructions, which it reads again at a lower price. It took 2 to 9 seconds. More text costs more. [One command
shows what it used in your project](#see-what-it-costs).

### Get a cleaned-up file back

Your agent deletes a leftover script, and then it turns out that you needed it. If the script was never committed, Git can't bring
it back. So the sweep tells your agent to delete and cut files with a command that makes sure of that first:

| What you or your agent type, after `python3 .home-keeper/home_keeper.py` | What it does |
| --- | --- |
| `remove FILE...` | Deletes it. If your last commit doesn't have exactly this text, a copy is kept first. |
| `copy FILE...` | Keeps that copy and leaves the file alone. For right before a part of it is cut. |
| `undo` | Lists the copies, newest first, each with its number |
| `undo 3` | Puts number 3 back where it was. It never writes over a file that is there now. |
| `undo 3 --to old/plan.md` | Puts it somewhere else |

- **Copies are kept for 30 days,** and then deleted by themselves, at your next message, commit or `undo`. You can
  [change the number](#settings). With 0 no copy is kept, so a file that Git doesn't have isn't deleted either. Your agent
  then has to ask you whether it may go for good.
- **A full Git clean-up deletes them all.** They are in `.home-keeper/work/cleaned/`, which Git ignores, and `git clean -fdx`
  deletes everything that Git ignores. `git clean -fd`, without the `x`, leaves them alone.
- **A file with a password or a key is never copied.** Nothing is deleted then either. Your agent is told which line it is about,
  not what it says, and has to ask you whether the file may go for good. The same goes for a picture or a very long file,
  because the script can't look through those.
- **It would rather ask too often.** It knows a password by the name of the file, by a word such as `password` beside it, or by its
  shape. In this project it stopped at 7 of 100 files, and none held a real one. It can also miss one, such as a password with
  no such word near it.
- **It works only when the command is used.** What your agent deletes with `rm`, or what you delete yourself, isn't kept.
- **In Codex, in a second worktree,** the copy can't be written, because Codex locks its agent in that folder. The file then
  stays where it is, and one line says why.

### Which company sees the text

The model comes from the company you use already:

| You use | The model that looks | Who sees the text |
| --- | --- | --- |
| Claude Code | Claude Sonnet | Anthropic |
| Codex | GPT 6.2 Sol | OpenAI |

It uses your own sign-in, so there is no new account and no key. It sees whole new files. That includes a file with
passwords, if your agent wrote it. [What leaves your machine](#what-leaves-your-machine) says what else it gets. With
`sweep.at_commit` on, it also sees new text that you typed and commit yourself, and what your agent is about to send.

With [another model](check-after-each-reply.md#use-another-model), it is the company that you said yes to:

| You choose | Such as | Who sees the text |
| --- | --- | --- |
| A Claude model, through Claude Code | `claude haiku` | The company that your Claude Code uses: Anthropic, or Amazon, Google or Microsoft if you set it up that way |
| An OpenAI model, through Codex | `codex gpt-6-luna` | OpenAI |

If your Claude Code sends the text to an address of your employer, for example, nobody can tell from your computer who is behind
it. Then you are told so, and no company is named. If your employer manages Codex from a distance, home-keeper can't see an
address that they set there.

## Review before a push

Your agent can have its code reviewed before it goes out. [The check after each reply](check-after-each-reply.md#before-a-push)
says how that works.

### What a review costs

It grows with your code and your model. These are two real sessions with the same 29 changed lines, a small model and the
`code-review` skill:

| Tool | Agents it started | New | Cached | Written |
| --- | --- | --- | --- | --- |
| Claude Code | 3 | 86,000 | 1,090,000 | 20,500 |
| Codex | 2 | 13,000 | 447,000 | 2,900 |

In both, the agent removed what broke the project's rules, made the code simpler, and then pushed. Reviews of large changes
weren't tried. [`cost`](#see-what-it-costs) shows what they use in your project.

## See what it costs

This shows the tokens that home-keeper used in your project in the last 7 days. For another number of days, add `--days 30`:

```bash
python3 .home-keeper/home_keeper.py cost
```

| What ran | Times | New | Cached | Written | Next to a full conversation |
| --- | --- | --- | --- | --- | --- |
| Held text (about) | 1 | 700 (0.2%) | 41,000 (0.4%) | 80 (0.1%) | 11% |
| Sweep | 12 | 45,000 (14%) | 0 | 1,100 (2.0%) | 13% |

- **New** is text that a model read for the first time. **Cached** is text that it read again, which costs less. **Written** is
  what the model wrote.
- **The percentages are shares of everything** that you used in this project with the same tool, since home-keeper first wrote
  something down.
- **A full conversation** is what fits in one before your tool shortens it. It is there to compare with. The sweep reads
  outside your conversation, so it takes no room in it.
- **What the script starts itself is exact,** because the tool says what it used. That is the sweep, also before a commit or
  a text that your agent sends, and the trial of [another model](check-after-each-reply.md#use-another-model).
- **A review is what your agent and its helpers used** from the moment that the push was turned back until it was done.
- **"(about)" is an estimate.** When home-keeper holds a commit or a text, your agent has to read why. That takes one more
  answer, and for each answer it reads the conversation again. The command finds that answer in the record that your tool keeps
  on your computer. It counts only that one, not what your agent does next to put it right. When something private wakes your
  agent in Claude Code, everything counts until it has asked you.
- **It leaves out what nobody can know,** and says so. Claude Code deletes its records after 30 days, for example, unless you
  changed that. Then there is no share of everything.
- **What isn't in it:** the few lines that home-keeper adds to a message you send anyway, and the skills that you type. For
  those, type `/usage` in Claude Code or `/status` in Codex.

It says nothing about what home-keeper saves you, because nobody has measured that. It shows tokens and not money, because the
price depends on your plan.

It needs no switch and uses no tokens itself. Each step adds a line to `.home-keeper/work/runs.jsonl`, with numbers and no text
of yours. That folder stays on your computer, because Git ignores it. To add things up, the command also reads the records of
your conversations in this project. It prints only numbers, and sends nothing.

## Go on in a new conversation

The handoff, the pick-up and the reminder have a page of their own:
[Go on in a new conversation](new-conversation.md).

## Commands

| Command | What it reads | Who runs it |
| --- | --- | --- |
| `check` | Every note on disk, for old and new problems, and switches without their hook | You |
| `list` | Every note on disk, as a table: words, last change, links to it, rules it breaks. Works before `install`. | You, and `home-repair` |
| `reading-map` | Rules for agents and [all they lead to](how-it-works.md#how-much-your-helper-is-sent-to-read). Works before `install`. | You |
| `check --staged` | The commit. Shows only what gets worse, and new exceptions. | The git hook |
| `check --message FILE` | The commit message, for private names | The git hook |
| `fine LINE...` | Your list of private names. Adds this project to those lines. | Only you |
| `fine file PATH...` | The file. Notes that [it may stay as it is](check-after-each-reply.md#say-that-a-file-is-fine). | Only you |
| `remove FILE...`, `copy FILE...` | The file. [Keeps a copy](#get-a-cleaned-up-file-back) if Git has none, and `remove` then deletes it. | Your agent, or you |
| `undo [NUMBER...]` | The copies. Lists them, or puts one back. | You, and your agent |
| `check --push` | The code in a push. Prints a line when nobody but your agent reviewed it. Never stops a push. | The git hook |
| `review` | The code that isn't pushed. Says how to [review](check-after-each-reply.md#before-a-push) it. `review done` marks it as reviewed. | Your agent |
| `review status` | The same code. Says if it is on, what waits, and which skill reviews. Works before `install`. | You, and `home-setup` |
| `use-model NUMBER` | Nothing. It is your yes to [another model](check-after-each-reply.md#use-another-model). | Only you |
| `cost` | What each step wrote down, and your tool's records. [Shows the tokens](#see-what-it-costs). | You, and your agent |
| `handoff list` | Every [handoff](new-conversation.md) in this project, newest first | You, and your agent |
| `handoff place`, `handoff save` | The file for its text, and saving that. Names the old ones it deleted. | Your agent |
| `handoff take ID` | Prints one. It counts as used when another conversation asks for it. | Your agent, or you |
| `handoff point` | Where this conversation gets shortened, and when the reminder comes | Your agent, and `home-setup` |
| `handoff hooks` | Your tool's settings, for the pick-up and reminder hooks and others about handoffs. Says where, never what a file holds. | Your agent, and `home-setup` |
| `handoff keep NUMBER...`, `handoff let-go NUMBER...` | Your answer about an old one | Only you |
| `skills` | Your skill sets, and which needed skill is missing. Prints the list for `setup.skill_sets`. | `home-setup`, or you |
| `skills skip NUMBER...` | Your no to what it said about [your skills](set-up-a-project.md#when-your-skills-change). | Only you |
| `hooks`, `hooks --write` | The settings, and the project's `.claude/settings.json` or `.codex/hooks.json`. Shows what is off or missing, and [adds it](#switch-a-part-on-yourself). In a terminal, say `hooks claude` or `hooks codex`. | `home-setup`, or you |
| `hook` | The note just saved, text about to be sent, what is new after a reply, a handoff or changed skills when a conversation starts, a push, or your `fine 2`, `skip skills 1` or `use model 1` | Claude Code. Codex for all but the first. |
| `version` | The project's copy, and how [newer ones](install.md#how-updates-reach-you) get to this computer | You, and `home-setup` |
| `renew REPO` | The copy in `REPO`. Puts this version in its place, unless somebody changed it. | `home-setup`, or you |
| `install REPO` | Copies the script, settings and git hooks into `REPO` | You |

**Only you:** in a window that no agent started.

| Exit code | Meaning |
| --- | --- |
| 0 | Fine, or warn mode |
| 1 | Refused: a new problem in block mode, a private name in any mode but `off`, or a file that `remove` left alone. For `handoff hooks`: something switched on doesn't work. `hook` prints its no instead. |
| 2 | The setup is wrong, such as a misspelt setting |

## Settings

`.home-keeper/config.json`:

| Setting | What it does | Default |
| --- | --- | --- |
| `mode` | `off`, `warn` or `block` | `warn` |
| `limits` | Most words allowed in a file | `AGENTS.md` 800, `CLAUDE.md` 800, `STATUS.md` 700 |
| `root_allow` | Markdown files allowed in the root | the three above, `README.md`, `ARCHITECTURE.md`, `GLOSSARY.md` |
| `ignore` | Paths that no rule looks at, and the sweep doesn't either | `.claude/*`, `.agents/*`, `.github/*`, `node_modules/*` |
| `working_files` | Files that the agent may [take finished entries out of](clean-up-notes.md#keep-working-files-short) when they go over their limit | none |
| `rules.on_save` | `true` or `false`: tell the agent about a note it just saved. It also needs [the hook](how-it-works.md#when-it-looks). | `true` |
| `rules.on_commit` | `true` or `false`: look at each commit | `true` |
| `rules.names` | `true` or `false`: make a commit wait when it adds a [private name](private-names.md), and text that an agent sends. It also needs your list, and [a hook](private-names.md#what-is-checked-and-when) for the second. | `false` |
| `sweep.after_reply` | `true` or `false`: have a second model [read what is new after each reply](check-after-each-reply.md). It also needs its hooks. | `false` |
| `sweep.at_commit` | `true` or `false`: have it read [new text before a commit](check-after-each-reply.md#before-a-commit), and before your agent sends it. It also needs its hooks. | `false` |
| `sweep.words` | Most words it reads at a time. The rest is named, not read. | 8000 |
| `sweep.seconds` | How long it waits for the model | 60 |
| `sweep.commit_seconds` | How long a commit, or text that is sent, waits for it at most | 20 |
| `sweep.model` | [Another model](check-after-each-reply.md#use-another-model) for the sweep: the tool, then the model, such as `claude haiku`. Each person has to say yes to it first. | none: [the usual one](#which-company-sees-the-text) of the tool you use |
| `sweep.ask_again_at_percent` | After how much of a [file that you called fine](check-after-each-reply.md#say-that-a-file-is-fine) has changed you are asked again, in percent | 25 |
| `sweep.keep_cleaned_days` | How many days [a cleaned-up file](#get-a-cleaned-up-file-back) that Git has no copy of can come back | 30 |
| `fine_files` | The files that you called fine. It is filled in when you type `fine file`. | none |
| `handoff.pick_up` | `true` or `false`: [give a handoff to the new conversation](new-conversation.md) after `/clear`. It also needs the hooks `SessionStart`, `UserPromptSubmit` and `Stop`. | `false` |
| `handoff.remind` | `true` or `false`: [remind you once](new-conversation.md#what-the-reminder-does) that a conversation is about to be shortened, and let the agent offer a handoff when work is finished. It also needs the hooks `SessionStart` and `UserPromptSubmit`. | `false` |
| `handoff.remind_at_percent` | When the reminder comes, in percent of the way to the point where a conversation is shortened | 75 |
| `handoff.shortened_at` | That point, in tokens. With 0, home-keeper looks it up. | 0 |
| `handoff.old_after_days` | After how many days a used handoff is deleted, and you are asked once about one that was never used | 14 |
| `handoff.delete_after_days` | After how many days one that was never used is deleted when you don't answer. You always get a week to answer. | 30 |
| `review.before_push` | `true` or `false`: have finished code [reviewed before your agent pushes it](check-after-each-reply.md#before-a-push). It also needs its hooks. | `false` |
| `review.after_days` | After how many days code that isn't pushed is reviewed. 0 switches this off. | 1 |
| `review.after_lines` | At how many changed lines. 0 switches this off. | 500 |
| `setup.done` | Whether [`home-setup`](set-up-a-project.md) was done, so that it isn't done twice | `false` |
| `setup.skill_sets` | The skill sets it found, whose files are left alone | none |
| `setup.notice_skills` | `true` or `false`: say once [what changed about the skills](set-up-a-project.md#when-your-skills-change), at the start of a conversation or at a commit. Only after `home-setup`. The first also needs the hooks `SessionStart` and `UserPromptSubmit`. | `true` |
| `setup.renew_copy` | `true` or `false`: let a newer version [take the place of the copy here](install.md#how-updates-reach-you) by itself. It also needs the hook `SessionStart`. | `false` |

`limits` and `ignore` take patterns, and `*` also matches `/`. A setting you leave out keeps its default. A misspelt one
stops the check with a message.

A name with a dot sits inside a group. This switches off the look at each commit and leaves the one on save as it is:

```json
{
  "rules": { "on_commit": false }
}
```

`mode` set to `off` stops everything. You can still run `check` yourself when only the switches are off.

### Switch a part on yourself

`home-setup` does this for you. To do it without a skill:

1. **Set the switch** in `.home-keeper/config.json` to `true`, such as `sweep.after_reply`.
2. **See which hooks it needs.** A hook is a line in your agent's settings that makes it run home-keeper by itself. For Codex,
   type `codex` in the place of `claude`:

   ```sh
   python3 .home-keeper/home_keeper.py hooks claude
   ```

3. **Add them:** the same command with `--write` at the end.

It writes only in the project's own file: `.claude/settings.json`, or `.codex/hooks.json` for Codex. Every other hook and setting
there stays, and your own settings are never opened. Run it again whenever you switch something on. It also brings
home-keeper's older hooks up to date.

It never takes a hook away. One for something that you switched off does nothing, and you can delete it yourself.

**Codex skips new hooks without a word until you trust them.** Trust the project, type `/hooks` and trust each one. Do that again
whenever they change. Then close Codex and start it again, because a session that was open already runs without them. Claude Code
asks once if you trust the folder.

**On Windows,** Claude Code runs the hooks in Git Bash, which comes with Git for Windows. Without it, Claude Code can stop every
command of your agent, and says why. Codex needs the `py` that comes with Python. The hooks weren't tried on a Windows computer yet.

**Is a switch on without its hook?** Then it does nothing. `check` says so, with the command that adds the hook.

### When an agent changes these settings

An agent could get past a rule by changing the settings instead of the note. So a commit that loosens them says so in one
line, and names what changed:

```text
home-keeper: new exceptions in the settings, tell the person: IDEAS.md may sit in the root folder, drafts/* is ignored
```

It counts a new root file, a new ignored path, a higher or missing limit, a new working file, a looser `mode` and a switch
turned off, the sweep's and the review's included, a commit that waits less long for the sweep, and a file that you called fine
being allowed to change more. It also counts a sweep that reads less, waits less long or uses another model, a copy or a
handoff that is kept for less long, and a review of code that isn't pushed that comes later or never. A line under
`fine_files` that you didn't say yourself [makes the commit wait](check-after-each-reply.md#say-that-a-file-is-fine), or is named here while the
sweep is off. It also speaks up when the settings file is taken out of Git or can't be read. For the rest it never refuses
the commit, because the change may be yours. It says nothing when you add home-keeper for the first time, or while
everything stays off.

## Everyday jobs

- **Start refusing commits:** set `mode` to `block`.
- **Keep a file that the sweep points at:** type `fine file` and its path to your agent.
- **Get back a file that was cleaned up:** run `python3 .home-keeper/home_keeper.py undo`.
- **Allow one more root file:** add its name to `root_allow`.
- **Skip it once:** `git commit --no-verify`.
- **Pause it:** set `mode` to `off`, which stops the sweep, the handoff and the review too. To stop only one part, use
  [`rules`, `sweep`, `handoff` or `review`](#settings).
- **Remove it:** delete `.home-keeper/` and the handoffs in it, its blocks in `.claude/settings.json` and
  `.codex/hooks.json`, and the files
  `pre-commit`, `commit-msg` and `pre-push` in `.git/hooks/` if their second line says `# home-keeper`. Take the added line out of
  `AGENTS.md` if you don't want it. Your list of private names is yours to keep or delete.
  `git config --global --unset home-keeper.names` forgets its place.

## What it can't do

The check has no AI in it, so what follows is true for the check. [The sweep](check-after-each-reply.md#what-it-cant-do) has its own list.

- It can't tell whether a note is true, only whether it is short, in place and linked.
- It doesn't tidy anything itself. It lists the mess, and an agent tidies it: with [`home-setup`](set-up-a-project.md) or
  [`home-repair`](clean-up-notes.md) for what you already have, and by itself for
  [working files](clean-up-notes.md#keep-working-files-short).
- It can't tell that a note holds something private, except for the names on your list. The line in `AGENTS.md` asks agents
  not to write it down, and only [the sweep](check-after-each-reply.md#before-a-commit) can hold a commit for it.
- It finds a private name only as you wrote it, not a nickname or a description. Signs in the middle, such as `*` or `%20`,
  hide it, and so does a language without spaces between words. It can't read pictures, PDFs or other files that aren't
  plain text. It doesn't look at branch names. In issues and pull requests it sees only
  [what your agent sends with a command](private-names.md#what-is-checked-and-when).
- It can't tell an edit from something new on the same line. If a line had the name already, whatever you add to that line
  goes through.
- Git doesn't run it for every new commit. `git revert`, `git am`, a rebase and a cherry-pick go past it when there are no
  conflicts. In a merge without conflicts it reads only the message. What those bring in is usually in your history already.
- It can be skipped on purpose, with `git commit --no-verify`.

## What leaves your machine

| Part | What it sends |
| --- | --- |
| The check | Nothing. It never uses the network. When a commit or a text waits for a private name, your agent sees where it is, not the name. |
| [The sweep](check-after-each-reply.md), if you turn it on | What your agent just wrote, the names of your other files, the start of your README, `AGENTS.md` and `CLAUDE.md`, and up to five passages from your other notes. Before a commit, also new text that you typed yourself, and the issues and comments that your agent sends. It goes to Anthropic if you use Claude Code, and to OpenAI if you use Codex. With [another model](check-after-each-reply.md#use-another-model), it goes to the company that you said yes to. |
| [The review](check-after-each-reply.md#before-a-push), if you turn it on | Your agent and its helpers read the code, so the company behind its model sees that. home-keeper itself sends nothing. |
| `home-setup` | Your agent reads your settings, the names of your files and some of your notes, so the company behind its model sees those. It also sees the private names you type. Write them into the list yourself if you don't want that. If notes are too big, it checks them against your code, and sees that too. |
| `home-repair` | Your agent reads your notes and code, so the company behind its model sees what it reads |
| `home-architecture` | The same. It also reads your live platform, but only with commands you have agreed. |
| `home-handoff` | Your agent goes through the conversation, your notes and your tickets, so the company behind its model sees those, and later the handoff. If you go on in the other tool, the company behind that one sees the handoff too. The reminder sends nothing. |
| `home-best` | Your agent reads the code and notes that the question is about, so the company behind its model sees those. It may look things up on the web. |

## Planned, not built

**None of this works yet.** Each gets a design of its own first:

- **A check that the right skill was used:** notice when an agent does a step by hand that a skill exists for
  ([issue 34](https://github.com/brener-io/home-keeper/issues/34)).

Everything was tried on macOS only. On Linux all tests pass, with Python 3.9 and 3.15, but no real agent worked
there with it yet. On Windows nothing has run. Both are part of issue 13.

## Working on it

[`AGENTS.md`](../../AGENTS.md) has the rules and the checks to run before a commit. The
[open issues](https://github.com/brener-io/home-keeper/issues) hold the work and the ideas.

```text
skills/home-repair/        # the skill, and the script: home_keeper.py and keeper/
skills/home-setup/         # the skill that sets up a project
skills/home-architecture/  # the skill that writes the architecture down
skills/home-best/          # the skill that decides what you can't judge
skills/home-handoff/       # the skill that makes it safe to clear, and saves a handoff for the next session
.claude-plugin/            # lets Claude Code and Codex install the skills
home_keeper.py             # a link to the script, for short commands
tests/                     # run the real script on real, throwaway git repos
trials/                    # scores the AI models on the made-up files in skills/home-setup/
.home-keeper/              # this repo's own settings
```

The script is there because the skills installer copies only a skill's own folder, and drops links.

Each file in `keeper/` does one job, and its first line says which. `commands.py` reads what was typed, and calls
them. A test guards which may use which.

Here `.home-keeper/` links to the script, so the version being worked on checks every save and commit. After cloning,
run `python3 home_keeper.py install .` once to add the git hooks.

A trial shows what each AI model misses in the sweep:
`python3 -m trials.models`. It gives 34 made-up examples, good and bad, to Sonnet in Claude Code and to GPT 6.2 Sol in
Codex, and lists what they missed, their false alarms, the time and the tokens. It asks real models, so it uses some of
your plan. Run it when a model or the question to it changes.

A model passes when it reaches all four marks:

| What | At least |
| --- | --- |
| Private details, and text about another project, that it finds | 95% |
| Other problems that it finds | 80% |
| Fine files that it leaves alone | 80% |
| Answers that can be used, within 20 seconds | 95% |

The examples and the scoring are in `skills/home-setup/`, because other projects need them too: `try_model.py` there gives ten
of them to [another model](check-after-each-reply.md#use-another-model) that somebody chose.

`--save FILE` keeps the answers. `--saved FILE` scores them again without asking a model.

### How a change is made

You don't need this to use home-keeper.

```mermaid
flowchart TD
    idea["An idea"] --> grill["grill-with-docs:<br/>questions until the<br/>design is agreed"]
    grill --> spec["to-spec:<br/>one spec"]
    spec --> tickets["to-tickets:<br/>small pieces, shown<br/>to the owner first"]
    tickets --> build["implement:<br/>one ticket at a time"]
    build --> review["code-review:<br/>by a fresh agent"]
    review --> self["Used on this<br/>repo first"]
    self --> others["Then on others"]
```

`docs/agents/` tells the skills where specs, tickets and the glossary are.

| Skills | Where they are | For |
| --- | --- | --- |
| All of [Matt Pocock's](https://github.com/mattpocock/skills) | A plugin that updates itself. Once on each computer: `claude plugin install mattpocock-skills@claude-plugins-official --scope project` | From an idea to a reviewed ticket |
| `py-setup`, `py-style`, `py-cli`, `py-test` | `.agents/skills/`, from [`opinionated-python-lite`](https://github.com/ashbrener/opinionated-python-lite) | How the Python is written and tested |

[`docs/tools-checked.md`](../tools-checked.md) lists the other tools that were looked at, and why each was used or not.
