# Settings and commands

[Back to the front page](../../README.md)

You want to change one thing, such as how long a note may be. Or you see a command and wonder what it does. Look it up here.

**You don't have to learn any of this.** Setup fills in the settings, and most commands run by themselves. You can ask your
AI helper in your own words: "Let `STATUS.md` have 900 words."

- [Commands](#commands): what you, or your AI helper, can type
- [Settings](#settings): what you can change
- [Switch a part on yourself](#switch-a-part-on-yourself)
- [When an agent changes these settings](#when-an-agent-changes-these-settings)

| Word | What it means here |
| --- | --- |
| **AI helper** | A program such as Claude Code or Codex, which reads and changes the files in your project |
| **Note** | A text file whose name ends in `.md` or `.mdx`, which tells your helper about your project. `AGENTS.md` and `CLAUDE.md` have the rules for your AI helper. |
| **Commit, push** | A commit is one saved step in the history of your project, which the program Git keeps. A push sends your commits to a website such as GitHub. |
| **Hook** | A line in a settings file, or a small file for Git, that makes your AI helper or Git run HomeKeeper by itself |
| **Sweep** | A second AI model looks at new text, for what doesn't belong or may be private |
| **Handoff** | A short text that one conversation leaves for the next |
| **Token** | A piece of a word. AI counts text in tokens. |

## Commands

You type a command in a terminal, a window for typed commands. On a Mac it is the app Terminal. First go to the folder of
your project: type `cd`, a space and where the folder is, such as `cd ~/my-project`. Then put
`python3 .home-keeper/home_keeper.py` in front of what is in the tables:

```sh
python3 .home-keeper/home_keeper.py check
```

On Windows, start with `py -3` instead of `python3`.

**What is in capitals, you fill in yourself.** `FILE` is the name of a file, and `NUMBER` a number that HomeKeeper gave you.
Three dots mean that you can give more than one. What is between `[` and `]` can be left out.

### Look at your notes

These change nothing.

| Command | What it does |
| --- | --- |
| `check` | Says which notes break [a rule](how-it-works.md#the-four-rules), old problems too. Also says when something is switched on and its hook is missing. |
| `list` | Shows every note: how many words, when it last changed, how many links lead to it, and which rules it breaks |
| `reading-map` | Adds up [how much your AI helper can be sent to read](how-it-works.md#how-much-your-helper-is-sent-to-read) |
| `cost` | Shows [the tokens that HomeKeeper used](what-it-costs.md#see-what-it-used-in-your-project) here in the last 7 days. For another number of days: `cost --days 30`. |
| `review status` | Says if the [review before a push](check-after-each-reply.md#before-a-push) is on, how much code waits for it, and which skill would do it |

### Try it before you decide

With `home-setup` you can [try HomeKeeper in a separate folder first](try-it-first.md). Your AI helper then runs these. HomeKeeper
isn't in your project yet, so to type one yourself, [download it](install.md#only-home-check-without-skills) and name that place
in front: `python3 ~/home-keeper/home_keeper.py try-out`. `list`, `reading-map` and `review status` work that way too.

| Command | What it does |
| --- | --- |
| `try-out` | Says how far the try-out is, what to run next, and what is in it. `--all` shows all. |
| `try-out plan FILE` | Draws what would happen to each note, from a plan that your AI helper wrote. It makes nothing. `--all` shows every note. |
| `try-out start` | Starts one. What you haven't committed isn't part of it, and is named. `--plan FILE` keeps that plan in its folder. |
| `try-out result` | Draws your notes before and after, on one screen. `--all` shows every note. |
| `try-out compare` | Shows the same in numbers, with how much your AI helper reads at every start. `--all` shows every note. |
| `try-out keep` | Shows which numbers of the clean-up you can keep, and how far that is. `--apply` makes it ready for your branch, with your newest commits in it. `--except 2 4` leaves those two out. |
| `try-out send` | Says what it means to send the starting point, your project as it was, to your Git server. `--apply` sends it. `--delete` deletes it there. `--without-names` says that you have no private names, and `--seconds 900` gives it more time. |
| `try-out remove` | Shows what would go, and removes nothing yet. `--all` shows whole lists. `--apply` removes it. What exists nowhere else stays until you add `--lose-changes`. |

### Put it in a project, keep it up to date, and take it out

`REPO` is the folder of a project. A dot means the folder that you are in.

| Command | What it does |
| --- | --- |
| `install REPO` | Copies HomeKeeper into the project, with first settings, Git's hooks and, if it fits, one rule for your AI helper: leave private details out. `--without-hooks` adds no hook. `--into-own-hooks pre-commit` adds a line to yours. |
| `hooks claude`, `hooks codex` | Shows which hooks Claude Code or Codex still needs for what you switched on |
| `hooks` | The same, when your AI helper types it. With `--write` at the end, each of these three [adds the hooks](#switch-a-part-on-yourself). |
| `skills` | Says which skill sets are here, groups of skills from one maker, and which skill is missing that another one needs |
| `new` | Says [what is new](install.md#what-is-new-for-your-project) for this project, and what you turned down |
| `version` | Says which version you have, and [how newer ones reach you](install.md#how-updates-reach-you) |
| `renew REPO` | Puts this version in place of an older copy, and nothing else. A copy that somebody changed stays, unless you add `--replace-changed`. |
| `uninstall` | Shows what goes when you [take HomeKeeper out](when-something-goes-wrong.md#take-it-out), and changes nothing. `--all` shows whole lists. `--apply` does it. `--lose-changes` also deletes what is nowhere else, and `--old-notes` puts back your notes from before a try-out. Name a note behind it if it changed during the try-out or since, or was split off and has to go. |

### Give your answer

**Only you can give these.** An AI helper that tries is turned back. You can type your answer to your AI helper, as your whole
message. If it says that it can't do that, use a terminal that you opened yourself.

| Command | What you say with it | As a message |
| --- | --- | --- |
| `fine LINE...` | The [private name](private-names.md#when-a-name-is-fine) on this line of your list may be in this project | `fine 2`, or `fine 2 in shop` for a commit in the folder `shop` |
| `fine finding NUMBER...` | What the sweep found [isn't private, or may be here](check-after-each-reply.md#before-a-commit) | `fine finding 1` |
| `fine file PATH...` | [Leave this file as it is](check-after-each-reply.md#say-that-a-file-is-fine) | `fine file notes/plan.md` |
| `use-model NUMBER` | [Another AI model](check-after-each-reply.md#use-another-model) may read the text of this project | `use model 1` |
| `skills skip NUMBER...` | Don't bring this up again, about [your skills](set-up-a-project.md#when-your-skills-change) | `skip skills 1` |
| `new skip NUMBER...` | Ask nobody on this project about this new thing again | `skip new 1` |
| `handoff keep NUMBER...` | Keep this [old handoff](new-conversation.md#what-happens-to-old-handoffs) | `keep handoff 1` |
| `handoff let-go NUMBER...` | Delete this old handoff | `let go of handoff 1` |

### Delete a file, and get it back

Your AI helper uses these when it tidies up, and [you can too](when-something-goes-wrong.md#get-a-cleaned-up-file-back).

| Command | What it does |
| --- | --- |
| `remove FILE...` | Deletes a file. If Git doesn't have this text yet, a copy is kept first. |
| `copy FILE...` | Only keeps that copy, for right before a part of the file is cut |
| `undo [NUMBER...]` | Lists the copies. With a number it puts that file back. If something else is in its place now, choose another: `undo 3 --to old/plan.md`. |

### Go on in a new conversation

Your AI helper uses these when you ask for a [handoff](new-conversation.md).

| Command | What it does |
| --- | --- |
| `handoff list` | Lists every handoff in this project, the newest first |
| `handoff take ID` | Shows one. The list gives its `ID`. A new conversation that asks for it uses it up. |
| `handoff place` | Names the file in which your AI helper writes the text |
| `handoff save` | Saves the text that it is given, or with `--from-place` that file, and deletes handoffs that are too old |
| `handoff point` | Says when this conversation gets shortened, and when a handoff is saved |
| `handoff hooks` | Checks the hooks for handoffs, and lists your old ones. Only your AI helper can run it. |
| `handoff quiet NUMBER` | Shows lines that keep your old script quiet where HomeKeeper saves. After your yes, `--apply` adds them. `--undo` takes them out. |

### What runs by itself

You may see these in a settings file or a message.

| Command | What it does | What runs it |
| --- | --- | --- |
| `check --staged` | Looks at a commit, only for what gets worse | Git, at each commit |
| `check --message FILE` | Looks for private names in the words that go with a commit | Git, at each commit |
| `check --push` | Says in one line when code goes out that nobody reviewed. It never stops a push. | Git, at each push, if the review was on at `install` |
| `hook` | Looks at what just happened, such as a saved note or your message. With `--wake` it can also call your AI helper back, for something private. With `--save` it can ask for a handoff. | Your AI helper |
| `read` | Has the sweep read the new text that a commit waits for | HomeKeeper |
| `review` | Tells your AI helper how to have its code reviewed | Your AI helper |
| `review done` | Marks that code as reviewed | Your AI helper |

**For your own scripts:** a command ends with 0 for fine or only a warning, with 1 for refused or waiting, and with 2 for
a wrong command or setting. `hook --wake` also ends with 2 when it calls your AI helper back.

## Settings

They are in one file in your project: `.home-keeper/config.json`. Everybody who works on the project shares it. Change it in any
program for plain text, or ask your AI helper.

- **Left out?** Then a setting has the value under "At the start".
- **A list is replaced as a whole.** If you change one thing in `limits`, `root_allow` or `ignore`, keep the rest of that list in
  the file.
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

### Your notes

| Setting | What it does | At the start |
| --- | --- | --- |
| `mode` | `warn` only tells you about a problem. `block` also refuses a commit that adds one. `off` stops everything, [apart from a few things](when-something-goes-wrong.md#pause-it), and `check` then says nothing. | `warn` |
| `limits` | The most words that a file may have | `AGENTS.md` 800, `CLAUDE.md` 800, `STATUS.md` 700 |
| `root_allow` | The notes that may be in the main folder of your project, which messages call the root folder | `AGENTS.md`, `CLAUDE.md`, `STATUS.md`, `README.md`, `ARCHITECTURE.md`, `GLOSSARY.md` |
| `ignore` | What the rules, the sweep and the review don't read. A private name, or private text that was found before, still stops a commit there. | `.claude/*`, `.agents/*`, `.github/*`, `node_modules/*` |
| `working_files` | Notes that your AI helper may [take finished work out of](clean-up-notes.md#keep-working-files-short) by itself, when they get too long | none |
| `rules.on_save` | Tells your AI helper about a problem as soon as it saves a note. Only in Claude Code, and it needs a hook. | `true` |
| `rules.on_commit` | Looks at the notes in each commit | `true` |
| `rules.names` | Makes a commit wait that adds a [private name](private-names.md), and text that your AI helper is about to send. It needs your list of names, and a hook for what is sent. | `false` |

In `limits` and `ignore`, a `*` stands for anything: `docs/*` is everything in and below the folder `docs`.

### The sweep

This is [the second AI model that reads along](check-after-each-reply.md).

| Setting | What it does | At the start |
| --- | --- | --- |
| `sweep.after_reply` | Reads what is new after each reply. It needs hooks. | `false` |
| `sweep.at_commit` | Reads new text before a commit, and before your AI helper sends it. It needs hooks. | `false` |
| `sweep.words` | The most words that it reads at a time. The rest is only named. | 8000 |
| `sweep.seconds` | How many seconds it waits for the AI model | 60 |
| `sweep.commit_seconds` | The most seconds that a commit, or text that is sent, waits for it | 20 |
| `sweep.model` | [Another AI model](check-after-each-reply.md#use-another-model) than [the usual one](what-it-costs.md#which-company-it-is): the program and then the model, such as `claude haiku`. Each person has to say yes to it first. | none |
| `sweep.ask_again_at_percent` | How much of a file that you called fine has to change before you are asked again, in percent | 25 |
| `sweep.keep_cleaned_days` | How many days a deleted file that Git doesn't have can come back. With 0 no copy is kept, and such a file isn't deleted without asking you. | 30 |
| `fine_files` | The files that you called fine. `fine file` fills it in. | none |

### Handoffs

These belong to [a new conversation](new-conversation.md).

| Setting | What it does | At the start |
| --- | --- | --- |
| `handoff.save_by_itself` | Has your AI helper save a handoff before a conversation is shortened, and gives it back. It replaces the next two, and needs hooks. | `false` |
| `handoff.pick_up` | Only gives a handoff to the new conversation. It needs hooks. | `false` |
| `handoff.remind` | Only tells you before a conversation is shortened, and lets your AI helper offer a handoff. It needs hooks. | `false` |
| `handoff.remind_at_percent` | When that happens, in percent of the way to the shortening. A second save comes at 90%. | 75 |
| `handoff.shortened_at` | Where a conversation is shortened, in tokens. With 0, HomeKeeper looks it up. | 0 |
| `handoff.old_after_days` | After how many days a used handoff is deleted, and you are asked about one that was never used | 14 |
| `handoff.delete_after_days` | After how many days one that was never used is deleted, if you don't answer. You always get a week to answer. | 30 |

### The review before a push

Here [other helpers check finished code](check-after-each-reply.md#before-a-push).

| Setting | What it does | At the start |
| --- | --- | --- |
| `review.before_push` | Has finished code reviewed before your AI helper pushes it. It needs hooks. | `false` |
| `review.after_days` | After how many days code that isn't pushed is reviewed anyway. 0 switches this off. | 1 |
| `review.after_lines` | At how many changed lines that happens. 0 switches this off. | 500 |

### What setup remembers

[Setup](set-up-a-project.md) fills these in.

| Setting | What it does | At the start |
| --- | --- | --- |
| `setup.done` | Says that setup was done | `false` |
| `setup.skill_sets` | The skill sets that it found. Their files are left alone. | none |
| `setup.notice_skills` | Tells you once when something changed about your skills. At the start of a conversation, that needs hooks. | `true` |
| `setup.notice_new` | Tells you once what a newer version can do for this project. It needs a hook. | `true` |
| `setup.asked_up_to` | The version up to which setup asked you everything | 0 |
| `setup.turned_down` | The new things you said no to, for everybody on this project | none |
| `setup.kept_lists` | The lists of open work that you want to keep [beside your tickets](set-up-a-project.md#two-lists-of-work). Take one out to be asked about it again. | none |
| `setup.renew_copy` | Lets a newer HomeKeeper replace the one here by itself. It needs a hook. | `false` |
| `try_out.starting_commit` | The commit that a kept try-out began from, so your old notes can come back | none |
| `try_out.notes` | The notes it changed, as it left them, to see later changes | none |
| `try_out.moved` | Which notes it moved, and from where | none |
| `try_out.split` | Which notes it split, and into what | none |

## Switch a part on yourself

Setup does this for you. To do it by hand:

1. **Set the switch to `true`** in `.home-keeper/config.json`, such as `sweep.after_reply`.
2. **Look at which hooks it needs.** For Codex, type `codex` in the place of `claude`:

   ```sh
   python3 .home-keeper/home_keeper.py hooks claude
   ```

3. **Add them:** type the same with `--write` at the end. That writes in `.claude/settings.json` or `.codex/hooks.json` in your
   project, and leaves all else in there alone. Do this again whenever you switch something on: it also brings older hooks of
   HomeKeeper up to date.
4. **Only for `review.before_push`,** also type `python3 .home-keeper/home_keeper.py install .`, for the pushes that you do
   yourself.
5. **In Codex,** [trust the hooks](set-up-a-project.md#in-codex-trust-the-hooks).

**On Windows,** Claude Code runs the hooks with Git Bash, a program that comes with Git for Windows. Without it, Claude Code can
stop every command of your AI helper, and says why. Codex needs `py`, a command that comes with Python. On Windows, [nobody tried
this yet](about.md#where-it-was-tried).

**To switch it off again,** set the switch to `false`. Its hook stays and does nothing. You can delete it.

## When an agent changes these settings

An agent, your AI helper, could get past a rule by changing the settings. A change that lets through what a rule would
have reported, or says no to something new for you, is called an **exception**. When a commit has one, a line tells you:

```text
home-keeper: new exceptions in the settings, tell the person: IDEAS.md may sit in the root folder, drafts/* is ignored
```

**The commit still goes through,** because the change may be yours. Only in one case it doesn't: when your AI helper writes in
`fine_files` that you called a file fine, and you didn't, the commit
[waits for you](check-after-each-reply.md#say-that-a-file-is-fine). With the sweep off, you only get the line.

## Where to go next

- [Set up a project](set-up-a-project.md)
- [See what it costs](what-it-costs.md)
