# Private names during setup

A private name is one that must stay out of this project, such as a client or another project. The person keeps one list of
them, for all their projects. A commit that adds one waits, in warn mode too. So does an issue, a pull or merge request or a
comment that you are about to send, in Claude Code and Codex.

**The list stays closed.** What you read goes to the company behind your model. Everything below works without opening it.

## The list on this computer

`git config --type=path --get home-keeper.names` prints its place. Look only whether that file is there:

| The list is | What you saw |
| --- | --- |
| **There** | A place, and the file is there |
| **Missing** | A place, and no file |
| **Not made yet** | No place |

## What to ask

**"Which names must stay out of this project?"** What goes with it depends on the list:

- **Not made yet:** ask for the names, such as clients, people and other projects, and which of them are fine here. Ask
  where to keep the list too. Suggest `private-names.txt` in a folder that is backed up already and outside every
  project: look for one on this computer, such as iCloud Drive, Dropbox or OneDrive. Say that names typed here go to the
  company behind your model, and that they can write them into the file themselves instead.
- **Missing:** say that this computer doesn't have the list, and that commits go in unchecked until it does. Ask where it
  is now, or for the names again.
- **There:** say that this project will use it too, and ask which names on it are fine here. They can leave that open,
  because the first commit that adds one asks.

With no names to keep out, the rows for commits and for the check before sending leave the table, and `rules.names` stays `false`.

## Set it up

With names to keep out, once the person has answered. Their answer about a missing list is enough. If they put the list
back in its place, only the last check below is left to do.

1. A new list goes in the place they chose. It starts with this line, and each name gets a line below it. If they write the
   names themselves, make the file with only this line, and wait until they say that it is done.

   ```text
   # Private names, one on each line. After a colon: the projects where it is fine.
   ```

2. For a new place, run `git config --global home-keeper.names`, followed by the full path of the list.
3. Set `rules.names` to `true` in `.home-keeper/config.json`.
4. For each name that is fine here, find the number of its line. For the name Blue Heron in `~/names.txt`, this prints only
   the number:

   ```bash
   grep -n -i -E "^ *Blue Heron *(:|$)" ~/names.txt | cut -d: -f1
   ```

   Then run `python3 .home-keeper/home_keeper.py fine` with that number. The script writes the project's name in the list
   in the form that it needs, so leave that to it.
5. If they agreed to the check before sending, merge its hook into the settings file of the agent you are, next to any hooks
   already there. The command first looks if the script is there, because without it the agent could run no command at all on
   a branch without home-keeper.

   Claude Code, in `.claude/settings.json`:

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

   Codex, in `.codex/hooks.json`:

   ```json
   {
     "hooks": {
       "PreToolUse": [
         {
           "matcher": "Bash",
           "hooks": [
             {
               "type": "command",
               "command": "keeper=\"$(git rev-parse --show-toplevel)/.home-keeper/home_keeper.py\"; [ ! -f \"$keeper\" ] || python3 \"$keeper\" hook"
             }
           ]
         }
       ]
     }
   }
   ```

   In Codex, tell the person that this does nothing yet, and gives no warning about it: they have to trust the project, then
   type `/hooks` and trust this hook, and again whenever it changes.

   Tell them what this check doesn't see: what they type on the server's own website, and text sent through an MCP server,
   with `curl` or by a script.

**Done when** `python3 .home-keeper/home_keeper.py check --staged` doesn't say that names weren't checked, and nothing in
the project holds a private name or the place of the list.
