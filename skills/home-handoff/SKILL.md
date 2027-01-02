---
name: home-handoff
description: Makes it safe to clear a session. Shows what was never written down, puts it in its place after your yes, and saves a short handoff that the next session can get by itself after /clear.
argument-hint: "What will the next session be used for?"
disable-model-invocation: true
---

# Make it safe to clear

Before anything else, run `cat .home-keeper/config.json; echo looked` in the project's top folder. "No such file" is a normal
answer, and the `echo` keeps it from showing up as failed. If there is no such file, or `setup.done` isn't `true` in it, read
`<this skill's folder>/../home-setup/OFFER.md` right away and ask the person its one question first. If there is no `OFFER.md`,
this skill was installed alone and is complete: go straight on, and leave setup out of your reply.

The person wants to go on in a new session. That session knows nothing of this one except what is written in the project,
and what you save here.

If they typed this to get an earlier handoff back, go to [Get one back](#get-one-back). If they typed what the next session
is for, that decides which facts the handoff needs most.

## 1. Find what was never written down

Go through the whole conversation, message by message, and collect two things:

- **Each question that you asked**, one line for each, with the person's whole sentence that answers it, or "waits". A sentence
  answers a question only if it names what the question is about. Say you asked about Sundays and about gift cards, and they
  said: "No Sundays. And yes, print the price list." That yes is about the price list. No word is about gift cards, so that
  question waits, also if you took it as answered then. If a note has it as decided, the note is wrong, and "take out the line
  on gift cards" goes on the list below.
- **Everything the person said that still matters later**: each decision and refusal, each yes with how far it goes, each
  fact and date. Your own ideas and what a helper reported don't count, unless the person agreed to them.

Write each thing as **one line that can be read only one way**: "Planned:" first if it isn't in use yet, then what counts now,
and the reason. If they changed their mind, give only the last value: an old one beside it gets taken for today's.

**Look up each line in the notes, the tickets and Git.** If it is nowhere, it goes on the **list**, with its place: the one
note or ticket, by name, where this project keeps such a thing and that can take it today. A supplier who starts in May goes
in the plan, not yet in the list of suppliers. Say what you will do, so that a yes settles it: "take out", not "keep or take
out".

**Then check the other way round.** Read each line that this session added to the notes, committed or not, and find the
person's sentence behind it. If there is none, or if it has an old value, putting it right goes on the list.

Two things stay off the list, and go only in the handoff:

- a question that waits, or something they still think about or have to find out
- what ends with this session, such as "no code yet" or "start the server". A permission for later goes on the list.

Then look at the project as it is now, whatever was said about it before. **Run each command by itself**, here and in step 2,
because a guard can refuse a long or joined one. When one is refused, go on with the next, save the handoff all the same, and
name in your reply what didn't run:

```bash
git status --short -uall                            # not committed
git stash list                                      # put aside
git worktree list                                   # the project's other worktrees
git log --oneline --branches --not --remotes        # not on the Git server
lsof -a -u "$(id -un)" -d cwd +c0 2>/dev/null | grep -F "$(pwd -P)"    # programs at work in this project
```

- **Not committed:** each file goes on the list too, with "commit" as its place, or that the person said not to.
- **A line that ends in `/`**, such as `?? .claude/worktrees/paint/`, is another worktree's folder and not a file. Skip it.
- **Other worktrees:** run `git -C FOLDER status --short -uall` for each. Files that aren't committed there go in the handoff
  and not on the list: whoever works there commits them.
- **Programs:** only those that do work for the person count, such as a server, a test or a download. Agents, their
  connectors (often `node`) and shells don't. One that you started here and that isn't shown has ended.
- **Helpers** (subagents) aren't shown there, so look at yours with the tool that lists them. If you can't look, say so.

**Done when** each thing that still matters in every message of the person is on the list, in the handoff, or found where it is
written; no note answers a question that waits, unless the list takes that out; and the five commands ran, or you can say
which one didn't.

## 2. Save the handoff

Save it before you ask anything, because the person may clear without an answer.

**Read Matt Pocock's `handoff` skill, every time**, because he keeps improving it. Another skill can have the same name, so
look at what this finds, from the project's root:

```bash
find -L .claude/skills .agents/skills ~/.claude/skills ~/.agents/skills ~/.codex/skills ~/.claude/plugins/cache ~/.codex/plugins/cache -path '*/handoff/SKILL.md' -exec grep -H '^description:' {} + 2>/dev/null
```

His has the description "Compact the current conversation into a handoff document for another agent to pick up", sits in a
folder `mattpocock-skills`, or is listed under `mattpocock/skills` in `skills-lock.json`. Follow it for the text, with two
changes, because the script does these:

- Don't save the text where his skill says.
- Leave out the date, the time and the warning that things may have changed.

**If his isn't there**, or the search was refused, tell the person so in one line, and write only the parts below.

These parts are always in it, each under its own heading:

- **What is being worked on**, and how far it is
- **Questions**: each one that you asked, with the whole sentence that answers it, or "waits"
- **Never written down**: the whole list, numbered, each line with its place, and that the person hasn't answered it yet
- **Yes and no**: what else the person decided, agreed to and refused, each as its one line, with their own words for how far
  it goes. End it with where it is written, or "only for now". If neither is so, it belongs on the list.
- **Still running or put aside**: each program, helper and stash, with what it is for
- **Other worktrees**, only those with files that aren't committed: the folder, which files, and what they are for if you
  know
- **Next step**: what the person said the next session is for, and the first thing to do. If they named nothing, write: "No
  next step was named. Tell the person where things stand and ask what to do. Change nothing before they answer."

If this session began with a handoff itself, take over what still counts and is written nowhere else. **Link to what is
written elsewhere**, such as a spec, a ticket, a commit or a file, and don't repeat it.

**Leave out** passwords, keys and personal details: names, addresses, phone numbers and the path of the home folder. Write
"the person" for whoever you work for, and paths from the project's root.

Save it from the project's root, in three steps:

1. Run `python3 .home-keeper/home_keeper.py handoff place`. It names the file for the text. Ask again before each handoff,
   because that empties the file.
2. Write the text in that file **with your tool for writing files**, because a guard on long commands can refuse one that holds
   the text. The first line is the subject, at most 100 letters, by which the person recognises it in a list. Below it, after an
   empty line, comes the text.
3. Run `python3 .home-keeper/home_keeper.py handoff save --from-place`. It checks the text, saves it and removes the file.

On Windows, type `py -3` in the place of `python3`, or `python` if there is no `py`.

**Only if you have no such tool, or the script doesn't know `place`,** give it the text directly:

```bash
python3 .home-keeper/home_keeper.py handoff save <<'END_OF_HANDOFF'
The subject

The text
END_OF_HANDOFF
```

PowerShell has no `<<`, so there it is:

```powershell
$OutputEncoding = [Text.UTF8Encoding]::new()
@'
The subject

The text
'@ | py -3 .home-keeper/home_keeper.py handoff save
```

- **The text is refused:** the file stays. Change it there, and run step 3 again.
- **Too long:** it says by how much. Shorten what is written elsewhere to a link, and keep the list and the questions whole.
- **The script isn't there, or doesn't know `handoff`:** show the handoff in your reply, say that it wasn't saved, and that
  `home-setup` sets the project up or updates it.
- **It says to keep this worktree for now, or asks about an old handoff:** pass that on to the person at the end.
- **Anything else goes wrong:** say what, and that nothing was saved.

**Done when** the script said "Saved", or you showed the handoff and said that it wasn't saved.

## 3. Show the list, and ask once

Tell the person, in this order and in as few lines as you can:

1. **Never written down**: the list from the handoff, with the same lines, numbers and places. Then one question: shall I do
   all of this, and commit it? They can change or leave out any line. If the list is empty, say that nothing is missing, and
   ask nothing.
2. **Questions that wait**, as a reminder, and each question that you took a "yes" for, so that they can say if you got it
   wrong
3. Whether it is [safe to clear](#safe-to-clear)

**Done when** the person has seen the whole list and every question that waits. End your turn there.

## 4. After their answer

Do what they said yes to, each thing in the place that its line named and nowhere else. Read every note back next to the list:
the reason, each limit and "Planned" are in it. Then commit. Name each file to `git add`, because `git add -A` takes in
worktrees too. The yes is about the list, so a question that waits still waits.

Then run the commands of step 1 again, and save the handoff again. Take the text of the first one and change only what their
answer changed:

- **A line they said yes to:** link to where it is written now. If you couldn't write it, it stays under "Never written down",
  and you tell the person which one and why.
- **A line they refused:** keep the whole line under "Yes and no", and add that they don't want it in the notes.

**Done when** each line of the list is committed where it said, stands in the handoff as refused, or was named to the person as
not done, and the script said "Saved" again after that. End with whether it is safe to clear.

## Safe to clear

Run `git status --short -uall` once more. Say **"Safe to clear"**, with what to type as the script said it, when all three
are so:

- the script said "Saved"
- it prints no files: nothing at all, or only lines that end in `/`
- none of your helpers is busy

Otherwise say **"Not safe to clear yet"**, and which of the three it is. Nothing else is in the way: not a list without an
answer, a question that waits, a stash, another worktree, or a commit that isn't on the server.

Below that, name the commits that aren't on the Git server, the stashes, the programs that still run, and the other worktrees
with files that aren't committed. Send nothing to the server unless the person asks for it.

If you do more work after this, save the handoff again.

## Save without being asked

Only for when home-keeper told you to, because the session is nearly full. The person didn't ask, so all they see of it is one
line.

1. Skip the question about setup at the top, and do [step 1](#1-find-what-was-never-written-down) and
   [step 2](#2-save-the-handoff) in full. What those steps have you tell or ask the person goes in the handoff instead, under
   **Never written down** or **Questions**.
2. Stop there. Nobody said yes to the list yet, so each note stays as it is and nothing is committed.
3. Say "Handoff saved." on a line of its own, and go on with what you were doing. If your reply was finished, that line ends
   it, unless the whole job is: then [ask](#ask-when-the-job-is-finished) below it.
4. If a helper or a program was still busy with this work, save once more when it is done, with what came out of it.

**Done when** the script said "Saved" and the person has that line. If it can't be saved, say why in one line in its place,
and leave it at that one try.

## Ask when the job is finished

Only for a handoff that was saved without being asked, by you or by the session before. Its list under **Never written down**
waits for the person's answer. The job is finished when nothing of it is open or still to come.

1. Look up each line of the list again, because it can be written down or out of date by now. Add what came after it.
2. If nothing is left, make the offer that home-keeper told you about at the start, and stop here.
3. End the reply that finishes the job with **Never written down**: each line that is left, with its number and its place. Then
   one question: shall I do all of this, commit it, and leave a handoff for a new conversation? It takes the place of the
   offer. They can change or leave out any line.
4. Ask once. Without an answer the list stays in the handoff, and you go on with what they ask for.
5. After their answer, do [step 4](#4-after-their-answer).

**Done when** the person has seen each line that is left, once. After an answer, step 4 says when.

## Get one back

`python3 .home-keeper/home_keeper.py handoff list` shows them all, newest first, also the ones that were used. Ask which one
if that isn't clear. Then run the command that the list gives for it, and do what the handoff says at its top.
