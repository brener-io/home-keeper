# The third extra: the copy stays up to date

home-keeper sits in each project as a copy, and the skills on this computer bring newer versions. With this switch, a session
that starts puts the newer version in the place of the older copy by itself. Nothing else here changes files without asking each
time, so only a yes after the message below counts.

## Look

Run `python3 <the script> version`. If the copy is older or was changed, settle that first, the way
[SET-UP-ALREADY.md](SET-UP-ALREADY.md) says: an older copy doesn't know this switch. The lines after the one about the copy
say how newer versions get to this computer:

| It says | The last point of the message |
| --- | --- |
| "reach Claude Code by themselves" or "reach Codex by themselves" | "Newer versions already reach [that tool] by themselves." |
| "don't reach Claude Code by themselves yet" | "**Newer versions don't arrive by themselves yet.** For that, you type `/plugin`," and the rest of what the line says. |
| "can't reach Claude Code by themselves, because" | "**Newer versions can't arrive by themselves here,** because" and the rest of what the line says, with its commands or steps. |
| "can't find out whether Claude Code's own updates are on" | "**I can't tell whether newer versions arrive by themselves here,** because" and the rest of what the line says. |
| "get newer only by hand" | "**Newer versions can't arrive by themselves here.** You bring them in with `npx skills update`, and after that the copy follows." |
| Nothing about it | "**Newer versions can't arrive by themselves here,** because I don't find home-keeper among the skills on this computer." |

With more than one of these, give the point for each. The person takes the steps in Claude Code's screens and settings: leave
those settings as they are. For Claude Code, add that nothing is shown when fetching fails.

Then run `GIT_TERMINAL_PROMPT=0 git ls-remote https://github.com/brener-io/home-keeper`. **In Codex,** ask for permission to run
it outside the sandbox, which keeps the network closed. If it fails, add what Git said. The project is public, so this address
needs no sign-in. `git ls-remote --get-url https://github.com/brener-io/home-keeper` shows the address that Git uses here:

- **The same one:** this computer couldn't reach GitHub just now.
- **Another one,** such as `git@github.com:brener-io/home-keeper`: a setting of Git here changes it, and that address needs a
  sign-in, such as an SSH key that GitHub knows.

## Ask

Send this, with the last point from that table:

```markdown
**Extra 3 of 3: home-keeper stays up to date in this project.** It is off until you say yes.

- When a session starts and this computer has a newer version, that one takes the place of the copy here. One line tells you
  the old and the new version.
- I never commit it by myself. Your settings, hooks and rules stay as they are. If it gets in the way of a pull, that line
  also says how to put the old one back.
- If the branch that you pull from has a newer one already, you only hear that. In an added worktree nothing is replaced.
- It is tried here first. If it doesn't work, the old one stays, and you hear why.
- If somebody changed the copy, nothing is replaced and I ask you.
- It is free, and it counts for everybody who works on this project.
- [the last point]

**Do you want that?**
```

## Switch it on

Only after a yes to the message above. If you asked in other words, that yes doesn't count: send this message now, and wait.

1. Switch on `setup.renew_copy`, the way [HOOKS.md](HOOKS.md) says.
2. Tell them how to stop it: `setup.renew_copy` to `false`, or ask you.
3. Go on with step 6 of [SKILL.md](SKILL.md) in this same reply. This was the last extra.

**Done when** [HOOKS.md](HOOKS.md) is done for it, and the person knows whether newer versions arrive here by themselves.
