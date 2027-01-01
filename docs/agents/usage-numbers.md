# How much HomeKeeper is used

For the question "how many people use HomeKeeper?", and for whoever changes what the guide says about `npx skills`.

**Nobody knows how many.** HomeKeeper sends no usage reports, and the owner decided to keep it that way. Three numbers show
interest. Look all three up each time, and give each one with what it leaves out. Keep them apart: one person can be in all
three.

## Installs, counted by skills.sh

Open <https://www.skills.sh/brener-io/home-keeper>, or ask for the installs of each skill:

```sh
curl -sL "https://www.skills.sh/api/search?q=home&owner=brener-io&limit=20"
```

An empty list, with a page that answers 404, means that skills.sh shows no installs yet. That was so on 2027-01-01. The
makers don't describe this address. If it stops working, use the page.

- **The total adds up the skills.** Somebody who takes all five counts as five, so the highest count of one skill is nearer to
  the number of installs.
- **Installing again counts again.** Only repeats within about an hour are left out.
- **Not in it:** the plugin in Claude Code or Codex, a plain `git clone`, whoever switched counting off, and installs from
  before 2027-01-01, when the project was private. `npx skills update` doesn't say which skills it updated.

When you try `npx skills` yourself, put `DISABLE_TELEMETRY=1` before it, so that we don't count ourselves.

## Visitors and downloads, counted by GitHub

This needs an account that may push to the project:

```sh
gh api repos/brener-io/home-keeper/traffic/views
gh api repos/brener-io/home-keeper/traffic/clones
```

`count` is every time, and `uniques` is how many different visitors or downloaders. Lead with `uniques`.

- **Only the last 14 days,** in UTC, and today can be missing. Older days are gone, because nobody saves them.
- **Our own work is in it.** Each test run downloads the project, so on 2027-01-01 there were far over a hundred downloads
  by only a few downloaders. Days before that date are all our own.
- **A download isn't a user.** `npx skills` downloads the project too, so one install can be in both numbers. GitHub doesn't
  say which program a download came from.

## What people report

Issues from people outside the project, without pull requests:

```sh
gh api --paginate "repos/brener-io/home-keeper/issues?state=all&per_page=100" --jq '.[]
  | select((.pull_request | not) and (.author_association | IN("OWNER", "MEMBER", "COLLABORATOR") | not))
  | "\(.number) \(.created_at) \(.title)"'
```

No output means none, as on 2027-01-01. It doesn't count who had a problem and said nothing, and a report needs a GitHub
account.

## What none of them shows

Which parts people use, whether they still use it, and how many installed the plugin in Claude Code or Codex.

## What `npx skills` sends

The guide tells people this in `docs/guide/what-it-costs.md`. Its makers' pages disagree, so read them all again before you
change it. Read on 2027-01-01, with version 1.13.1:

| Where | What it says is sent | How to switch it off |
| --- | --- | --- |
| [Page about the command](https://www.skills.sh/docs/cli) | Skill name, skill files and time. "No personal or device information". | `DISABLE_TELEMETRY=1` |
| [Questions](https://www.skills.sh/docs/faq) | Only totals of installs, no "identifying data" | Points to the page above |
| [Privacy](https://www.skills.sh/privacy) | Also the agent's name, and a fingerprint made from the IP address and the connection, thrown away after the hourly count | Points to the page above for a flag, which isn't there. Says that nothing else changes. |
| [README](https://github.com/vercel-labs/skills#telemetry) | "Anonymous usage telemetry" | `DISABLE_TELEMETRY=1` or `DO_NOT_TRACK=1`. Both also stop the security check. |
| [The code](https://github.com/vercel-labs/skills/blob/main/src/utils/telemetry.ts) | Also its own version, whether it runs in CI, and whether the install is for all projects. Removals, updates and search words are sent too. | Those two, `--no-telemetry`, or `telemetry: false` in its global settings |

We tried two of them, and wrote down each web address that the program asked for. With `DISABLE_TELEMETRY=1` it asked
skills.sh for nothing. With `--no-telemetry` it still sent the names of the project and the skill, for the security check. That
is why the guide gives the first one.
