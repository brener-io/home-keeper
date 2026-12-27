---
name: home-handoff
description: Saves a short handoff, so that a new session can go on where this one stops. After /clear, the new session gets it by itself.
argument-hint: "What will the next session be used for?"
disable-model-invocation: true
---

# Save a handoff

The person wants to go on in a new session. That session knows nothing of this one except what you save here, and what is
written in the project.

If they typed this to get an earlier handoff back, go to [Get one back](#get-one-back).

## Write it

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
- **Yes and no**: each answer of the person that still counts, quoted, with exactly what it was about and how far it goes.
  What they refused is as important as what they agreed to, with their reason. Only what they said themselves is an answer.
  Your own plan, or what a helper reported, isn't one.
- **Waiting questions**: every question that you asked and they didn't answer. They easily get lost under later messages, so
  go through the whole conversation, and find for each question the sentence that answers it. A question still waits if its
  only answer is a loose "yes" in a sentence about something else. If none wait, say so.
- **Next step**: the first thing to do

If this session began with a handoff itself, take over what still counts from it: the answers, and the questions that still
wait.

**Link to what is written elsewhere**, such as a spec, a ticket, a commit or a file, and don't repeat it. Name the files with
changes that aren't committed.

**Leave out** passwords, keys and personal details: names, addresses, phone numbers and the path of the home folder. Write
"the person" for whoever you work for, and paths from the project's root.

## Save it

Run this from the project's root, with the subject in at most 100 letters on the first line:

```bash
python3 .home-keeper/home_keeper.py handoff save <<'END_OF_HANDOFF'
The subject, so that the person recognises it in a list

The text
END_OF_HANDOFF
```

It keeps one handoff for each session, so saving again replaces the last one.

- **Too long:** it says by how much. Shorten what is written elsewhere to a link. Keep every answer and every waiting
  question.
- **The script isn't there, or doesn't know `handoff`:** show the handoff in your reply, say that it wasn't saved, and that
  `home-setup` sets the project up or updates it.
- **Anything else goes wrong:** say what, and that nothing was saved, so that the person doesn't clear the session yet.

Once it says "Saved", tell the person in a few lines:

1. the subject, their answers and the waiting questions that are in it, so that they can see if one is missing
2. what to do now, as the script said it: type `/clear`, or what to ask for in the new session

Say only that the handoff is saved. You didn't check whether anything else would be lost. If you do more work after this,
save it again.

## Get one back

`python3 .home-keeper/home_keeper.py handoff list` shows them all, newest first, also the ones that were used. Ask which one
if that isn't clear. Then run the command that the list gives for it, and do what the handoff says at its top.
