---
name: home-handoff
description: Makes it safe to clear a session. Shows what was never written down, puts it in its place after your yes, and saves a short handoff that the next session can get by itself after /clear.
argument-hint: "What will the next session be used for?"
disable-model-invocation: true
---

# Make it safe to clear

Before anything else, open `.home-keeper/config.json` in the project by its path. If it isn't there, or
`setup.done` isn't `true` in it, read `<this skill's folder>/../home-setup/OFFER.md` right away and ask the person its one
question first. If there is no `OFFER.md`, this skill was installed alone and is complete: go straight on, and leave setup
out of your reply.

The person wants to go on in a new session. That session knows nothing of this one except what is written in the project,
and what you save here.

If they typed this to get an earlier handoff back, go to [Get one back](#get-one-back). If they typed what the next session
is for, that goes under "Next step", and decides which facts the handoff needs most.

## 1. Find what was never written down

Go through the whole conversation, message by message, and collect two things:

- **Each question that you asked**, with the person's own words that answer it, or "waits". The words have to be about that
  question: a loose "yes" in a sentence about something else leaves it waiting.
- **Everything the person said that still matters later**: each decision and refusal with its reason, each yes with how far
  it goes, each fact and date. Your own ideas and what a helper reported don't count, unless the person agreed to them.

**Look up each thing that they said in the notes, the tickets and Git.** One place is enough. If it is nowhere, it goes on
the **list**, with the one note or ticket, by name, where this project keeps such a thing. Change nothing yet.

Two things stay off the list, and go only in the handoff:

- a question that waits, or something they still think about, because there is no answer yet to write down
- what only counts for now, such as "no code yet" or "start the server"

Then look at the project as it is now, whatever was said about it before:

```bash
git status --short -uall                            # not committed
git worktree list                                   # the project's other worktrees
git log --oneline --branches --not --remotes        # not on the Git server
lsof -a -u "$(id -un)" -d cwd +c0 2>/dev/null | grep -F "$(pwd -P)"    # programs at work in this project
```

- **Not committed:** each file goes on the list too, with "commit" as its place. If the person said not to commit it, say
  that in the line.
- **A line that ends in `/`**, such as `?? .claude/worktrees/paint/`, is the folder of another worktree and not a file. Read
  on as if it weren't there: it stays off the list, and isn't in the way of clearing.
- **Other worktrees:** run `git -C FOLDER status --short -uall` for each one except the one you are in. Files that aren't
  committed there stay off the list, because they are for whoever works there to commit. They go in the handoff, and the
  person hears of them at the end.
- **Programs:** only those that do work for the person count, such as a server, a test or a download. Agents, their
  connectors (often `node`) and shells don't. One that you started here and that isn't shown has ended.
- **Helpers** (subagents) aren't shown there, so look at yours with the tool that lists them. If you can't look, say so, and
  not that nothing runs.

**Done when** every message of the person is accounted for: each thing in it that still matters is on the list, in the
handoff, or found where it is written. Every question that you asked has its answer in their words, or "waits". And each of the
four commands ran, or you can say which one didn't.

## 2. Save the handoff

Save it before you ask anything, because the person may clear without an answer.

**Read Matt Pocock's `handoff` skill, every time**, because he keeps improving it. The person can have another skill with
the same name, so look at what this finds, from the project's root:

```bash
find -L .claude/skills .agents/skills ~/.claude/skills ~/.agents/skills ~/.codex/skills ~/.claude/plugins/cache ~/.codex/plugins/cache -path '*/handoff/SKILL.md' -exec grep -H '^description:' {} + 2>/dev/null
```

His has the description "Compact the current conversation into a handoff document for another agent to pick up", sits in a
folder `mattpocock-skills`, or is listed under `mattpocock/skills` in `skills-lock.json`. Follow it for the text, with two
changes, because the script does these:

- Don't save the text where his skill says.
- Leave out the date, the time and the warning that things may have changed.

**If his isn't there**, tell the person so in one line, and write only the parts below.

These parts are always in it, each under its own heading:

- **What is being worked on**, and how far it is
- **Questions**: each one, with the words that answer it or "waits"
- **Yes and no**: what the person decided, agreed to and refused, in their own words, with the reason, exactly what it was
  about and how far it goes. End each line with where it is written, or "nowhere".
- **Never written down**: the list with its places, and that the person hasn't answered it yet. Each "nowhere" is on it.
- **Still running**: each program and helper, with what it is for
- **Other worktrees**, only those with files that aren't committed: the folder, which files, and what they are for if you
  know
- **Next step**: the first thing to do, and what the person said the next session is for

If this session began with a handoff itself, take over whatever in it still counts and is written nowhere else: the
decisions, the refusals, and the questions that wait.

**Link to what is written elsewhere**, such as a spec, a ticket, a commit or a file, and don't repeat it. Name the files with
changes that aren't committed.

**Leave out** passwords, keys and personal details: names, addresses, phone numbers and the path of the home folder. Write
"the person" for whoever you work for, and paths from the project's root.

Run this from the project's root, with a subject of at most 100 letters on the first line:

```bash
python3 .home-keeper/home_keeper.py handoff save <<'END_OF_HANDOFF'
The subject, so that the person recognises it in a list

