# The rules for agents

Setup adds up to three lines to them, in this order: private details, ideas, tests. This page has what differs when they are
closed, and the line about tests.

## Closed rules

They are **closed** when the file is a link to one outside this repo, which other projects share, and for each line that would
take them over their limit. Count each line together with those before it. A line that they are closed for stays out: the
person gets it to add.

- **In the plan,** add a line under the table: that they are closed, why, for which lines, and that the person gets those at
  the end.
- **When you set it up,** keep each of those lines for the person, also the one about private details that `install` then
  prints.

## The line about tests

Look for test files, and for what the rules for agents, and the files they import, say about when to run tests. Offer the line
only when there are tests and the rules say nothing about when. Any such line counts, also one that says something else: the
person chose it.

```text
At a commit, run only the tests of what you changed. Run all of them once, when the work is finished, before a pull request.
```

- **In the plan,** add under the table: "I also add a line to the rules for agents, so that less time goes to tests:" and then
  the line itself. It belongs to "Is this right?", and they can turn it down like a row.
- **When you set it up,** and they didn't turn it down, add it to the rules for agents as it is here. Closed rules: keep it for
  the person.
