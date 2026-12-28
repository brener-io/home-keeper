# The hooks

A hook makes the agent run home-keeper by itself. Add only the ones for what the person said yes to:

| For | Event | `matcher` | `async` | Works in |
| --- | --- | --- | --- | --- |
| The check on save | `PostToolUse` | `Write\|Edit` | leave out | Claude Code |
| The check before sending, both | `PreToolUse` | `Bash` | leave out | Claude Code, Codex |
| | `UserPromptSubmit`, for the person's `fine 2` | none | leave out | |
| The sweep, all three | `Stop` | none | `true` | Claude Code, Codex |
| | `UserPromptSubmit` | none | leave out | |
| | `PostToolUse` | `Write\|Edit` | leave out | |
| The pick-up of a handoff, all three | `SessionStart` | none | leave out | Claude Code, Codex |
| | `UserPromptSubmit` | none | leave out | |
| | `Stop`, in both tools: it brings home a handoff that was saved in a worktree | none | `true` | |
| The reminder, both | `SessionStart` | none | leave out | Claude Code, Codex |
| | `UserPromptSubmit` | none | leave out | |
| The review, all three | `PreToolUse` | `Bash\|Skill` | leave out | Claude Code, Codex |
| | `UserPromptSubmit`, for a review that the person starts | none | leave out | |
| | `SessionStart`, for code that waits | none | leave out | |

Merge them into the settings file of the agent you are, next to any hooks already there. One hook with `home_keeper.py`
in it is enough for each event, whatever it is for. The check on save and the sweep share `PostToolUse`, for example, and
everything but the check on save shares `UserPromptSubmit`.

The command is the same for every hook. It first looks if the script is there, because without it the agent could run no
command at all on a branch without home-keeper.

**Claude Code**, in `.claude/settings.json`. This is the first one for the check before sending:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          {
            "type": "command",
            "command": "[ ! -f \"$CLAUDE_PROJECT_DIR/.home-keeper/home_keeper.py\" ] || python3 \"$CLAUDE_PROJECT_DIR/.home-keeper/home_keeper.py\" hook"
          }
        ]
      }
    ]
  }
}
```

`async` goes beside `command`, and `matcher` stays out where the table says none.

**Codex**, in `.codex/hooks.json`, has the same shape with this command:

```json
"command": "keeper=\"$(git rev-parse --show-toplevel)/.home-keeper/home_keeper.py\"; [ ! -f \"$keeper\" ] || python3 \"$keeper\" hook"
```

In Codex, tell the person: "Codex skips these hooks without a word until you trust them. Trust the project, type `/hooks`
and trust each one. Do that again whenever they change. Then close Codex and start it again: a session that was already open
when the hooks were added runs without them."

When you think that you are done, run this on the file you changed, here for Codex. It stops with an error if the file isn't
there or isn't valid JSON:

```bash
python3 -c 'import json, sys; [print(event, json.dumps(hooks)) for event, hooks in json.load(open(sys.argv[1]))["hooks"].items()]' .codex/hooks.json
```

For the pick-up and the reminder, also run `python3 .home-keeper/home_keeper.py handoff hooks`. It names each hook that is
missing or runs another command than the one above, and then ends with an error.

**Done when** the first printed each hook you came for, once, and the second ended without an error. Until then the switch does
nothing, whatever the settings say, and a hook with a command of your own making can stop every message of the person.