The text
END_OF_HANDOFF
```

- **Too long:** it says by how much. Shorten what is written elsewhere to a link. Keep every answer and every waiting
  question.
- **The script isn't there, or doesn't know `handoff`:** show the handoff in your reply, say that it wasn't saved, and that
  `home-setup` sets the project up or updates it.
- **It says to keep this worktree for now, or asks about an old handoff:** pass that on to the person at the end.
- **Anything else goes wrong:** say what, and that nothing was saved.

**Done when** the script said "Saved", or you showed the handoff and said that it wasn't saved.

## 3. Show the list, and ask once

Tell the person, in this order and in as few lines as you can:

1. **Never written down**: the whole list, numbered, each line with its place. It being in the handoff doesn't take a line
   off. Then one question: shall I do all of this, and commit it? They can change or leave out any line. If the list is
   empty, say that nothing is missing, and ask nothing.
2. **Questions that wait**, as a reminder
3. Whether it is [safe to clear](#safe-to-clear)

**Done when** the person has seen every line of the list with its place, and every question that waits. End your turn there: the
next step needs their answer.

## 4. After their answer

Do what they said yes to, each thing in the place that its line named and nowhere else, and commit that. Name each file to
`git add`, because `git add -A` takes in worktrees too. The yes is about the list, so a question that waits still waits.

Then run the commands of step 1 again, and save the handoff again. It replaces the first one, so take that text and change
only what their answer changed:

- **A line they said yes to:** link to where it is written now.
- **A line they refused:** keep it under "Yes and no" with the thing itself, such as "no mugs in the shop", and add that they
  don't want it in the notes. The handoff is now the only place that has it.
- **What they said to the list:** add it, in their own words.

**Done when** each line of the list is committed where it said, or stands in the handoff as refused, and the script said
"Saved" again after that. End with whether it is safe to clear.

## Safe to clear

Run `git status --short -uall` once more. Say **"Safe to clear"**, with what to type as the script said it, when all three
are so:

- the script said "Saved"
- it prints no files: nothing at all, or only lines that end in `/`
- none of your helpers is busy

Otherwise say **"Not safe to clear yet"**, and which of the three it is. Nothing else is in the way:

- A list without an answer and a question that waits are in the handoff.
- Another worktree stays as it is, with or without changes in it.
- A commit that isn't on the server is safe here too.

Below that, name the commits that aren't on the Git server, the programs that still run, and the other worktrees with files
that aren't committed. Send nothing to the server unless the person asks for it.

If you do more work after this, save the handoff again.

## Get one back

`python3 .home-keeper/home_keeper.py handoff list` shows them all, newest first, also the ones that were used. Ask which one
if that isn't clear. Then run the command that the list gives for it, and do what the handoff says at its top.
