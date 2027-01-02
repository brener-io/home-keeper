# In Codex: one question for what belongs together

For a try-out in Codex, while it is made, kept or taken out. Your sandbox reads everything, and writes only in the project and in
temporary folders. Git's own folder `.git`, `.codex`, `<folder>` beside the project and the network are closed in it, so a command
that needs one of those asks the person for permission. Somebody who has to click yes too often stops reading what it is for.
Their permissions stay as they set them: you ask less by bringing work together.

- **Reading runs in the sandbox,** in `<folder>` too: `cat`, `git status`, `log`, `diff`, `show` and `grep`, the project's tests, and
  home-keeper's `check`, `try-out` by itself, `plan`, `result` and `compare`, and `keep`, `remove` and `uninstall` without `--apply`.
- **What writes goes in one question,** joined with `&&`, when nothing between the commands is for the person to choose. Check first
  all that the sandbox lets you, so that one command finishes it.
- **Home-keeper's own commands do their own work,** exactly as these pages or the script print them: `start`, `keep --apply`,
  `remove --apply`, `install` and `hooks codex --write`. They write down what a later command looks for, and only in this project.
- **The newest work from the Git server** comes in one command with the look or the step that needs it, such as
  `git fetch; python3 <the script> try-out keep`. It counts until the session ends, or until you waited for somebody else.
- **A question of its own, always:** what deletes something, and what goes to a server. `remove --apply`, `uninstall --apply`,
  `send --apply`, `send --delete --apply` and `git push` each stand alone.
- **Each question says in plain words what the command does,** and what stays as it is: "May I put the finished clean-up in the
  separate folder? Your own files stay as they are."

**Before the first question of a session,** say once how many will come, and what for: "Codex will ask for your permission about
[2] times now, each time because I write in the separate folder or in Git's own folder. If you keep the result, about [5] more
follow." Making a try-out takes 2, one more when Codex asks about deleting the temporary copy, and one more for a copy on the Git
server. Keeping it takes 4, and the rest of setup 1 or 2. Newer work of somebody else takes 1 or 2 more.

**Permission is refused or can't be asked?** Stop. Say which command it was, and what the person can do.

## Make it: the work in a copy

`start` and the first look of "A copy on the Git server" share a question:
`python3 <the script> try-out start --plan <the file> && python3 <the script> try-out send`.

Each change in `<folder>` would be a question. So do steps 3 and 4 of [TRY-OUT.md](TRY-OUT.md) in `<copy>`, where you can write and
commit without one. It is `${TMPDIR:-/tmp}/<the name of <folder>>`, so that a later session finds it:

```bash
git clone --quiet --branch <branch> <folder> <copy>
name=$(git -C <folder> config user.name) && git -C <copy> config user.name "$name"
email=$(git -C <folder> config user.email) && git -C <copy> config user.email "$email"
git -C <copy> config core.hooksPath "$(git -C <folder> rev-parse --path-format=absolute --git-path hooks)"
```

A name or address that isn't set stays that way: Git makes one up, as in `<folder>`. The last line lets the project's own
hooks look at each commit. In those two steps:

- Read `<copy>` for `<folder>`, and `origin/<starting point>` for the starting point. Your fact list stays beside it, as
  `<copy>-facts.md`.
- `compare` doesn't see the copy yet. The notes that changed are in
  `git -C <copy> diff --name-status origin/<starting point> <branch>`.
- Put right what the fresh agent found before you go on.

Then one question brings all of it in:

```bash
git -C <folder> fetch --quiet <copy> <branch> &&
  git -C <folder> merge --quiet --ff-only --no-overwrite-ignore FETCH_HEAD
```

Git stops when a file in `<folder>` is in the way, also one that it ignores. Ask where that one can go, then do it again.

**Done when** `git -C <folder> log -1` shows the last commit of `<copy>`, and `git -C <copy> status --short` shows nothing. Delete
`<copy>` and its fact list then, in the sandbox. Codex can ask about that by itself, and that question stays. From step 5 on, the work is in `<folder>`.

**Stopped halfway?** Numbers that are done can be in the copy, where `try-out` doesn't see them. So before you tell the person how
far it is, run `git -C <copy> fetch --quiet`, and look at `git -C <copy> log --oneline origin/<branch>..` and
`git -C <copy> status --short`. Look the same way at `<copy>-2` when there is one. Those numbers count as done: go on there with
the next one. "Keep only what is done" and "Decide" bring them in first. Is there no copy? Make a new one: what was only in the
old one is done again. Does `<folder>` have commits that the copy lacks, or does `git -C <copy> remote get-url origin` name another folder?
Leave that copy, and make a new one with `-2` behind its name.

**A change in `<folder>` after that,** such as a note that Git can't join: write each new text in a temporary folder, then put them
in place, commit and look again with one command.

## Keep it: the rest of setup

In step 4 of [KEEP.md](KEEP.md) the settings are there already, and the sandbox lets you write them. Fill them in first, `setup.done`
too. `install` is only for the hooks by then, so it can share a question with the rest. Name after `--into-own-hooks` only the hooks that
got a yes, and add the last line only when they asked for a commit:

```bash
python3 <the script> install . --into-own-hooks pre-commit &&
  python3 .home-keeper/home_keeper.py hooks codex --write &&
  git add .home-keeper .codex/hooks.json &&
  git commit --only -m "<message>" -- .home-keeper .codex/hooks.json
```

`--only` leaves out what the person had put ready for a commit of their own.
