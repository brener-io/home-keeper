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

Once they say that there are no names to keep out, `rules.names` stays `false` and both rows about names are gone from
what you set up. Until they have answered, both rows are in the table.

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
4. If they agreed to the check before sending, add its two hooks, the way [HOOKS.md](HOOKS.md) says.

   Then tell them what this check doesn't see, and gives no warning about: what they type on the server's own website, and
   text sent through an MCP server, with `curl`, by a script or program that sends by itself, or in anything other than an
   issue, a pull or merge request or a comment, such as a release.

5. For each name that is fine here, find the number of its line. For the name Blue Heron in `~/names.txt`, this prints only
   the number:

   ```bash
   grep -n -i -E "^ *Blue Heron *(:|$)" ~/names.txt | cut -d: -f1
   ```

   Then ask the person to type `fine` with those numbers as their whole message, such as `fine 2 5`. Only they can say it, so
   the script turns back an agent that runs it. With the hooks of point 4, their message changes the list, and you are told.
   If you aren't told, or there are no hooks, they run `python3 .home-keeper/home_keeper.py fine 2 5` in this project, in a new
   terminal window that no agent started.

**Done when** `python3 .home-keeper/home_keeper.py check --staged` doesn't say that names weren't checked, and nothing in
the project holds a private name or the place of the list.
