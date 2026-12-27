# The sweep

After each reply, a second model reads what you just wrote and points at what doesn't belong. It works in Claude Code and
Codex. In any other agent, leave it out.

It is **off until the person says yes to it by itself**, because their text goes to a model and it uses their plan. A yes to
"Is this right?" doesn't cover it. No answer means no.

## Ask

Use the column of the agent you are:

| | Claude Code | Codex |
| --- | --- | --- |
| Model | Claude Sonnet | GPT 6.2 Sol |
| Who sees the text | Anthropic | OpenAI |
| Hooks go in | `.claude/settings.json` | `.codex/hooks.json` |

Show this row under the table of step 2, with "off until you say yes" beside it:

| What | When | What it costs | Switch |
| --- | --- | --- | --- |
| The sweep: does something I just wrote not belong, such as a leftover script, a stray list or a private detail? | After each reply that wrote something new, in the background | Some of your plan: a few thousand tokens each time, read by the model above | `sweep.after_reply` |

Then ask, with the company's name in it:

**"Shall a second model read what I write after each reply? (Company) then sees those files in full, the names of your other
files and the start of your README. It stays off if you say no."**

## Switch it on

Only after that yes:

1. In `.home-keeper/config.json`, set `sweep.after_reply` to `true`. If the settings have no `sweep`, or an older copy of the
   script is in the project, run `python3 <the script> install .` first: the older script stops at a setting it doesn't know.
2. Merge these three hooks into the file from the table, next to any hooks already there:

   | Event | `matcher` | `async` |
   | --- | --- | --- |
   | `Stop` | none | `true` |
   | `UserPromptSubmit` | none | leave out |
   | `PostToolUse` | `Write\|Edit` | leave out |

   Each one has this shape:

   ```json
   {
     "hooks": {
       "Stop": [
         {
           "hooks": [
             {
               "type": "command",
               "command": "[ ! -f \"$CLAUDE_PROJECT_DIR/.home-keeper/home_keeper.py\" ] || python3 \"$CLAUDE_PROJECT_DIR/.home-keeper/home_keeper.py\" hook",
               "async": true
             }
           ]
         }
       ]
     }
   }
   ```

   In Codex the `command` is:

   ```json
   "command": "keeper=\"$(git rev-parse --show-toplevel)/.home-keeper/home_keeper.py\"; [ ! -f \"$keeper\" ] || python3 \"$keeper\" hook"
   ```

   One `PostToolUse` hook with `home_keeper.py` in it is enough. If the check on save put it there, keep that one.
3. In Codex, tell the person: "Codex skips these hooks without a word until you trust them. Trust the project, type
   `/hooks` and trust each one. Do that again whenever they change."

**Done when** the switch is `true`, the file holds all three hooks once, and `python3 .home-keeper/home_keeper.py check`
says nothing about the settings. It starts with the person's next message, so say that you haven't seen it work yet.

## Set up already

| Switch | Hooks | Do this |
| --- | --- | --- |
| On | All three | Show its row among what runs here |
| On | One or more missing | Ask the question above, because switching it on in Git isn't this person's yes to who sees the text. Yes: point 2. No: leave the switch, and say that it does nothing without its hooks. |
| Off, or not in the settings | Any | Name it as switched off, with what it does in one sentence, and how to ask for it, such as "switch on the sweep". When they do, ask the question above. |
