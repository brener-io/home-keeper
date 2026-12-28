# Switch something on

A switch in `.home-keeper/config.json` says what the person wants. A **hook** in your tool's settings makes it run. A switch
without its hook does nothing. So for everything that the person said yes to, in this order, because the command reads the
switches:

1. **The switch.** Set it to `true` in `.home-keeper/config.json`, and keep everything else in there. If its group isn't in the
   settings yet, run `python3 <the script> install .` first: an older copy of the script stops at a switch it doesn't know.
2. **The hooks.** Run this. It adds the hooks of everything that is on to the project's own file, `.claude/settings.json` or
   `.codex/hooks.json`. It keeps what is there, and renews home-keeper's older hooks:

   ```bash
   python3 .home-keeper/home_keeper.py hooks --write
   ```

3. **What it says.** Read it, and do this:

| It says | Do this |
| --- | --- |
| "all there, for" and the switches | Those are on. Say that something is on only when its switch is in this line. |
| "nobody can tell which agent runs this" | Run it again with your name in it: `hooks claude --write` or `hooks codex --write` |
| "left" a hook "as it is" | Pass it on to the person, with the reason it gives |
| The file "can't be read" or "can't be written" | Tell the person which file and why. What needs a hook stays without one until they put that right. |

**Is the command itself refused,** by your tool's permissions or by the person? Then stop at that. Tell the person that the
hooks aren't there yet, which switches do nothing until they are, and the command, so that they can run it in their own
terminal. Which commands you may run is theirs to decide.

**On Windows,** tell the person what the hooks need: "Claude Code runs them in Git Bash, which comes with Git for Windows.
Without it, it can stop every command of the agent. Codex needs the `py` that comes with Python."

**In Codex,** tell the person this once, when nothing more is added: "Codex skips these hooks without a word until you trust
them. Trust the project, type `/hooks` and trust each one. Do that again whenever they change. Then close Codex and start it
again: a session that was open already runs without them."

**Done when** the line "all there, for" names every switch that they said yes to, or the person knows which hooks are missing
and how to add them.
