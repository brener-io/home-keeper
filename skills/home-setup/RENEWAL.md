# The fourth extra: the copy stays up to date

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
| "don't reach Claude Code by themselves yet" | "**Newer versions don't arrive by themselves yet.** For that, you type `/plugin`," and the rest of what the line says. Only the person can do this. |
| "get newer only by hand" | "**Newer versions can't arrive by themselves here.** You bring them in with `npx skills update`, and after that the copy follows." |
| Nothing about it | "**Newer versions can't arrive by themselves here,** because I don't find home-keeper among the skills on this computer." |

With more than one of these, give the point for each. For Claude Code, add that fetching needs a Git sign-in which this
computer remembers, for as long as home-keeper is private (`gh auth login`, then `gh auth setup-git`), and that nothing is
shown when fetching fails.

## Ask

Send this, with that last point:

```markdown
**Extra 4 of 4: home-keeper stays up to date in this project.** It is off until you say yes.

- When a session starts and this computer has a newer version, that one takes the place of the copy here. One line tells you
  the old and the new version.
- I never commit it by myself. Your settings, hooks and rules stay as they are.
- It is tried here first. If it doesn't work, the old one stays, and you hear why.
- If somebody changed the copy, nothing is replaced and I ask you.
- It is free, and it counts for everybody who works on this project.
- Newer versions already reach Claude Code by themselves.

**Do you want that?**
```

## Switch it on

Only after a yes to the message above. If you asked in other words, that yes doesn't count: send this message now, and wait.

1. Switch on `setup.renew_copy`, the way [HOOKS.md](HOOKS.md) says.
2. Tell them how to stop it: `setup.renew_copy` to `false`, or ask you.
3. Go on with step 6 of [SKILL.md](SKILL.md) in this same reply. This was the last extra.

**Done when** [HOOKS.md](HOOKS.md) is done for it, and the person knows whether newer versions arrive here by themselves.
