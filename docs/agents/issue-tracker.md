# Issue tracker: GitHub

Specs and tickets for this repo are GitHub issues. Use the `gh` CLI, which finds the repo by itself inside a clone.

- **Create**: `gh issue create --title "..." --body-file <file>`
- **Read**: `gh issue view <number> --json number,title,body,labels,comments`
- **List**: `gh issue list --state open --json number,title,labels`
- **What can start now**: `gh issue list --search "label:ready-for-agent -is:blocked -has:sub-issue -linked:pr"`. It leaves out
  specs that have tickets, tickets that wait for another one, and tickets that a pull request is finishing. The list has no
  order. Before you name a ticket as next, read it, because it can also wait for something outside the tracker, such as a few
  days of use. Then look at `git worktree list`, because somebody can be building it already.
- **Put a ticket under its spec**: `gh issue create --parent <spec>`
- **Say what it waits for**: `gh issue create --blocked-by <n>,<n>`. A ticket is no longer blocked when all of those are closed.
- **Comment**: `gh issue comment <number> --body "..."`
- **Label**: `gh issue edit <number> --add-label "..."`
- **Close**: comment with the reason first, then `gh issue close <number>`
- **Close with a pull request**: its text names every ticket that it finishes, each with `Closes` before the number, such as
  `Closes #12, closes #15`. GitHub closes them when it is merged into `main`.

"Publish to the issue tracker" means create a GitHub issue, once the owner has seen it and said yes.
"Fetch the relevant ticket" means read it as above.

`ready-for-agent` marks a spec or ticket the owner has agreed.
Keep private details and other projects out of issues, because this repo may go public.
