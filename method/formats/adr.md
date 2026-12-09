# ADR

An architecture decision record keeps one decision that constrains future work, with the options that were weighed
and why the others lost. One ADR per topic stays the decision in force: when the decision changes, the ADR is edited in
place and its `## History` records the change, so a reader opens one file and reads the rule as it is now. The index
says which decisions are in force now.

**What gets an ADR:** decisions that will still matter after the current change closes: architecture, process,
tooling, conventions, and tools or approaches that were evaluated and declined. A choice that only matters inside one
change stays in that change's Decisions section.

## File

`docs/adr/<number>-<topic>.md`, where the number is the ADR prefix (`A` by default), the separator (empty by
default) and at least four digits (`A0012`), sequential and never reused (see Numbers in the formats' README).

```markdown
---
id: A0012
title: Sessions expire after inactivity, not after a fixed time
status: accepted         # proposed | accepted | superseded
date: 2026-11-20
decided-by: owner
supersedes: [A0004, A0007]  # optional; only when it replaces several topics or ends one
superseded-by:           # set only when a later ADR replaces this one
---

# A0012 Sessions expire after inactivity, not after a fixed time

## Context

What forced a decision: the problem, the constraints, what is known. Links to the change, research or idea.

## Options

- **Inactivity timeout** — ...
- **Fixed 24-hour lifetime** (current) — ...
- **Refresh tokens** — ...

## Decision

The option chosen, in one or two sentences, stated as a rule someone can follow.

## Consequences

What becomes easier, what becomes harder, what has to be done because of it.

## History

- 2026-12-02, owner: the timeout is 30 minutes instead of 15, since users on night shifts lost unsaved work. Options
  weighed: keep 15 minutes and warn before expiry (declined: the warning is missed on a locked screen); 30 minutes
  (chosen). Change C0011.
```

## Rules

- **Edited in place.** An accepted ADR stays the decision in force on its topic. When the decision changes and the
  topic stays the same, the ADR is edited in place, with the owner's yes, so that its Context, Options, Decision and
  Consequences say what holds now.
- **Every edit of the body adds a History entry.** `## History` is the last section; each entry is one top-level
  bulleted list item (`-`): the date, who decided, what changed and why, the options weighed for this revision and why
  the others lost, and the change it came from. Every edit of the text after the front matter adds one, a renumbering
  or a reworded sentence included, and no entry is removed; the first edit of an ADR without the section adds it.
- **A new ADR with `supersedes`** is written only for a decision that replaces several topics at once or ends one. It
  restates the whole rule as it is now, so the reader never has to combine two ADRs. Each ADR it replaces gets
  `status: superseded` and `superseded-by` in the same commit; that edit touches only the front matter and needs no
  History entry.
- **Declined options count.** "We evaluated X and do not use it" is a decision worth an ADR, so the question is not
  reopened from scratch.

## Index: docs/adr/README.md

Lists only what is in force, then what was replaced:

```markdown
# Decisions

In force:

| ADR | Decision |
|---|---|
| [A0012](A0012-session-inactivity-timeout.md) | Sessions expire after inactivity, not after a fixed time |

Replaced:

| ADR | Replaced by |
|---|---|
| [A0004](A0004-session-lifetime.md) | A0012 |
| [A0007](A0007-remember-me.md) | A0012 |
```

## Checked by

`keellay check`: front matter; numbers unique; the index lists exactly the accepted ADRs under "In force" and the
superseded ones under "Replaced"; `supersedes` and `superseded-by` name each other, a `superseded` ADR names the one
that replaced it, and an ADR with `superseded-by` is `superseded`. With `--base` or `--staged`, every ADR is compared
with its earlier state (where the work left the base, or HEAD for a staged commit; a renamed ADR with the file it was
renamed from): one that was `accepted` then, whose body has changed since and whose `## History` has no new bulleted
item, is reported (light: warning, standard and strict: error). What a History entry says is checked by review.
