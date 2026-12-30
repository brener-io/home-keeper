# Settings and commands

HomeKeeper keeps the notes in a project short and easy to find, and keeps private things out of them. You want to change one
thing about it, such as how long a note may be. Or you see a command and wonder what it does. Nobody remembers all of those.
This page has every one, to look up.

**You don't have to learn any of this.** Setup fills in the settings, and most commands are typed by your AI helper or run by
themselves. You can also ask your AI helper in your own words: "Let `STATUS.md` have 900 words."

- [Commands](#commands): what you, or your AI helper, can type
- [Settings](#settings): what you can change
- [Switch a part on yourself](#switch-a-part-on-yourself)

| Word | What it means here |
| --- | --- |
| **AI helper** | A program with AI that reads and changes the files in your project, such as Claude Code or Codex |
| **Note** | A text file whose name ends in `.md` |
| **Skill** | A text that teaches your AI helper one job, such as setting up HomeKeeper |
| **Rules for your AI helper** | The notes `AGENTS.md` and `CLAUDE.md`, which it reads by itself in every conversation |
| **Git** | The program that keeps the history of your project |
| **Commit** | One saved step in that history |
| **Push** | Sending your commits to the Git server, such as GitHub, where others may see them |
| **Hook** | A line in the project's settings for your AI helper, or a small file for Git, that makes it run HomeKeeper by itself |
| **Sweep** | A second AI model looks at new text, for what doesn't belong or may be private |
| **Handoff** | A short text that one conversation leaves for the next |
| **Ticket** | One piece of work to do, in a list such as GitHub's issues |
| **Token** | A piece of a word. AI counts text in tokens. |

## Commands

You type a command in a terminal, a window for typed commands. On a Mac it is the app Terminal. First go to the folder of
your project: type `cd`, a space and where the folder is, such as `cd ~/my-project`. The `~` is your own home folder. Then put
`python3 .home-keeper/home_keeper.py` in front of what is in the tables:

```sh
python3 .home-keeper/home_keeper.py check
```

On Windows, start with `py -3` in the place of `python3`.

**What is in capitals, you fill in yourself.** `FILE` is the name of a file, and `NUMBER` a number that HomeKeeper gave you.
Three dots mean that you can give more than one. What is between `[` and `]` can be left out.

### Look at your notes

These change nothing. `list`, `reading-map` and `review status` also work in a project that doesn't have HomeKeeper yet,
from a copy that you [downloaded](everything.md#without-a-skill).

| Command | What it does |
| --- | --- |
| `check` | Says which notes are too long, in the wrong place, or that no other note leads to, old problems too. Also says when something is switched on and its hook is missing. |
| `list` | Shows every note: how many words, when it last changed, how many links lead to it, and which rules it breaks |
| `reading-map` | Adds up [how much your AI helper can be sent to read](everything.md#how-much-agents-are-sent-to-read), the biggest first |
| `cost` | Shows the tokens that HomeKeeper used here in the last 7 days. For another number of days: `cost --days 30`. |
| `review status` | Says if the [review before a push](everything.md#review-before-a-push) is on, how much code waits for it, and which skill would do it |

### Try it before you decide

A try-out is the whole setup in a separate folder. Your own folder stays as it is, so you can compare the two.

HomeKeeper isn't in your project yet then. So [download it](everything.md#without-a-skill), and name that place in front:
`python3 ~/home-keeper/home_keeper.py try-out start`.

| Command | What it does |
| --- | --- |
| `try-out` | Says how far the try-out is, and where it is. Long lists are cut, and `--all` shows all of them. |
| `try-out start` | Starts one. What you haven't committed isn't part of it, and is named. |
| `try-out compare` | Shows in numbers what it made of your notes, before and after. With `--all` you see every note. |
| `try-out remove` | Shows what would go, and removes nothing yet. `--all` shows the whole of each list. `--apply` removes it. If something in it exists nowhere else, it stays until you add `--lose-changes` too. |

### Put it in a project, and keep it up to date

`REPO` is the folder of a project. A dot means the folder that you are in.

| Command | What it does |
| --- | --- |
| `install REPO` | Copies HomeKeeper into the project, with its first settings and Git's hooks. It also adds one line to the rules for your AI helper: leave private details out, if that fits. With `--without-hooks` it adds no hook. |
| `hooks claude`, `hooks codex` | Shows which hooks Claude Code or Codex still needs for what you switched on |
| `hooks` | The same, when your AI helper types it: then it knows which one it is. With `--write` at the end, each of these three [adds the hooks](#switch-a-part-on-yourself). |
| `skills` | Says which sets of skills are here, and which skill is missing that another one needs |
| `version` | Says which version you have, and [how newer ones reach you](everything.md#how-updates-reach-you) |
| `renew REPO` | Puts this version in the place of an older copy, and changes nothing else. A copy that somebody changed stays, unless you add `--replace-changed`. |

### Give your answer

**Only you can give these.** An AI helper that tries is turned back, so use a terminal that you opened yourself. HomeKeeper
tells you the number when it asks. With the hooks on, you can also type your answer to your AI helper, as your whole message.
Does it say that it can't do that? Then use the terminal.

| Command | What you say with it | As a message |
| --- | --- | --- |
| `fine LINE...` | The [private name](everything.md#keep-private-names-out) on this line of your own list of private names may be in this project | `fine 2` |
| `fine finding NUMBER...` | What the sweep found [isn't private, or may be here](everything.md#before-a-commit) | `fine finding 1` |
| `fine file PATH...` | [Leave this file as it is](everything.md#say-that-a-file-is-fine). The sweep asks again only when a lot of it has changed. | `fine file notes/plan.md` |
| `use-model NUMBER` | [Another AI model](everything.md#use-another-model) may read the text of this project | `use model 1` |
| `skills skip NUMBER...` | Don't bring this up again, about [your skills](everything.md#when-your-skills-change) | `skip skills 1` |
| `handoff keep NUMBER...` | Keep this old handoff | `keep handoff 1` |
| `handoff let-go NUMBER...` | Delete this old handoff | `let go of handoff 1` |

### Delete a file, and get it back

Your AI helper uses these when it tidies up, and you can too. More about it:
[get a cleaned-up file back](everything.md#get-a-cleaned-up-file-back).

| Command | What it does |
| --- | --- |
| `remove FILE...` | Deletes a file. If Git doesn't have this text yet, a copy is kept first, for [30 days](#the-sweep). If Git has it, ask your AI helper to get it back from there. |
| `copy FILE...` | Only keeps that copy, for right before a part of the file is cut |
| `undo [NUMBER...]` | Without a number it lists the copies. With one it puts that file back. If something else is in its place now, choose another: `undo 3 --to old/plan.md`. |

### Go on in a new conversation

Your AI helper uses these when you ask for a [handoff](everything.md#go-on-in-a-new-conversation).

| Command | What it does |
| --- | --- |
| `handoff list` | Lists every handoff in this project, the newest first |
| `handoff take ID` | Shows one. The list gives its `ID`. When a new conversation asks for it, it counts as used. |
| `handoff place` | Names the file in which your AI helper writes the text |
| `handoff save` | Saves the text that it is given, and deletes handoffs that are too old. With `--from-place` it takes the text from that file. |
| `handoff point` | Says when this conversation gets shortened, and when you are reminded |
| `handoff hooks` | Says if the hooks for handoffs are there, and which other hooks seem to do the same. Only your AI helper can run it. |

### What runs by itself

You never have to type these. You may see them in the settings of your AI helper, or in a message.

| Command | What it does | What runs it |
| --- | --- | --- |
| `check --staged` | Looks at a commit, only for what gets worse | Git, at each commit |
| `check --message FILE` | Looks for private names in the words that go with a commit | Git, at each commit |
| `check --push` | Says in one line when code goes out that nobody reviewed. It never stops a push. | Git, at each push |
| `hook` | Looks at what just happened, such as a saved note, your message or a new conversation. With `--wake` it can also call your AI helper back, for something private. | Your AI helper |
| `read` | Has the sweep read the new text that a commit waits for | HomeKeeper |
| `review` | Tells your AI helper how to have its code reviewed | Your AI helper |
| `review done` | Marks that code as reviewed | Your AI helper |

### The number at the end

Each command ends with a number that you don't see. It is for people who use the commands in a script of their own.

| Number | What it means |
| --- | --- |
| 0 | It's fine, or there was only a warning |
| 1 | Something was refused, has to wait or wasn't done. For `handoff hooks`: something that is on doesn't work. |
| 2 | Something is wrong with the command or the settings, such as a misspelt name |

`hook` is different: it ends with 0, and its answer says no.

## Settings

They are in one file in your project: `.home-keeper/config.json`. Everybody who works on the project shares it. Change it in any
program for plain text, or ask your AI helper.

- **Left out?** Then a setting has the value under "At the start".
- **A list is replaced as a whole.** Do you change one thing in `limits`, `root_allow` or `ignore`? Then keep the rest of that
  list in the file.
- **Misspelt?** Then HomeKeeper stops, and says which word it doesn't know.
- **`true` means on, and `false` means off.**
- **A name with a dot sits inside a group.** Here `rules.on_commit` is off, and `STATUS.md` may have 900 words. Mind the
  commas: one between two settings, and none after the last.

  ```json
  {
    "mode": "warn",
    "limits": { "AGENTS.md": 800, "CLAUDE.md": 800, "STATUS.md": 900 },
    "rules": { "on_commit": false }
  }
  ```

**To switch everything off,** write `"mode": "off"`. Then `check` does nothing either.

### Your notes

| Setting | What it does | At the start |
| --- | --- | --- |
| `mode` | `warn` only tells you about a problem. `block` also refuses a commit that adds one. `off` stops everything. | `warn` |
| `limits` | The most words that a file may have | `AGENTS.md` 800, `CLAUDE.md` 800, `STATUS.md` 700 |
| `root_allow` | The notes that may be in the top folder of your project | `AGENTS.md`, `CLAUDE.md`, `STATUS.md`, `README.md`, `ARCHITECTURE.md`, `GLOSSARY.md` |
| `ignore` | What the rules, the sweep and the review leave alone. Private names are still looked for there. | `.claude/*`, `.agents/*`, `.github/*`, `node_modules/*` |
| `working_files` | Notes that your AI helper may [take finished work out of](everything.md#keep-working-files-short) by itself, when they get too long | none |
| `rules.on_save` | Tells your AI helper about a problem as soon as it saves a note. Only in Claude Code, and it needs a hook. | `true` |
| `rules.on_commit` | Looks at the notes in each commit | `true` |
| `rules.names` | Makes a commit wait that adds a [private name](everything.md#keep-private-names-out), and text that your AI helper is about to send. It needs your list of names, and a hook for what is sent. | `false` |

In `limits` and `ignore`, a `*` stands for anything: `docs/*` is everything in the folder `docs`, and in the folders inside it.

### The sweep

More about it: [the sweep after each reply](everything.md#sweep-after-each-reply).

| Setting | What it does | At the start |
| --- | --- | --- |
| `sweep.after_reply` | Reads what is new after each reply. It needs hooks. | `false` |
| `sweep.at_commit` | Reads new text before a commit, and before your AI helper sends it. It needs hooks. | `false` |
| `sweep.words` | The most words that it reads at a time. What is left over is named, and not read. | 8000 |
| `sweep.seconds` | How many seconds it waits for the AI model | 60 |
| `sweep.commit_seconds` | The most seconds that a commit, or text that is sent, waits for it | 20 |
| `sweep.model` | [Another AI model](everything.md#use-another-model) than [the usual one](everything.md#which-company-sees-the-text): the program and then the model, such as `claude haiku`. Each person has to say yes to it first. | none |
| `sweep.ask_again_at_percent` | How much of a file that you called fine has to change before you are asked again, in percent | 25 |
| `sweep.keep_cleaned_days` | How many days a deleted file that Git doesn't have can come back. With 0 no copy is kept, and such a file isn't deleted without asking you. | 30 |
| `fine_files` | The files that you called fine. Don't fill it in yourself: it is done when you type `fine file`. | none |

### Handoffs

More about it: [go on in a new conversation](everything.md#go-on-in-a-new-conversation).

| Setting | What it does | At the start |
| --- | --- | --- |
| `handoff.pick_up` | Gives a handoff to the new conversation. It needs hooks. | `false` |
| `handoff.remind` | Tells you once that a conversation is about to be shortened, and lets your AI helper offer a handoff when work is finished. It needs hooks. | `false` |
| `handoff.remind_at_percent` | When that reminder comes, in percent of the way to where the conversation is shortened | 75 |
| `handoff.shortened_at` | Where a conversation is shortened, in tokens. With 0, HomeKeeper looks it up. | 0 |
| `handoff.old_after_days` | After how many days a used handoff is deleted, and you are asked about one that was never used | 14 |
| `handoff.delete_after_days` | After how many days one that was never used is deleted, if you don't answer. You always get a week to answer. | 30 |

### The review before a push

More about it: [review before a push](everything.md#review-before-a-push).

| Setting | What it does | At the start |
| --- | --- | --- |
| `review.before_push` | Has finished code reviewed before your AI helper pushes it. It needs hooks. | `false` |
| `review.after_days` | After how many days code that isn't pushed is reviewed anyway. 0 switches this off. | 1 |
| `review.after_lines` | At how many changed lines that happens. 0 switches this off. | 500 |

### What setup remembers

[Setup](everything.md#set-up-a-project) fills these in.

| Setting | What it does | At the start |
| --- | --- | --- |
| `setup.done` | Says that setup was done, so that it isn't done twice | `false` |
| `setup.skill_sets` | The sets of skills that it found. Their files are left alone. | none |
| `setup.notice_skills` | Tells you once when something changed about your skills. Only after setup, and it needs hooks to say so at the start of a conversation. | `true` |
| `setup.kept_lists` | The lists of open work that you want to keep beside your tickets, so that you aren't asked about them again | none |
| `setup.renew_copy` | Lets a newer version of HomeKeeper take the place of the one here by itself. It needs a hook. | `false` |

### Switch a part on yourself

Setup does this for you. To do it by hand:

1. **Set the switch to `true`** in `.home-keeper/config.json`, such as `sweep.after_reply`.
2. **Look at which hooks it needs.** For Codex, type `codex` in the place of `claude`:

   ```sh
   python3 .home-keeper/home_keeper.py hooks claude
   ```

3. **Add them:** type the same with `--write` at the end.
4. **Only for `review.before_push`,** also type `python3 .home-keeper/home_keeper.py install .`, for the pushes that you do yourself.

It writes in one file of the project: `.claude/settings.json` for Claude Code, or `.codex/hooks.json` for Codex. All else in
there stays, and the settings for all your projects together are never opened. Do it again whenever you switch something on. That also
brings HomeKeeper's older hooks up to date.

**Codex ignores new hooks, and doesn't say so, until you trust them.** Trust the project when Codex asks, type `/hooks` and trust
each one. Then close Codex and start it again. Do this again whenever a hook changes. Claude Code asks once if you trust the
folder.

**On Windows,** Claude Code runs the hooks with Git Bash, a program that comes with Git for Windows. Without it, Claude Code can stop every
command of your AI helper, and says why. Codex needs `py`, a command that comes with Python. Nobody tried the hooks on Windows yet.

**Is something on, but is its hook missing?** Then it does nothing. `check` says so, and names the command that adds the hook.

**To switch it off again,** set the switch to `false`. Its hook stays and does nothing. You can delete it yourself.

### When an agent changes these settings

An agent is another word for an AI helper. It could get past a rule by changing the settings, and leave the note as it is. So
when a commit makes the settings less strict, one line tells you what changed:

```text
home-keeper: new exceptions in the settings, tell the person: IDEAS.md may sit in the root folder, drafts/* is ignored
```

You get that line when:

- a file may be longer, may be in the top folder or is ignored, or your AI helper may tidy one more note by itself
- `mode` is less strict, or a part was switched off
- the sweep reads less, waits less long or uses another model, or a file that you called fine may change more
- a deleted file or a handoff is kept for less long
- code that isn't pushed is reviewed later, or never
- one more list may hold open work beside your tickets
- newer versions may take the place of this one by themselves
- the settings can't be read, or are no longer in Git

**The commit still goes through,** because the change may be yours. There is one exception: when your AI helper writes in
`fine_files` that you called a file fine, and you didn't, the commit [waits for you](everything.md#say-that-a-file-is-fine). With
the sweep off, that is named in the line too.

You hear nothing when you add HomeKeeper for the first time, or while everything stays off.

## Where to go next

- [Set up a project](everything.md#set-up-a-project), so that you don't have to fill this in by hand
- [See what it costs](everything.md#see-what-it-costs), before you switch the sweep or the review on
- [Back to the front page](../../README.md)
