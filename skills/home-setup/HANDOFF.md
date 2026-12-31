# The handoff that saves itself

A part of the plan, and of the one yes to it. One switch turns it on: `handoff.save_by_itself`. The agent then saves a handoff
shortly before the session is shortened, and gets it back afterwards. That is also what two older switches do, `handoff.pick_up`
and `handoff.remind`, so nobody needs those beside it.

## Look

1. **The skill.** Look for `<this skill's folder>/../home-handoff/SKILL.md`. If it isn't there, nothing can be saved: leave the
   handoff out of the plan, and say there that `home-handoff` has to be installed first, the same way as this skill.
2. **The point.** `python3 <the script> handoff point` says where this session gets shortened, and when the agent would save.
3. **Matt Pocock's `handoff`.** `/home-handoff` follows it for the text, and works without it too. Step 2 of `home-handoff`
   has the command that finds it, and three signs that a skill is his. One of them is enough. Run that command as it is: it
   also looks in the person's home folder, where his skill mostly is.
4. **Old handoff hooks.** `python3 <the script> handoff hooks` lists each hook about a handoff that isn't HomeKeeper's: the
   project's, the person's own and those of plugins, in Claude Code and in Codex. It says where each one is, when it runs,
   what it does and how to switch it off. Those settings and scripts can hold passwords and keys, and what you read goes to
   the company behind your model. So go by what it prints, and leave the files themselves closed.

**Done when** you have the point or know that the script can't say it, know whose `handoff` skill is there, and have the list
of old handoff hooks or the line that there is none.

## In the plan

Step 2 of [SKILL.md](SKILL.md) has the paragraph, "The handoff saves itself". Fill in both figures, and change it only for what
applies:

- **The script couldn't say the point:** in the place of the figures, say that you can't see at how many tokens this session gets
  shortened, and ask for that number. Without it nothing is saved by itself, and they get back only what they save with
  `/home-handoff`.
- **`handoff.remind` is on already:** add that this takes the place of the reminder, so the line that tells them to type
  `/home-handoff` goes.
- **There are old handoff hooks:** add **"You already have hooks for this:"** and every `Old hook` line, each as one plain
  sentence with its number: its file, when it runs, what it does, what else it does, and how to switch it off. Where nobody can
  tell what they do, put those of one file together in one sentence, with their numbers, and ask what they are for. Say that
  with this on, one session can get two handoffs. Where the line says that its script can stay quiet, say that you ask about
  that one after the setup, and in Codex once the hooks are trusted. The others they switch off themselves.
- **The script was refused, or couldn't look in a file:** ask "Do you have a hook of your own that keeps or gives a summary of
  a session?"
- **Matt Pocock's `handoff` isn't there:** add a question after the other two: **"Shall I also install Matt Pocock's `handoff`,
  for you and not for this project? It says how to write a good note."**, with the command from
  [Switch it on](#switch-it-on). If they have another skill named `handoff`, that command would write over it: leave out the
  question, and say why.
- **You are Codex:** write `$home-handoff`. Add that the note comes with the first message after `/clear`, and that Codex runs
  none of this until they trust the hooks, once, and restart Codex: you say how at the end.

## Switch it on

Steps 3 and 4 of [SKILL.md](SKILL.md) do this with the rest. After "without the handoff", only point 3 can still apply.

1. **In the settings,** set `handoff.save_by_itself` to `true`. If `handoff.remind` is `true`, set that one to `false`.
2. **The point.** If they gave another one than the script did, put it in `handoff.shortened_at`, in tokens. Say that it then
   counts for everyone on the project, and in both tools. If the script's was right, leave the `0`, which looks it up each
   time. If nobody knows it, say in step 6 that nothing is saved by itself until `handoff.shortened_at` has that number.
3. **With a yes to Matt Pocock's `handoff`,** run this. In Codex, `codex` goes in place of `claude-code`:

   ```bash
   npx skills@latest add mattpocock/skills --skill handoff -g -a claude-code -y
   ```

   If it fails, say so and go on: `/home-handoff` works without it.

**Done when** `python3 .home-keeper/home_keeper.py handoff hooks` says that the automatic handoff is switched on and its hooks are
there, or the person knows what is missing.

## Old scripts, one at a time

For each `Old hook` line that says its script can stay quiet. Step 5 of [SKILL.md](SKILL.md) sends you here.

**Did they say already that every old hook stays as it is?** Then ask about none of them, and go on with what comes next.

**First make sure that HomeKeeper can save here.** The old script goes quiet by the project's switch alone, so without one of
these nothing saves a handoff any more:

- `handoff.save_by_itself` is on, and its hooks are there
- `handoff point` gave a point, or `handoff.shortened_at` has one
- the skill `home-handoff` is there
- in Codex, the hooks are trusted. A session where they are began with a line from home-keeper, and right after a first setup
  none did

**Is one missing?** Then ask about no script now. Say which one it is, that the old scripts go on as they are, and that you ask
once it is there: they start this skill again, in Codex after they trusted the hooks and restarted it. That settles these
scripts for now, so go on with what comes next.

1. Run `python3 .home-keeper/home_keeper.py handoff quiet NUMBER`. What it prints is all you need of the script. If a line there
   begins with "That is so", one is missing after all.
2. End your reply with the file, every line that it prints for it, and the question about that one script. Then wait. Each script
   needs its own yes, after its own lines.
3. **The script goes quiet in the other tool too.** Say so right before the question, unless you are Codex and HomeKeeper's hooks
   are in `.claude/settings.json`. In Claude Code: "If you also work here in Codex: it goes quiet there too, and nothing saves a
   handoff there until you run `$home-setup` in Codex and trust the hooks." With the hooks in `.codex/hooks.json` already, only
   the trust is left to say. In Codex: "... in Claude Code until you run `/home-setup` there."
4. **With a yes,** run the `--apply` command that it ended with, and pass on where the copy is and how to undo it. **Without
   one,** or when it says that nothing was changed, say how to switch that hook off.

**Done when** each of these scripts has its own answer, or the person knows what has to be there before you ask.
