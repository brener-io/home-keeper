# When something goes wrong

[Back to the front page](../../README.md)

Your work is held up, or a file that you needed is gone. Or HomeKeeper, the add-on that keeps the notes in your project tidy, says
nothing at all. Look for what you notice, and read only that part.

| What you notice | Go to |
| --- | --- |
| I can't save my work with Git | [A commit is stopped](#a-commit-is-stopped) |
| A file that I needed was cleaned up | [Get a cleaned-up file back](#get-a-cleaned-up-file-back) |
| It never says anything, or it says that something wasn't checked | [It does nothing](#it-does-nothing) |
| It keeps complaining about a file that is fine | [It is wrong about a file](#it-is-wrong-about-a-file) |
| It is in my way | [Pause it](#pause-it) or [take it out](#take-it-out) |
| It missed something | [What it can't do](#what-it-cant-do) |

**A few words first:**

- **AI helper:** the program that works on your project with you, such as Claude Code or Codex. HomeKeeper's messages call it an
  "agent".
- **Note:** a text file in your project that tells your helper how things work.
- **Git:** the program that keeps the history of your project. A **commit** saves a step in it. A **push** sends those steps to a
  website such as GitHub.
- **Terminal:** a window for typed commands. Type the commands on this page there, in the folder of your project.
- **List of private names:** names that must stay out of your project, such as those of customers. You have one only if you [made
  it](private-names.md).
- **Second model:** another AI, which reads along with your helper. It is off until you [switch it on](check-after-each-reply.md).
- **Settings file:** `.home-keeper/config.json`, a text file in your project. Your helper can change it for you.

**Not sure?** Copy the message to your helper and ask: "What does this mean, and what are my choices?"

## A commit is stopped

Nothing is lost: your files are as they were. Only the commit wasn't made. The message begins with `home-keeper:`, and says why:

| It says | What to do |
| --- | --- |
| `refused` | A note breaks a rule. Ask your helper to put it right. Or [allow it](#it-is-wrong-about-a-file). |
| `this commit waits, because it adds private names` | A name on your list is in it. Say "leave it out", or type [what your helper tells you](private-names.md#when-a-name-is-fine). |
| `this commit waits, because a second model found something` | It may be private. Say "take it out", or type [`fine finding 1`](check-after-each-reply.md#before-a-commit), with the number that you see. |
| `unknown setting`, or `the settings are not valid JSON` | There is a typing mistake in the settings file. Ask your helper to repair it. Or go back to the last one that you committed: `git checkout HEAD -- .home-keeper/config.json` |

**In a hurry?** This makes the commit without any check, once:

```sh
git commit --no-verify
```

Then nobody looks for private things either. And what is in a commit stays in the history, even if you delete it later.

**Does it refuse too often?** The settings file has a line `mode`. With `block`, a note that breaks a rule stops a commit. With
`warn`, you are only told. Ask your helper to set it to `warn`. Private things still stop a commit.

**Was it a push, and not a commit?** That is the [review](check-after-each-reply.md#before-a-push): other helpers first check the
code. Your helper then pushes again by itself.

## Get a cleaned-up file back

Your helper deleted a file that it took for a leftover, and now it turns out that you needed it. Ask for the list of what was
kept:

```sh
python3 .home-keeper/home_keeper.py undo
```

You see something like this:

```text
1: once.sh, removed 2026-12-30, kept until 2027-01-29
```

Type the same command with the number behind it, and the file is back where it was:

```sh
python3 .home-keeper/home_keeper.py undo 1
```

**Is there a new file in that place?** That one is never written over. Put the old one somewhere else:

```sh
python3 .home-keeper/home_keeper.py undo 1 --to old/once.sh
```

**Isn't it on the list?** Then Git probably has it. HomeKeeper only keeps a copy of what Git doesn't have. Ask your helper to look
for your file in the history of the project.

### When there is no copy

- **After 30 days** a copy is deleted. You can [change that number](settings-and-commands.md#the-sweep). With 0, no copies are
  kept. Your helper then has to ask you before it deletes something that Git doesn't have.
- **It was deleted in another way.** Your helper is asked to clean up with HomeKeeper's own command, which keeps the copy. What
  you delete yourself isn't kept, and neither is what your helper deletes without that command.
- **All of them were deleted at once.** The copies are in `.home-keeper/work/`, a folder that Git leaves alone. The command `git
  clean -fdx` empties it.

### When it won't delete a file

Does a file seem to hold a password? Then it isn't copied and isn't deleted, and your helper asks you first. The same goes for
pictures and very long files, because the program can't look through those. It would rather ask too often. A password that doesn't
look like one it can miss, and then the copy has it too.

Do you use Codex with a worktree, an extra folder of the same project that Git made? There the copy can't be written. The file
then stays, and a line says why.

## It does nothing

**Mostly that is good news.** It speaks only when something is wrong. To be sure, type this. It always answers, unless it is
paused:

```sh
python3 .home-keeper/home_keeper.py check
```

| You see | What it means |
| --- | --- |
| `all clear` | It works, and your notes are fine |
| A list of notes | It works, and these notes break a rule. Ask your helper to put them right. |
| `the hooks of what is switched on` | A hook is a line that makes your helper or Git start HomeKeeper. One is missing, so a part that is on never starts. The message gives the command that puts it right. |
| Nothing at all | It is [paused](#pause-it): `mode` is `off` in the settings file |
| `No such file or directory` | You are in another folder, or HomeKeeper isn't in this project yet: [set it up](set-up-a-project.md) |
| `it can't start` | A part of HomeKeeper is missing. Ask your helper to get the folder `.home-keeper` back from Git. |

**Does `check` work, but do your commits never get a message?** Then the hooks may be missing on this computer, because Git
doesn't copy its own along with a project. Type `/home-setup` in Claude Code, or `$home-setup` in Codex. It finds out what is
missing, and changes nothing before your yes. If your helper doesn't know that name, put `home-keeper:` in front, as in
`/home-keeper:home-setup`.

**In Codex,** type `/hooks` too. You see the commands that HomeKeeper wants to run by itself. They do nothing until you trust them
and open Codex again.

**Does it say that something wasn't checked?** Then your work went on without the check, and the line says why. Often
[Python](https://www.python.org/downloads/) is missing, a free program that HomeKeeper needs. It has to be version 3.9 or newer.

## It is wrong about a file

You decide. Tell it once, and it stops:

| It says | What to do |
| --- | --- |
| Something doesn't belong in your project | Type `fine file` and the name of the file to your helper, as [your whole message](check-after-each-reply.md#say-that-a-file-is-fine) |
| A note isn't allowed in the root folder, the top folder of your project | Ask your helper to add its name to `root_allow` in the settings file |
| A note is too long | Ask your helper to shorten it, or to give it a higher number under `limits` |
| No other note links to it | Ask your helper to add a link to it in a note that is read |

[Every setting](settings-and-commands.md#settings) is on a page of its own.

## Pause it

Ask your helper: "Set `mode` to `off` in HomeKeeper's settings." Then everything stops, also the search for private names. To
start again, set it back to what it was: `warn` or `block`. This counts for everybody on the project, once you commit it.

You can also [switch off one part](settings-and-commands.md#settings), and keep the rest.

## Take it out

There is no command for this yet, so your helper does it. The notes in your project stay as they are. Only what is in HomeKeeper's
own folder, `.home-keeper`, is gone for good. That includes the copies of cleaned-up files, and what [`home-handoff`
saved](new-conversation.md) for a next conversation. Take out first what you still need.

Then give this to your helper:

```text
Take home-keeper out of this project. First show me what you will
delete, and wait for my yes.
1. In .claude/settings.json and .codex/hooks.json: only the hooks
   that run home_keeper.py. Leave everything else.
2. In .git/hooks: the files pre-commit, commit-msg and pre-push, if
   their second line is "# home-keeper". If such a file belongs to
   another tool, only the line that runs home_keeper.py.
3. After that, the folder .home-keeper.
4. Ask me if the lines that it added to AGENTS.md or CLAUDE.md may
   go too.
Then offer to commit it.
```

- **Other people on the project** have the files from step 2 on their own computers too. Once they get your commit, their folder
  is gone as well, and those files do nothing.
- **Your list of private names** isn't in the project, so it stays. Other projects may use it. If none does, you can delete it,
  and make your computer forget where it was: `git config --global --unset home-keeper.names`
- **The skills,** the jobs that you start by name, such as `home-setup`, stay with your helper for other projects. To delete those
  too, use the line for the way that you [installed](install.md#pick-one-way) them:

  | How you installed them | Type in a terminal |
  | --- | --- |
  | In Claude Code | `claude plugin uninstall home-keeper`. Add `--scope project` or `--scope local` if you chose only one project. |
  | In Codex | `codex plugin remove home-keeper@home-keeper` |
  | With `npx` | `npx skills remove`, and pick the five that start with `home-` |

## What it can't do

HomeKeeper's own checks use no AI. Those are the four rules and the list of private names. So they miss things that a person would
see:

- **Whether a note is true.** They only see if it is short, in its place and linked. [`home-repair`](clean-up-notes.md) compares
  your notes with the code.
- **Tidying up.** They say what is wrong, and your helper puts it right.
- **Whether something is private,** apart from the names on your list. A second AI [can look for that](check-after-each-reply.md),
  if you switch it on. It [misses things too](check-after-each-reply.md#what-it-cant-do).
- **Every form of a name.** Read [what can still slip through](private-names.md#what-can-still-slip-through). A name in a language
  without spaces between words is missed too.
- **Every commit.** Git skips the check when it makes a commit from earlier ones, for example to undo one. If you know these
  commands: `git revert`, `git rebase`, `git cherry-pick` and `git am`. When it joins two versions of your project without
  trouble, only the message of that commit is read. What comes in that way is mostly in your history already.
- **Stopping somebody who wants to get past it.** It catches slips. It isn't a lock.

## Still stuck?

Tell us in an [issue](https://github.com/brener-io/home-keeper/issues), a message on the website where HomeKeeper is made. Say
what you typed and what you saw. Leave out private things. This shows which version you have:

```sh
python3 .home-keeper/home_keeper.py version
```

## Where to go next

- [What it costs, and what leaves your computer](what-it-costs.md)
- [Every setting and command](settings-and-commands.md)
- [Back to the front page](../../README.md)
