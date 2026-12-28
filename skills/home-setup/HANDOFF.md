# The handoff

`/home-handoff` saves a short note for the next session. Two switches go with it: the **pick-up** gives that note to the next
session by itself, and the **reminder** says when it is time for one. They work in Claude Code and Codex. In any other
agent, leave both out.

Both are **off until the person says yes to them by name**, and each can be turned down by itself. A yes to "Is this right?"
covers neither. No answer means no.

## Look

1. **The skill.** Look for `<this skill's folder>/../home-handoff/SKILL.md`. If it isn't there, say that `home-handoff` has to
   be installed first, the same way as this skill, and leave out the rest of this file.
2. **The point.** `python3 <the script> handoff point` says where this session gets shortened, and when the reminder comes.
   Codex only writes that down after the first answer. So if it can't say, run it once more just before you show the table.
3. **Matt Pocock's `handoff`.** `/home-handoff` follows it for the text, and works without it too. Step 2 of `home-handoff`
   has the command that finds it, and three signs that a skill is his. One of them is enough. Run that command as it is: it
   also looks in the person's home folder, where his skill mostly is.
4. **The hooks.** `python3 <the script> handoff hooks` looks in the settings of the tool you are, the project's and the
   person's own. It prints which hooks the switches need, where another hook seems to be about a handoff, and when saving
   one deletes old ones. Those settings can hold passwords and keys, and what you read goes to the company behind your
   model. So go by what it prints, and leave the settings files and the scripts of their hooks closed.

   **If it is refused, or names a file it couldn't look in or a hook that nobody can tell about**, ask the person with the
   question about the handoff: "Do you have a hook of your own that keeps or gives a summary of a session?"

**Done when** you have the point or know that the script can't say it, know whose `handoff` skill is there, and can name
each hook that seems to be about a handoff, by file and event, or have the question for the person ready.

## Ask

Both rows are in the table of step 2 of [SKILL.md](SKILL.md). Show them in full.

Then ask all of this, with the figures that `handoff point` and `handoff hooks` gave:

**"Shall I switch on the pick-up, the reminder, both or neither? This session gets shortened at about (point) tokens, so the
reminder would come at (figure). Is that right? Whatever you choose, `/home-handoff` also clears up when it saves one: a used
handoff goes after (days). About one that was never used you are asked after (days), and without an answer it goes after
(days)."**

If the script couldn't say, tell them so, and ask instead at how many tokens it gets shortened. Without a figure the
reminder stays silent, so then it is no use to switch it on.

Add what applies:

- **They have a handoff hook of their own:** name it and its file, and say that with the pick-up on, one session can get two
  handoffs. It is theirs: they choose which one to keep, and take theirs out themselves. Leave it as it is, also when they
  ask you to choose.
- **Matt Pocock's `handoff` isn't there:** ask **"Shall I also install Matt Pocock's `handoff`, for you and not for this
  project?"** and show the command from [Switch it on](#switch-it-on). If they have another skill named `handoff`, that
  command would write over it: leave out the question, and say why.
- **You are Codex:** the handoff comes with the first message after `/clear`, and not before it. The hooks do nothing until
  the person trusts them.

## Switch it on

Only what they said yes to:

1. In `.home-keeper/config.json`, set `handoff.pick_up` and `handoff.remind` each to `true` or `false`, as they answered. If
   the settings have no `handoff`, first run `python3 <the script> install .`, which puts the new script in the project.
2. If they gave another point than the script did, put it in `handoff.shortened_at`, in tokens. Say that it then counts for
   everyone on the project, and in both tools. If the script's was right, leave the `0`, which looks it up each time.
3. Add the hooks for it that aren't there yet, the way [HOOKS.md](HOOKS.md) says.
4. With a yes to Matt Pocock's `handoff`, run this. In Codex, `codex` goes in place of `claude-code`:

   ```bash
   npx skills@latest add mattpocock/skills --skill handoff -g -a claude-code -y
   ```

   If it fails, say so and go on: `/home-handoff` works without it.

**Done when** both switches say what the person answered, `python3 .home-keeper/home_keeper.py handoff hooks` says of each
one that is on that its hooks are there, `python3 .home-keeper/home_keeper.py check` says nothing about the settings, and
you told the person how they make a handoff, as step 4 of [SKILL.md](SKILL.md) says. Add each hook that is named as missing
right away, before you reply: their yes to the switch covers it.

## Set up already

`python3 <the script> handoff hooks` says which switch is on, and which hooks it misses.

| Switch | Hooks | Do this |
| --- | --- | --- |
| On | All there | Show its row among what runs here |
| On | One or more missing | Say that the switch does nothing without them, and ask whether to add them. Yes: point 3. |
| Off | Any | Name it as switched off, with what it does in one sentence, and how to ask for it, such as "switch on the reminder". When they do, look and ask as above, for that one. |
| No `handoff` in the settings | Any | It is new here: look, show both rows of the table in step 2, with what they cost, and ask as above. Yes to one or both: "Switch it on". No to both: change nothing. |
