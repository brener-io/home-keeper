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
3. **Matt Pocock's `handoff`.** `/home-handoff` follows it for the text, and works without it too. Step 2 of that skill has
   the command that finds it, and says how to tell his from another skill of that name.
4. **A handoff hook of their own.** Look at the hooks that this person has already:
   - Claude Code: `settings.json` in `~/.claude`, `settings.json` and `settings.local.json` in the project's `.claude`, and
     `hooks/hooks.json` of the plugins that are switched on
   - Codex: `hooks.json` and the `[hooks]` in `config.toml`, both in `~/.codex`, and the project's `.codex/hooks.json`

   Print only the hooks, because these files can hold passwords. Look for one that keeps a summary of a session, or gives
   one to the next: on `SessionStart`, `SessionEnd`, `PreCompact`, `Stop` or `UserPromptSubmit`. If the command doesn't
   show what it does, read the script that it runs. If you can't look somewhere, ask the person whether they have such
   a hook.

## Ask

Show both rows under the table of step 2, with "off until you say yes" beside each:

| What | When | What it costs | Switch |
| --- | --- | --- | --- |
| The pick-up: the new session gets the handoff that you saved, and hears of one that still waits | When a session starts, such as after `/clear` | Free, no AI. The agent reads the handoff: at most 10,000 bytes, about 2,500 tokens. | `handoff.pick_up` |
| The reminder: one line that says it is time for a handoff. The agent may offer one too, when a piece of work is finished. | Once, with your message, when the session is 75% of the way to where it gets shortened | Free, no AI. The agent reads one line about the offer at the start: about 80 tokens. | `handoff.remind` |

Say with them that the pick-up also clears up. A handoff that was used is deleted after 14 days. For one that was never used,
the person is asked first, and with no answer it goes after 30 days.

Then ask, with the figures that the script gave:

**"Shall I switch on the pick-up, the reminder, both or neither? This session gets shortened at about (point) tokens, so the
reminder would come at (figure). Is that right?"**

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
   the settings have no `handoff`, run `python3 <the script> install .` first: an older script stops at a setting it
   doesn't know.
2. If they gave another point than the script did, put it in `handoff.shortened_at`, in tokens. Say that it then counts for
   everyone on the project, and in both tools. If the script's was right, leave the `0`, which looks it up each time.
3. Add the hooks for it that aren't there yet, the way [HOOKS.md](HOOKS.md) says.
4. With a yes to Matt Pocock's `handoff`, run this. In Codex, `codex` goes in place of `claude-code`:

   ```bash
   npx skills@latest add mattpocock/skills --skill handoff -g -a claude-code -y
   ```

   If it fails, say so and go on: `/home-handoff` works without it.

**Done when** both switches say what the person answered, each hook is there once, and
`python3 .home-keeper/home_keeper.py check` says nothing about the settings.

At the end, say how to use it: type `/home-handoff` (`$home-handoff` in Codex), wait until it is saved, then type `/clear`.
It works from the person's next message on, and you haven't seen it work yet.

## Set up already

| Switch | Hooks | Do this |
| --- | --- | --- |
| On | All there | Show its row among what runs here |
| On | One or more missing | Say that the switch does nothing without them, and ask whether to add them. Yes: point 3. |
| Off | Any | Name it as switched off, with what it does in one sentence, and how to ask for it, such as "switch on the reminder". When they do, look and ask as above, for that one. |
| No `handoff` in the settings | Any | It is new here: look, show both rows and ask as above. Yes to one or both: "Switch it on". No to both: change nothing. |
