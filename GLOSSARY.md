# home-keeper

The words this project uses in one particular way.

## Language

**Verdict**:
What should happen to one markdown note: keep, fix, move, merge, split, cut, issue or delete.
_Avoid_: decision, status

**Split**:
One note about several things becomes a folder of notes about one thing each.
_Avoid_: break up, divide, extract

**Tool decision**:
Whether this project uses, tests or drops a tool somebody else made.
_Avoid_: verdict

**home-check**:
What home-keeper does by itself to keep notes in order and private names out, in three steps: rules, sweep and review.
_Avoid_: the check, home-sweep

**Rules**:
The first step: is a note too long, in the wrong place or not linked, and does a commit, or text on its
way to the Git server, hold a private name?
_Avoid_: lint

**Skill set**:
A group of skills from one maker, used together in a project.
_Avoid_: framework, plugin

**New ability**:
Something that a newer version can do for a project, and that nobody there said yes or no to.
_Avoid_: feature, upgrade, extra

**Exception**:
A change to the settings that lets through what the rules would have reported before, lets an agent tidy one more file
without asking, or turns down a new ability without the person's word.
_Avoid_: exemption, override

**Working file**:
A note whose entries get finished, such as a status file or a list of work to do.
_Avoid_: log, living document

**Private name**:
A name that must stay out of a project, such as a client or another project. The person keeps one list of them.
_Avoid_: secret, banned word

**The person's yes**:
The person's own word that something may be in one project, or that another model may read its text, as their whole message or
in their own terminal: `fine` with the number of a private name, `fine finding` with the number of a finding, `fine file` with
a path, or `use model` with the number of a model. An agent can't give it.
_Avoid_: approval, permission, exception

**Sweep**:
The second step: a model's look at new text, after an agent's reply or right before a commit or a text that is sent.
_Avoid_: scan

**Finding**:
One thing the sweep points at: a file, and what may be wrong with it. It can be mistaken. Only one that may be private has a
number and makes a commit wait.
_Avoid_: problem, error, violation

**Fine file**:
A file that the person wants as it is, so the sweep doesn't bring it up until it has changed a lot. Something private in it isn't
covered.
_Avoid_: approved file, whitelist, ignored file

**Kept copy**:
What stays for a while of a cleaned-up file that Git has no copy of.
_Avoid_: backup, trash, archive

**Review**:
The third step: was a finished piece of work done properly?
_Avoid_: audit

**Handoff**:
The short text that one session leaves for the next, with only what is written nowhere else.
_Avoid_: handover, summary, resume prompt

**Automatic handoff**:
A handoff that the agent saves without being asked, shortly before a session is shortened.
_Avoid_: autosave, snapshot

**Pick-up**:
A new session gets the handoff by itself, or hears that one is waiting. It isn't a step of home-check.
_Avoid_: restore, import, resume

**Reminder**:
One line that tells the person to ask for a handoff: because the automatic one wasn't saved or, where those are switched off,
because the session is close to being shortened. It isn't a step of home-check.
_Avoid_: warning, alert

**Reading map**:
Every note an agent can reach from the rules for agents, with how much there is to read. Being on it doesn't mean that a note was
read.
_Avoid_: map, context, link tree

**First look**:
What an agent shows about a project before home-keeper is installed: its notes counted as they are now, and an estimate of how
they would be. It only reads.
_Avoid_: preview, scan, dry run, demo

**Try-out**:
The whole setup, done on a branch of its own in a separate folder, so that the person can compare it with their project before
they decide.
_Avoid_: trial, dry run, demo

**Starting point**:
The copy of the branch that the person was on, made before a **try-out**, so that they can always go back.
_Avoid_: backup, snapshot, kept copy

**Stage**:
How far a **try-out** is, read from Git each time.
_Avoid_: status, state, phase
