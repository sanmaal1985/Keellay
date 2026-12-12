---
capability: check
---

# Delta: check

## MODIFIED

### REQ-check-013: PRD areas

The CLI shall report, as check `prd`, an area heading under `## Areas` that is not `### PRD-<topic>: <outcome>`, an
area ID used by two headings, an area without an Outcome, In / Out or Status line, a Status whose first word is not
`planned`, `in-progress`, `delivered` or `dropped`, an area without a Measure line at levels standard and strict, a
`PRD-` ID named in an open change's plan that is not an area of the PRD, and a fill marker (`<!-- keellay:fill `)
left at the start of a line of the PRD outside a code example, naming its section and saying to fill it with the
owner; an ID right after `/`, as in a URL or a path, is not one the plan names, unless the `/` joins it to an ID the
plan names (`PRD-a/PRD-b` names both).

#### Scenario: area without a status

- GIVEN a PRD whose area `PRD-limits` has Outcome, Measure and In / Out lines and no Status line
- WHEN `keellay check` runs
- THEN there is a `prd` error that names `PRD-limits` and `Status`

#### Scenario: measure by level

- GIVEN a PRD area without a Measure line
- WHEN `keellay check` runs at level light
- THEN there is no `prd` finding for it
- AND at level standard there is a `prd` error that names `Measure`

#### Scenario: plan names an unknown area

- GIVEN an open change whose Intent names `PRD-export`, and a PRD without that area
- WHEN `keellay check` runs
- THEN there is a `prd` error for the plan that names `PRD-export`

#### Scenario: fill marker left in the PRD

- GIVEN a PRD whose `Users` section still holds `<!-- keellay:fill Users`
- WHEN `keellay check` runs
- THEN there is a `prd` error that names `Users`

### REQ-check-014: Constitution

Where the project has a constitution section, the CLI shall report, as check `constitution`, a constitution file
missing at its resolved path, a constitution without one of the sections `Project`, `Owner`, `Read first` and
`Rules`, a fill marker (`<!-- keellay:fill `) left at the start of a line of the constitution outside a code example,
naming its section and saying to fill it with the owner, and an `AGENTS.md` that is missing or does not link to the
constitution; where the constitution section is outside the project's root, the CLI shall check neither the
constitution nor `AGENTS.md`.

#### Scenario: missing section

- GIVEN a constitution without a `## Read first` section
- WHEN `keellay check` runs
- THEN there is a `constitution` error that names `Read first`

#### Scenario: fill marker left in the constitution

- GIVEN a constitution whose `Project` section still holds `<!-- keellay:fill Project`
- WHEN `keellay check` runs
- THEN there is a `constitution` error that names `Project`

#### Scenario: AGENTS.md does not point to it

- GIVEN an `AGENTS.md` with no link to `docs/constitution.md`
- WHEN `keellay check` runs
- THEN there is a `constitution` error for `AGENTS.md`

#### Scenario: no constitution section

- GIVEN `.keellay/config.toml` with `constitution = false` under `[sections]`
- WHEN `keellay check` runs
- THEN there is no `constitution` finding

#### Scenario: constitution in another repository

- GIVEN `.keellay/config.toml` with `constitution = "../other/docs/constitution.md"` under
  `[sections]`, and no `AGENTS.md`
- WHEN `keellay check` runs
- THEN there is no `constitution` finding
