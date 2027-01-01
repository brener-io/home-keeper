# Git hooks that are there already

For a project with a hook manager, with a hook of somebody else, or where Git looks for hooks in another folder.

## Look

`git config core.hooksPath` shows two exceptions:

- **A folder inside the project** belongs to a hook manager. The hook files are then the ones that the manager keeps in Git,
  such as `.husky/pre-commit` and `.husky/commit-msg` for Husky, even though `install` prints another path. Git copies these,
  so everybody on the project gets the commit check with them.
- **A folder outside the project** is shared by every project on this computer that uses it. The commit check does nothing in a
  project without home-keeper.

## In the plan

Add a line under the table for each hook file that would get an extra line, so that they can turn down one of them: its path,
whose it is, and who else uses that hook.

## Set it up

If they turned down the look at each commit, leave the hook file as it was.

**Each hook file needs a yes of its own, by name, before the line goes in,** whether the script puts it in or you do. A yes to the
plan counts for the files that it named. Ask about any other file now: say its path, that it gets one extra line, and who else
uses that hook. That is everybody on the project when Git copies the file, and each project on this computer that uses a shared
folder. Until that yes the file stays as it is, and the person hears that the check is off there.

Then `install` says one or two of these:

- **A command with `--into-own-hooks` and the names of hooks:** it is only for after the yes. Leave out each hook without one, and
  run it for the others. It adds one line to each, or renews an older one, and keeps the rest.
- **Why it can't, with the line itself:** after the yes, put that line in yourself, near the top of the hook file that Git copies.
  In a hook that isn't a shell script, let it start the same command in its own language. Somebody changed home-keeper's line?
  Say so in the question. The person has nothing to paste: show them what you changed.
- **"Git ignores that hook", with a `chmod` command:** the hook is switched off, maybe on purpose. Say what the hook does, and
  ask whether all of it may be switched on. After that yes, run the command and `install` again. Otherwise the check is off.
