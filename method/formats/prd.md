# PRD

The product requirements document says what the product is for, who it serves and which outcomes it commits to. It
is the "why" above the living specs: a spec says what the system does, the PRD says what the product should achieve
and where its boundary is. Changes and ideas link to its sections.

## File

`docs/product/prd.md`, one per project.

```markdown
---
product: Family budget
updated: 2026-11-21
---

# Family budget

## Purpose

The problem the product solves and for whom, in a few sentences.

## Users

- **Household member** — records spending from a phone, usually right after paying.
- **Budget keeper** — sets limits and reviews the month.

## Non-goals

- Investment tracking.
- Bank synchronisation in the first year.

## Areas

### PRD-capture: Spending is recorded at the moment of payment

- Outcome: a household member records a purchase in under ten seconds, offline included.
- Measure: median time from opening the app to a saved entry.
- In: manual entry, receipt photo. Out: bank import.
- Status: delivered

### PRD-limits: The keeper sees a limit coming before it is crossed

- Outcome: ...
- Measure: ...
- In: ... Out: ...
- Status: planned
```

## Areas

An area is one outcome the product commits to; it is the unit that changes and ideas link to.

- **ID:** `PRD-<topic>`, lowercase words joined by hyphens, unique in the file and never reused, also after the area is
  removed. The heading is `### PRD-<topic>: <outcome as a sentence>`, so a link to the heading anchor stays stable while
  the wording around it changes.
- **Outcome:** what is true for a user when the area is delivered, not a feature list.
- **Measure:** how the owner will tell the outcome is reached. Optional at level light.
- **In / Out:** the boundary of the area.
- **Status:** `planned` (committed, not started; the owner's yes to the area), `in-progress` (an approved change
  serves it, or served it without reaching its Outcome yet; set by the architect), `delivered` (set by the product
  owner when the owner says yes to close a change that reached the area's Outcome, after the business check at review;
  otherwise the area stays `in-progress`), or `dropped` (by the owner; kept in the file with its reason after the
  status, `- Status: dropped — no demand`, so the ID is not reused). The status is the first word of the line.

## Rules

- **The owner decides.** The product owner proposes edits; an edit to Purpose, Users, Non-goals or an area's Outcome
  needs the owner's yes. The commit that changes the PRD updates `updated`.
- **No behaviour detail.** Exact behaviour belongs in living specs; the PRD links to them where helpful.
- **Links:** a change's Intent and an idea's `prd` field name the area it serves by its ID.

## Index

The PRD is listed in the product index, `docs/product/README.md` (see [idea.md](idea.md)).

## Checked by

`keellay check`: front matter; every area heading under Areas is `### PRD-<topic>: <outcome>` with a unique ID; each
area has Outcome, In / Out and a Status of the four, and Measure at levels standard and strict; area IDs named in open
changes' plans and in ideas exist; no fill marker (`<!-- keellay:fill <section>`, which `keellay init` writes in
Purpose, Users, Non-goals and Areas) is left at the start of a line outside a code example. That an area is set
`dropped` rather than removed from the file is checked by review, not by `keellay check`: a removed area leaves no
trace in the file, and reading it back from git history costs more than it finds.
