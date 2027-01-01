# Git hooks that are there already

For a project with a hook manager, with a hook of somebody else, or where Git looks for hooks in another folder.

## Look

`git config core.hooksPath` shows two exceptions:

- **A folder inside the project** belongs to a hook manager. The hook files are then the ones that the manager keeps in Git,
  such as `.husky/pre-commit` and `.husky/commit-msg` for Husky, even though `install` prints another path. Git copies these,
  so everybody on the project gets the commit check with them.
- **A folder outside the project** is shared by every project that uses it. The commit check does nothing in a project without
  home-keeper, but tell the person that it goes there.

## In the plan

Add a line under the table: somebody else's hook is there, or a hook manager, and which file gets an extra line.

## Set it up

If they turned down the look at each commit, leave the hook file as it was. Otherwise `install` says one of these:

- **A command with `--into-own-hooks`:** run it when the person said yes to a line in that hook file, in the plan or in your
  question. It adds one line, and keeps the rest of the hook.
- **Why it can't, with the line itself:** put that line in yourself, near the top of the hook file that Git copies. In a hook that
  isn't a shell script, let it start the same command in its own language. Ask first when somebody changed home-keeper's line.
  The person has nothing to paste: show them what you changed.
