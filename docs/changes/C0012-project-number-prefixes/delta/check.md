---
capability: check
---

# Delta: check

## MODIFIED

### REQ-check-003: Front matter

The CLI shall report, as check `front-matter`, every change plan, idea, ADR, lesson, PRD, living spec, delta and
constitution whose front matter is missing, is not valid YAML, lacks a field its format requires, has a value its format
does not allow, or has a number that does not match its file name. A number is the prefix of its kind, the separator
and at least four digits, zero-padded to four, with the prefixes and the separator of the project (REQ-paths-006); by
default `C` for a change, `I` for an idea, `A` for an ADR, `L` for a lesson and no separator (`C0007`, `I0004`,
`A0012`, `L0003`). A change, idea, ADR or lesson whose file or folder name does not start with its number (for a change,
a folder that is not its change ID, `C0007-topic`, also one that holds only deltas), a number field (`id`, `supersedes`,
`superseded-by`) and an idea's `change`, a change ID, that is bare (`0012`), carries another kind's prefix, another
separator, or pads past four digits (`A00012`), are reported. Values are read as strings, so `A0012` stays `A0012`.

#### Scenario: unknown status

- GIVEN an idea whose front matter has `status: started`
- WHEN `keellay check` runs
- THEN there is a `front-matter` error for that idea's file that names `started`

#### Scenario: number and file name disagree

- GIVEN `docs/lessons/L0003-x.md` whose front matter has `id: L0004`
- WHEN `keellay check` runs
- THEN there is a `front-matter` error for that file

#### Scenario: number past 9999

- GIVEN `docs/product/ideas/I10000-x.md` whose front matter has `id: I10000`
- WHEN `keellay check` runs
- THEN there is no `front-matter` finding for that file

#### Scenario: bare number

- GIVEN `docs/adr/0012-x.md` whose front matter has `id: 0012`
- WHEN `keellay check` runs
- THEN there is a `front-matter` error for that file that names the expected form `A0012`

#### Scenario: another kind's letter

- GIVEN `docs/adr/A0013-x.md` whose front matter has `supersedes: C0004`
- WHEN `keellay check` runs
- THEN there is a `front-matter` error for that file

#### Scenario: the project's own prefix and separator

- GIVEN `idea = "IDEA"` and `separator = "-"` under `[numbers]`, and `docs/product/ideas/IDEA-0004-x.md` whose front
  matter has `id: IDEA-0004`
- WHEN `keellay check` runs
- THEN there is no `front-matter` finding for that file

#### Scenario: the default form where the project set its own

- GIVEN `idea = "IDEA"` and `separator = "-"` under `[numbers]`, and `docs/product/ideas/I0004-x.md` whose front matter
  has `id: I0004`
- WHEN `keellay check` runs
- THEN there is a `front-matter` error for that file that names the expected form `IDEA-0004`

### REQ-check-011: Lessons

The CLI shall report, as check `lessons`, a lesson whose `count` differs from the number of items under its
Occurrences heading; a `mechanized` lesson with an empty `mechanism`; and an `active` lesson with a `count` of 2 or
more whose last occurrence names a change by its ID (`C0007`, in the project's form of a change number) that is
`closed` while that change's Decisions section does not name the lesson by its ID (`L0003`), which is where the
owner's waiver is recorded.

#### Scenario: count and occurrences disagree

- GIVEN a lesson with `count: 2` and three items under Occurrences
- WHEN `keellay check` runs
- THEN there is a `lessons` error for that lesson's file that names both numbers

#### Scenario: repeated lesson closed without a mechanism

- GIVEN an active lesson with `count: 2` whose last occurrence names change C0007, and change C0007 closed with no
  mention of the lesson in its Decisions
- WHEN `keellay check` runs
- THEN there is a `lessons` error for the lesson that names change C0007

#### Scenario: waived mechanism

- GIVEN the same lesson, and change C0007's Decisions name the lesson with the owner's waiver
- WHEN `keellay check` runs
- THEN there is no `lessons` finding for it

#### Scenario: the project's own prefixes

- GIVEN `change = "CH"`, `lesson = "LS"` and `separator = "-"` under `[numbers]`, an active lesson `LS-0003` with
  `count: 2` whose last occurrence names change CH-0007, and change CH-0007 closed with no mention of the lesson in
  its Decisions
- WHEN `keellay check` runs
- THEN there is a `lessons` error for the lesson that names change CH-0007

### REQ-check-018: Branch and change

When the branch is known and is not `main` or `master`, the CLI shall report, as check `branch`, a branch name that is
neither `<type>/<change ID>` nor `<type>/<topic>` with a type of `feat`, `fix`, `docs`, `ci`, `chore`, `refactor` or
`test`, and a branch `<type>/<change ID>` whose change ID, in the project's form of a change number, has no change
plan, open or archived; at severity advice at level light and warning at levels standard and strict, never an error,
since a project cannot yet set its own branch pattern; where the project's `changes` section is outside its root, or
holds no change plan, open or archived, the project's plans live elsewhere and the CLI shall not check the change ID.

#### Scenario: branch names a change that does not exist

- GIVEN level strict, a change `C0041-y` with a plan, and no change `C0042-x`, open or archived
- WHEN `keellay check --branch feat/C0042-x` runs
- THEN there is a `branch` warning that names `C0042-x`

#### Scenario: severity by level

- GIVEN a branch `work-in-progress`
- WHEN `keellay check` runs at level light
- THEN there is a `branch` advice that names `work-in-progress`
- AND at levels standard and strict it is a warning, and the exit code is 0

#### Scenario: branch without a change

- WHEN `keellay check --branch ci/ci-ok` runs
- THEN there is no `branch` finding

#### Scenario: plans in another repository

- GIVEN level strict, and a `changes` section that holds the folder `C0041-y` with a delta and no change plan, open
  or archived
- WHEN `keellay check --branch feat/C0042-x` runs
- THEN there is no `branch` finding

#### Scenario: the project's own change prefix

- GIVEN level strict, `change = "CH"` and `separator = "-"` under `[numbers]`, and a change `CH-0041-y` with a plan
- WHEN `keellay check --branch feat/CH-0042-x` runs
- THEN there is a `branch` warning that names `CH-0042-x`
