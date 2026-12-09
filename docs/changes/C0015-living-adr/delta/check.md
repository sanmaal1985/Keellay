---
capability: check
---

# Delta: check

## ADDED

### REQ-check-021: Edits of accepted ADRs

When `--base` is given, or else `--staged`, the CLI shall compare every ADR with its earlier state, the file where the
work left the base (the merge base of the base and HEAD) when `--base` is given and at HEAD otherwise, where an ADR
that git finds renamed since then is compared with the file it was renamed from; it shall report, as check `adr`, an
ADR that was `accepted` in its earlier state, whose body (the text after its front matter) differs from the earlier
body, and whose `## History` section has no more top-level bulleted list items (`-`, `*` or `+`) than the earlier one
had; at severity warning at level light and error at levels standard and strict. An ADR with no earlier state, or one
that was not `accepted` in it, shall not be compared, and a change to the front matter alone is not an edit of the
body; with neither `--base` nor `--staged`, the comparison is skipped (REQ-check-017).

#### Scenario: accepted ADR edited without a History entry

- GIVEN level standard, and ADR A0012 `accepted` at `main`, whose Decision is edited on the branch with no new item
  under `## History`
- WHEN `keellay check --base main` runs
- THEN there is an `adr` error for A0012's file that names `History`

#### Scenario: edit with a History entry

- GIVEN the same edit, and one more top-level item under `## History` than at `main`
- WHEN `keellay check --base main` runs
- THEN there is no `adr` finding for A0012

#### Scenario: renumbered ADR

- GIVEN level standard, and ADR `A0012-x.md` `accepted` at `main`, renamed on the branch to `A0112-x.md` with its
  number changed in its body and no new item under `## History`
- WHEN `keellay check --base main` runs
- THEN there is an `adr` error for `A0112-x.md`

#### Scenario: staged edit

- GIVEN level standard, ADR A0012 `accepted` at HEAD, and a staged edit of its Context with no new item under
  `## History`
- WHEN `keellay check --staged` runs
- THEN there is an `adr` error for A0012's file

#### Scenario: severity by level

- GIVEN the edit of the first scenario
- WHEN `keellay check --base main` runs at level light
- THEN there is an `adr` warning for A0012's file, and the exit code is 0

#### Scenario: ADR not yet accepted, or front matter only

- GIVEN level standard, ADR A0013 with `supersedes: A0004`, `proposed` at `main` and edited on the branch, and ADR
  A0004 `accepted` at `main` whose only change on the branch is `status: superseded` and `superseded-by: A0013`
- WHEN `keellay check --base main` runs
- THEN there is no `adr` finding for A0013 or A0004

#### Scenario: no earlier state given

- GIVEN level standard, and an accepted ADR edited in the working tree with no new item under `## History`
- WHEN `keellay check` runs without `--base` and `--staged`
- THEN there is no `adr` finding for it
