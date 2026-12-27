# The handoff

`/home-handoff` saves a short note for the next session. Two switches go with it: the **pick-up** gives that note to the next
session by itself, and the **reminder** says when it is time for one. They work in Claude Code and Codex. In any other
agent, leave both out.

Both are **off until the person says yes to them by name**, and each can be turned down by itself. A yes to "Is this right?"
covers neither. No answer means no.

## Look

1. **The skill.** Look for `<this skill's folder>/../home-handoff/SKILL.md`. If it isn't there, say that `home-handoff` has to
   be installed first, the same way as this skill, and leave out the rest of this file.
2. **The point.** `python3 <this skill's folder>/../home-repair/home_keeper.py handoff point` says where this session gets shortened, and when the reminder comes.
   Codex only writes that down after the first answer. So if it can't say, run it once more just before you show the table.
3. **Matt Pocock's `handoff`.** `/home-handoff` follows it for the text, and works without it too. Step 2 of that skill has
   the command that finds it, and three signs that a skill is his. One of them is enough.
4. **A handoff hook of their own.** Look at the hooks that this person has already:
   - Claude Code: `settings.json` in `~/.claude`, `settings.json` and `settings.local.json` in the project's `.claude`, and
     `hooks/hooks.json` of the plugins that are switched on
   - Codex: `hooks.json` and the `[hooks]` in `config.toml`, both in `~/.codex`, and the project's `.codex/hooks.json`

   These files can hold passwords and keys, and what you read goes to the company behind your model. So take out only the
   hooks, with a command such as this one, and never open the whole file:

   ```bash
   python3 -c 'import json, os, sys; [print(f, json.dumps(json.load(open(f)).get("hooks"))) for f in sys.argv[1:] if os.path.isfile(f)]' ~/.claude/settings.json .claude/settings.json .claude/settings.local.json
   ```

   For `~/.codex/config.toml`, which isn't JSON:

   ```bash
   awk '/^\[/ { on = /^\[+hooks/ } on' ~/.codex/config.toml
   ```

   Nothing printed, or `null`, means that there are no hooks there: go on.

   **If the command is refused, stop there.** Leave the file closed to your other tools and commands too, and ask the person with
   the question about the handoff: "Do you have a hook of your own that keeps or gives a summary of a session?"

   Look for a hook that does that, on `SessionStart`, `SessionEnd`, `PreCompact`, `Stop` or `UserPromptSubmit`. If the
   command doesn't show what it does, read the script that it runs.

## Ask

Both rows are in the table of step 2 of [SKILL.md](SKILL.md). Show them in full.

Say under the table that the pick-up also clears up. A handoff that was used is deleted after 14 days. For one that was never
used, the person is asked first, and with no answer it goes after 30 days.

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
   the settings have no `handoff`, first run
   `python3 <this skill's folder>/../home-repair/home_keeper.py install .`, which puts the new script in the project. The
   copy in `.home-keeper` is the old one: it can't renew itself, and stops at a setting it doesn't know.
2. If they gave another point than the script did, put it in `handoff.shortened_at`, in tokens. Say that it then counts for
   everyone on the project, and in both tools. If the script's was right, leave the `0`, which looks it up each time.
3. Add the hooks for it that aren't there yet, the way [HOOKS.md](HOOKS.md) says. The pick-up needs `SessionStart`,
   `UserPromptSubmit` and `Stop`. The reminder needs the first two.
4. With a yes to Matt Pocock's `handoff`, run this. In Codex, `codex` goes in place of `claude-code`:

   ```bash
   npx skills@latest add mattpocock/skills --skill handoff -g -a claude-code -y
   ```

   If it fails, say so and go on: `/home-handoff` works without it.

**Done when** both switches say what the person answered, each hook it needs is there once,
`python3 .home-keeper/home_keeper.py check` says nothing about the settings, and you told the person how they make a
handoff, as step 4 of [SKILL.md](SKILL.md) says.

## Set up already

| Switch | Hooks | Do this |
| --- | --- | --- |
| On | All there | Show its row among what runs here |
| On | One or more missing | Say that the switch does nothing without them, and ask whether to add them. Yes: point 3. |
| Off | Any | Name it as switched off, with what it does in one sentence, and how to ask for it, such as "switch on the reminder". When they do, look and ask as above, for that one. |
| No `handoff` in the settings | Any | It is new here: look, show both rows of the table in step 2, with what they cost, and ask as above. Yes to one or both: "Switch it on". No to both: change nothing. |
